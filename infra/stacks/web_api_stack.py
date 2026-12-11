from pathlib import Path

from aws_cdk import CfnOutput, Duration, Stack
from aws_cdk import aws_apigateway as apigateway
from aws_cdk import aws_bedrockagentcore as agentcore
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_iam as iam
from constructs import Construct


class WebApiStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        runtime: agentcore.Runtime,
        **kwargs,
    ):
        super().__init__(scope, construct_id, **kwargs)

        origins = ["https://chatroll.com.mx", "http://localhost:8765"]

        handler = lambda_.Function(
            self,
            "PensionAgentWebHandler",
            runtime=lambda_.Runtime.PYTHON_3_13,
            handler="handler.handler",
            code=lambda_.Code.from_asset(
                str(Path(__file__).resolve().parents[2] / "lambda"),
                exclude=["__pycache__", "*.pyc"],
            ),
            timeout=Duration.seconds(60),
            environment={
                "AGENT_RUNTIME_ARN": runtime.agent_runtime_arn,
                "ALLOWED_ORIGINS": ",".join(origins),
            },
        )
        handler.add_to_role_policy(
            iam.PolicyStatement(
                actions=["bedrock-agentcore:InvokeAgentRuntime"],
                resources=[
                    runtime.agent_runtime_arn,
                    f"{runtime.agent_runtime_arn}/runtime-endpoint/DEFAULT",
                ],
            )
        )

        api = apigateway.RestApi(
            self,
            "PensionAgentWebApi",
            rest_api_name="pension-agent-web",
            description="Public API for the RollBot chat interface (rate limited)",
            deploy_options=apigateway.StageOptions(
                throttling_rate_limit=2,
                throttling_burst_limit=5,
            ),
            default_cors_preflight_options=apigateway.CorsOptions(
                allow_origins=origins,
                allow_methods=["POST", "GET", "OPTIONS"],
                allow_headers=["Content-Type"],
            ),
        )
        api.add_gateway_response(
            "DefaultClientError",
            type=apigateway.ResponseType.DEFAULT_4_XX,
            response_headers={"Access-Control-Allow-Origin": "'https://chatroll.com.mx'"},
        )
        api.add_gateway_response(
            "DefaultServerError",
            type=apigateway.ResponseType.DEFAULT_5_XX,
            response_headers={"Access-Control-Allow-Origin": "'https://chatroll.com.mx'"},
        )
        integration = apigateway.LambdaIntegration(handler)
        ask = api.root.add_resource("ask")
        ask.add_method("POST", integration)
        api.root.add_method("GET", integration)

        CfnOutput(self, "WebApiUrl", value=api.url)
