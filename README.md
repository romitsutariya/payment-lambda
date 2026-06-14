# Payment Lambda Demo

Demo AWS Lambda that processes payment events and emits structured error logs so a monitoring application can detect and alert on specific exception types.

## Project layout

```
payment-lambda/
├── lambda/
│   └── handler.py          # Lambda handler + PaymentException
├── cdk/
│   ├── app.py              # CDK app entry point
│   ├── cdk.json
│   ├── requirements.txt
│   └── stacks/
│       └── payment_lambda_stack.py   # Lambda + API GW + CloudWatch alarms
├── tests/
│   └── test_handler.py
├── .github/workflows/
│   └── deploy.yml          # GitHub Actions CI/CD
└── requirements-dev.txt
```

## Error codes emitted by the Lambda

| Code | HTTP | Meaning |
|---|---|---|
| `MISSING_FIELDS` | 400 | Required fields absent |
| `INVALID_AMOUNT` | 400 | Amount ≤ 0 or not a number |
| `AMOUNT_EXCEEDED` | 400 | Amount > 100 000 |
| `UNSUPPORTED_CURRENCY` | 400 | Currency not in USD/EUR/GBP/INR |
| `INVALID_CARD_TOKEN` | 400 | Token too short |
| `PAYMENT_DECLINED` | 400 | Card declined by bank |
| `INSUFFICIENT_FUNDS` | 400 | Card has no funds |
| `FRAUD_DETECTED` | 400 | Transaction flagged |
| `GATEWAY_ERROR` | 502 | Payment gateway down |
| `INTERNAL_ERROR` | 500 | Unexpected exception |

All errors are logged as structured JSON under the key `error_code`, which CloudWatch Metric Filters use to drive per-code alarms.

## Test card tokens

| Token prefix | Outcome |
|---|---|
| `tok_declined_*` | `PAYMENT_DECLINED` |
| `tok_insufficient_*` | `INSUFFICIENT_FUNDS` |
| `tok_fraud_*` | `FRAUD_DETECTED` |
| `tok_gateway_error_*` | `GATEWAY_ERROR` |
| anything else (≥10 chars) | `SUCCESS` |

## Local setup

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

## CDK deploy (manual)

```bash
cd cdk
pip install -r requirements.txt
npm install -g aws-cdk
cdk bootstrap          # first time only
cdk deploy --context alertEmail=you@example.com
```

## GitHub Actions secrets required

| Secret | Description |
|---|---|
| `AWS_ACCESS_KEY_ID` | IAM user access key ID |
| `AWS_SECRET_ACCESS_KEY` | IAM user secret access key |
| `ALERT_EMAIL` | Email address for CloudWatch alarm SNS notifications |

Add these under **Settings → Secrets and variables → Actions** in your GitHub repository.
