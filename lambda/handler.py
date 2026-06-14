import json
import logging
import os
import uuid
from datetime import datetime, timezone

logger = logging.getLogger()
logger.setLevel(logging.INFO)

SUPPORTED_CURRENCIES = {"USD", "EUR", "GBP", "INR"}
MAX_AMOUNT = 100_000.00


class PaymentException(Exception):
    def __init__(self, error_code: str, message: str, detail: dict = None):
        super().__init__(message)
        self.error_code = error_code
        self.message = message
        self.detail = detail or {}


def validate_payload(body: dict):
    required = ["amount", "currency", "card_token", "merchant_id"]
    missing = [f for f in required if f not in body]
    if missing:
        raise PaymentException(
            "MISSING_FIELDS",
            f"Missing required fields: {', '.join(missing)}",
            {"missing_fields": missing},
        )

    amount = body["amount"]
    if not isinstance(amount, (int, float)) or amount <= 0:
        raise PaymentException(
            "INVALID_AMOUNT",
            "Amount must be a positive number",
            {"amount": amount},
        )
    if amount > MAX_AMOUNT:
        raise PaymentException(
            "AMOUNT_EXCEEDED",
            f"Amount {amount} exceeds maximum allowed {MAX_AMOUNT}",
            {"amount": amount, "max_amount": MAX_AMOUNT},
        )

    currency = body["currency"].upper()
    if currency not in SUPPORTED_CURRENCIES:
        raise PaymentException(
            "UNSUPPORTED_CURRENCY",
            f"Currency '{currency}' is not supported",
            {"currency": currency, "supported": list(SUPPORTED_CURRENCIES)},
        )

    card_token = body["card_token"]
    if not isinstance(card_token, str) or len(card_token) < 10:
        raise PaymentException(
            "INVALID_CARD_TOKEN",
            "card_token must be a string of at least 10 characters",
            {"card_token_length": len(card_token) if isinstance(card_token, str) else None},
        )


def process_payment(body: dict) -> dict:
    """Simulate payment processing with deterministic test scenarios."""
    card_token = body["card_token"]
    amount = body["amount"]
    currency = body["currency"].upper()

    # Simulate known test-card outcomes
    if card_token.startswith("tok_declined"):
        raise PaymentException(
            "PAYMENT_DECLINED",
            "Card was declined by the issuing bank",
            {"card_token": card_token, "amount": amount},
        )
    if card_token.startswith("tok_insufficient"):
        raise PaymentException(
            "INSUFFICIENT_FUNDS",
            "Insufficient funds on the card",
            {"card_token": card_token, "amount": amount},
        )
    if card_token.startswith("tok_fraud"):
        raise PaymentException(
            "FRAUD_DETECTED",
            "Transaction flagged as potential fraud",
            {"card_token": card_token, "amount": amount},
        )
    if card_token.startswith("tok_gateway_error"):
        raise PaymentException(
            "GATEWAY_ERROR",
            "Payment gateway is temporarily unavailable",
            {"card_token": card_token},
        )

    transaction_id = f"txn_{uuid.uuid4().hex[:16]}"
    return {
        "transaction_id": transaction_id,
        "status": "SUCCESS",
        "amount": amount,
        "currency": currency,
        "merchant_id": body["merchant_id"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def lambda_handler(event, context):
    request_id = context.aws_request_id if context else str(uuid.uuid4())
    logger.info(json.dumps({"event": "payment_request_received", "request_id": request_id}))

    try:
        # Support both direct invocation and API Gateway proxy events
        if "body" in event:
            raw_body = event["body"]
            body = json.loads(raw_body) if isinstance(raw_body, str) else raw_body
        else:
            body = event

        validate_payload(body)
        result = process_payment(body)

        logger.info(
            json.dumps({
                "event": "payment_success",
                "request_id": request_id,
                "transaction_id": result["transaction_id"],
                "amount": result["amount"],
                "currency": result["currency"],
            })
        )

        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"success": True, "data": result}),
        }

    except PaymentException as exc:
        logger.error(
            json.dumps({
                "event": "payment_error",
                "request_id": request_id,
                "error_code": exc.error_code,
                "message": exc.message,
                "detail": exc.detail,
            })
        )
        status = 400 if exc.error_code not in ("GATEWAY_ERROR",) else 502
        return {
            "statusCode": status,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({
                "success": False,
                "error": {"code": exc.error_code, "message": exc.message, "detail": exc.detail},
            }),
        }

    except json.JSONDecodeError as exc:
        logger.error(json.dumps({"event": "invalid_json", "request_id": request_id, "error": str(exc)}))
        return {
            "statusCode": 400,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"success": False, "error": {"code": "INVALID_JSON", "message": "Request body is not valid JSON"}}),
        }

    except Exception as exc:
        logger.exception(
            json.dumps({"event": "unexpected_error", "request_id": request_id, "error": str(exc)})
        )
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"success": False, "error": {"code": "INTERNAL_ERROR", "message": "An unexpected error occurred"}}),
        }
