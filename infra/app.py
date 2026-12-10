import aws_cdk as cdk
from stacks.github_oidc_stack import GithubOidcStack
from stacks.guardrail_stack import GuardrailStack
from stacks.runtime_stack import RuntimeStack
from stacks.web_api_stack import WebApiStack

app = cdk.App()
env = cdk.Environment(region="us-east-2")

GithubOidcStack(app, "PensionAgentGithubOidc", env=env)
guardrail = GuardrailStack(app, "PensionAgentGuardrail", env=env)
runtime_stack = RuntimeStack(app, "PensionAgentRuntime", guardrail=guardrail, env=env)
WebApiStack(app, "PensionAgentWebApi", runtime=runtime_stack.runtime, env=env)

app.synth()
