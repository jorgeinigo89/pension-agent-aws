import aws_cdk as cdk
from stacks.github_oidc_stack import GithubOidcStack

app = cdk.App()
GithubOidcStack(
    app,
    "PensionAgentGithubOidc",
    env=cdk.Environment(region="us-east-2"),
)
app.synth()
