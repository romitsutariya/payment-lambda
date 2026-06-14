import json
import sys
import os
import types

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lambda"))

import handler


class FakeContext:
    aws_request_id = "test-request-id"


def invoke(body: dict) -> dict:
    event = {"body": json.dumps(body)}
    response = handler.lambda_handler(event, FakeContext())
    response["body"] = json.loads(response["body"])
    return response


# ── Success path ─────────────────────────────────────────────────────────────

def test_successful_payment():
    resp = invoke({"amount": 50.0, "currency": "USD", "card_token": "tok_valid_1234567890", "merchant_id": "merch_001"})
    assert resp["statusCode"] == 200
    assert resp["body"]["success"] is True
    assert resp["body"]["data"]["status"] == "SUCCESS"
    assert resp["body"]["data"]["amount"] == 50.0


def test_successful_payment_eur():
    resp = invoke({"amount": 9.99, "currency": "eur", "card_token": "tok_valid_abcdefghij", "merchant_id": "merch_002"})
    assert resp["statusCode"] == 200
    assert resp["body"]["data"]["currency"] == "EUR"


# ── Validation errors ─────────────────────────────────────────────────────────

def test_missing_fields():
    resp = invoke({"amount": 10.0})
    assert resp["statusCode"] == 400
    assert resp["body"]["error"]["code"] == "MISSING_FIELDS"


def test_invalid_amount_zero():
    resp = invoke({"amount": 0, "currency": "USD", "card_token": "tok_valid_1234567890", "merchant_id": "m1"})
    assert resp["statusCode"] == 400
    assert resp["body"]["error"]["code"] == "INVALID_AMOUNT"


def test_invalid_amount_negative():
    resp = invoke({"amount": -5.0, "currency": "USD", "card_token": "tok_valid_1234567890", "merchant_id": "m1"})
    assert resp["statusCode"] == 400
    assert resp["body"]["error"]["code"] == "INVALID_AMOUNT"


def test_amount_exceeded():
    resp = invoke({"amount": 200_000, "currency": "USD", "card_token": "tok_valid_1234567890", "merchant_id": "m1"})
    assert resp["statusCode"] == 400
    assert resp["body"]["error"]["code"] == "AMOUNT_EXCEEDED"


def test_unsupported_currency():
    resp = invoke({"amount": 10.0, "currency": "JPY", "card_token": "tok_valid_1234567890", "merchant_id": "m1"})
    assert resp["statusCode"] == 400
    assert resp["body"]["error"]["code"] == "UNSUPPORTED_CURRENCY"


def test_invalid_card_token_short():
    resp = invoke({"amount": 10.0, "currency": "USD", "card_token": "short", "merchant_id": "m1"})
    assert resp["statusCode"] == 400
    assert resp["body"]["error"]["code"] == "INVALID_CARD_TOKEN"


# ── Payment processing errors ─────────────────────────────────────────────────

def test_payment_declined():
    resp = invoke({"amount": 10.0, "currency": "USD", "card_token": "tok_declined_test01", "merchant_id": "m1"})
    assert resp["statusCode"] == 400
    assert resp["body"]["error"]["code"] == "PAYMENT_DECLINED"


def test_insufficient_funds():
    resp = invoke({"amount": 10.0, "currency": "USD", "card_token": "tok_insufficient_001", "merchant_id": "m1"})
    assert resp["statusCode"] == 400
    assert resp["body"]["error"]["code"] == "INSUFFICIENT_FUNDS"


def test_fraud_detected():
    resp = invoke({"amount": 10.0, "currency": "USD", "card_token": "tok_fraud_test00001", "merchant_id": "m1"})
    assert resp["statusCode"] == 400
    assert resp["body"]["error"]["code"] == "FRAUD_DETECTED"


def test_gateway_error():
    resp = invoke({"amount": 10.0, "currency": "USD", "card_token": "tok_gateway_error_1", "merchant_id": "m1"})
    assert resp["statusCode"] == 502
    assert resp["body"]["error"]["code"] == "GATEWAY_ERROR"


# ── Malformed input ───────────────────────────────────────────────────────────

def test_invalid_json_body():
    response = handler.lambda_handler({"body": "not-valid-json{"}, FakeContext())
    body = json.loads(response["body"])
    assert response["statusCode"] == 400
    assert body["error"]["code"] == "INVALID_JSON"


def test_direct_invocation_no_body_wrapper():
    event = {"amount": 25.0, "currency": "GBP", "card_token": "tok_valid_1234567890", "merchant_id": "m_direct"}
    response = handler.lambda_handler(event, FakeContext())
    body = json.loads(response["body"])
    assert response["statusCode"] == 200
    assert body["data"]["currency"] == "GBP"
