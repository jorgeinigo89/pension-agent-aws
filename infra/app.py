import aws_cdk as cdk
from stacks.github_oidc_stack import GithubOidcStack
from stacks.guardrail_stack import GuardrailStack

app = cdk.App()
env = cdk.Environment(region="us-east-2")

GithubOidcStack(app, "PensionAgentGithubOidc", env=env)
GuardrailStack(app, "PensionAgentGuardrail", env=env)

app.synth()
