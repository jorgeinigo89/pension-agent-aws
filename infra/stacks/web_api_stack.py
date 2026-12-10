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

        handler = lambda_.Function(
            self,
            "PensionAgentWebHandler",
            runtime=lambda_.Runtime.PYTHON_3_13,
            handler="handler.handler",
            code=lambda_.Code.from_asset("../lambda"),
            timeout=Duration.seconds(60),
            environment={
                "AGENT_RUNTIME_ARN": runtime.agent_runtime_arn,
            },
        )
        handler.add_to_role_policy(
            iam.PolicyStatement(
                actions=["bedrock-agentcore:InvokeAgentRuntime"],
                resources=[runtime.agent_runtime_arn],
            )
        )

        api = apigateway.RestApi(
            self,
            "PensionAgentWebApi",
            rest_api_name="pension-agent-web",
            description="Public web API for the RollBot chat interface",
            default_cors_preflight_options=apigateway.CorsOptions(
                allow_origins=apigateway.Cors.ALL_ORIGINS,
                allow_methods=["POST", "GET", "OPTIONS"],
                allow_headers=["Content-Type", "X-Api-Key"],
            ),
        )
        integration = apigateway.LambdaIntegration(handler)
        ask = api.root.add_resource("ask")
        ask.add_method("POST", integration)
        api.root.add_method("GET", integration)

        CfnOutput(self, "WebApiUrl", value=api.url)
