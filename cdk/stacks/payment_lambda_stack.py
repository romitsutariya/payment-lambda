from aws_cdk import (
    Stack,
    Duration,
    aws_lambda as _lambda,
    aws_logs as logs,
    aws_cloudwatch as cw,
    aws_cloudwatch_actions as cw_actions,
    aws_sns as sns,
    aws_sns_subscriptions as sns_subs,
    aws_apigateway as apigw,
    CfnOutput,
)
from constructs import Construct
import os


class PaymentLambdaStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        alert_email = self.node.try_get_context("alertEmail") or os.environ.get("ALERT_EMAIL", "")

        # ── Lambda ────────────────────────────────────────────────────────────
        payment_fn = _lambda.Function(
            self,
            "PaymentFunction",
            function_name="payment-processor-demo",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=_lambda.Code.from_asset("../lambda"),
            timeout=Duration.seconds(30),
            memory_size=256,
            description="Demo payment processor Lambda",
            environment={
                "LOG_LEVEL": "INFO",
                "ENVIRONMENT": self.node.try_get_context("environment") or "dev",
            },
            log_group=logs.LogGroup(
                self,
                "PaymentFunctionLogGroup",
                retention=logs.RetentionDays.ONE_WEEK,
            ),
        )

        # ── API Gateway ───────────────────────────────────────────────────────
        api = apigw.RestApi(
            self,
            "PaymentApi",
            rest_api_name="payment-api-demo",
            description="Demo payment API",
            deploy_options=apigw.StageOptions(
                stage_name="v1",
                logging_level=apigw.MethodLoggingLevel.INFO,
                data_trace_enabled=False,
            ),
        )

        payment_integration = apigw.LambdaIntegration(payment_fn, proxy=True)
        payments = api.root.add_resource("payments")
        payments.add_method("POST", payment_integration)

        # ── SNS topic for alerts ──────────────────────────────────────────────
        alert_topic = sns.Topic(
            self,
            "PaymentAlertTopic",
            topic_name="payment-lambda-alerts",
            display_name="Payment Lambda Exception Alerts",
        )
        if alert_email:
            alert_topic.add_subscription(sns_subs.EmailSubscription(alert_email))

        # ── CloudWatch Metric Filters (structured-log error codes) ────────────
        error_codes = [
            "PAYMENT_DECLINED",
            "INSUFFICIENT_FUNDS",
            "FRAUD_DETECTED",
            "GATEWAY_ERROR",
            "MISSING_FIELDS",
            "INVALID_AMOUNT",
            "AMOUNT_EXCEEDED",
            "UNSUPPORTED_CURRENCY",
            "INVALID_CARD_TOKEN",
            "INTERNAL_ERROR",
        ]

        for code in error_codes:
            metric_name = f"PaymentError_{code}"
            metric_filter = logs.MetricFilter(
                self,
                f"Filter_{code}",
                log_group=payment_fn.log_group,
                metric_namespace="PaymentLambda/Exceptions",
                metric_name=metric_name,
                filter_pattern=logs.FilterPattern.string_value(
                    "$.error_code", "=", code
                ),
                metric_value="1",
                default_value=0,
            )

            metric = cw.Metric(
                namespace="PaymentLambda/Exceptions",
                metric_name=metric_name,
                statistic="Sum",
                period=Duration.minutes(5),
            )

            alarm = cw.Alarm(
                self,
                f"Alarm_{code}",
                alarm_name=f"payment-{code.lower().replace('_', '-')}",
                alarm_description=f"Payment Lambda raised {code} exception",
                metric=metric,
                threshold=1,
                evaluation_periods=1,
                comparison_operator=cw.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
                treat_missing_data=cw.TreatMissingData.NOT_BREACHING,
            )
            alarm.add_alarm_action(cw_actions.SnsAction(alert_topic))

        # ── Lambda-level error alarm (unhandled / timeouts / OOM) ─────────────
        lambda_error_alarm = cw.Alarm(
            self,
            "LambdaErrorAlarm",
            alarm_name="payment-lambda-errors",
            alarm_description="Unhandled Lambda errors (timeouts, OOM, unhandled exceptions)",
            metric=payment_fn.metric_errors(
                period=Duration.minutes(5),
                statistic="Sum",
            ),
            threshold=1,
            evaluation_periods=1,
            comparison_operator=cw.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            treat_missing_data=cw.TreatMissingData.NOT_BREACHING,
        )
        lambda_error_alarm.add_alarm_action(cw_actions.SnsAction(alert_topic))

        # ── Throttle alarm ────────────────────────────────────────────────────
        throttle_alarm = cw.Alarm(
            self,
            "LambdaThrottleAlarm",
            alarm_name="payment-lambda-throttles",
            alarm_description="Lambda is being throttled",
            metric=payment_fn.metric_throttles(
                period=Duration.minutes(5),
                statistic="Sum",
            ),
            threshold=5,
            evaluation_periods=1,
            comparison_operator=cw.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            treat_missing_data=cw.TreatMissingData.NOT_BREACHING,
        )
        throttle_alarm.add_alarm_action(cw_actions.SnsAction(alert_topic))

        # ── Outputs ───────────────────────────────────────────────────────────
        CfnOutput(self, "ApiEndpoint", value=f"{api.url}payments", description="Payment API endpoint")
        CfnOutput(self, "LambdaArn", value=payment_fn.function_arn, description="Payment Lambda ARN")
        CfnOutput(self, "AlertTopicArn", value=alert_topic.topic_arn, description="SNS alert topic ARN")
