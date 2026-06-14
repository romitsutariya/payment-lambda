#!/usr/bin/env python3
import os
import aws_cdk as cdk
from stacks.payment_lambda_stack import PaymentLambdaStack

app = cdk.App()

env = cdk.Environment(
    account=os.environ.get("CDK_DEFAULT_ACCOUNT"),
    region=os.environ.get("CDK_DEFAULT_REGION", "us-east-1"),
)

PaymentLambdaStack(
    app,
    "PaymentLambdaStack",
    env=env,
    description="Demo payment Lambda with CloudWatch alarms for exception monitoring",
)

app.synth()
