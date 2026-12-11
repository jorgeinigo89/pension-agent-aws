import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

os.environ["AWS_EC2_METADATA_DISABLED"] = "true"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "infra"))

import aws_cdk as cdk
from aws_cdk.assertions import Match, Template

from stacks.web_api_stack import WebApiStack


class WebApiStackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app = cdk.App()
        env = cdk.Environment(account="123456789012", region="us-east-2")
        runtime = SimpleNamespace(
            agent_runtime_arn="arn:aws:bedrock-agentcore:us-east-2:123456789012:runtime/test-runtime",
        )
        cls.template = Template.from_stack(WebApiStack(app, "WebApi", runtime=runtime, env=env))

    def test_api_is_public_and_rate_limited(self):
        self.template.resource_count_is("AWS::Cognito::UserPool", 0)
        for method in ("GET", "POST"):
            self.template.has_resource_properties("AWS::ApiGateway::Method", {
                "HttpMethod": method,
                "AuthorizationType": "NONE",
            })
        self.template.has_resource_properties("AWS::ApiGateway::Stage", {
            "MethodSettings": Match.array_with([Match.object_like({
                "ThrottlingRateLimit": 2,
                "ThrottlingBurstLimit": 5,
            })]),
        })

    def test_runtime_and_default_endpoint_permissions(self):
        self.template.has_resource_properties("AWS::IAM::Policy", {
            "PolicyDocument": {
                "Statement": Match.array_with([Match.object_like({
                    "Action": "bedrock-agentcore:InvokeAgentRuntime",
                    "Resource": Match.array_with([
                        "arn:aws:bedrock-agentcore:us-east-2:123456789012:runtime/test-runtime",
                        "arn:aws:bedrock-agentcore:us-east-2:123456789012:runtime/test-runtime/runtime-endpoint/DEFAULT",
                    ]),
                })]),
            },
        })


if __name__ == "__main__":
    unittest.main()
