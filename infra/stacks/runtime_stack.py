from aws_cdk import CfnOutput, Stack
from aws_cdk import aws_bedrockagentcore as agentcore
from aws_cdk import aws_iam as iam
from constructs import Construct


class RuntimeStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        guardrail: Stack,
        **kwargs,
    ):
        super().__init__(scope, construct_id, **kwargs)

        role = iam.Role(
            self,
            "PensionAgentRuntimeRole",
            assumed_by=iam.ServicePrincipal("bedrock-agentcore.amazonaws.com"),
        )
        role.add_to_policy(
            iam.PolicyStatement(
                actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
                resources=["*"],
            )
        )
        role.add_to_policy(
            iam.PolicyStatement(
                actions=["bedrock:Retrieve"],
                resources=["*"],
            )
        )

        memory = agentcore.CfnMemory(
            self,
            "ConversationMemory",
            name="pension_agent_sessions",
            event_expiry_duration=7,
            description="Short-term anonymous chat sessions",
        )
        role.add_to_policy(
            iam.PolicyStatement(
                actions=["bedrock-agentcore:CreateEvent", "bedrock-agentcore:ListEvents"],
                resources=[memory.attr_memory_arn],
            )
        )

        artifact = agentcore.AgentRuntimeArtifact.from_asset(
            "../",
            file="runtime/Dockerfile",
            exclude=[
                ".git",
                ".venv",
                "infra/.venv",
                "infra/cdk.out",
                "**/__pycache__",
            ],
        )

        runtime = agentcore.Runtime(
            self,
            "PensionAgentRuntime",
            runtime_name="pension_agent",
            agent_runtime_artifact=artifact,
            execution_role=role,
            network_configuration=agentcore.RuntimeNetworkConfiguration.using_public_network(),
            protocol_configuration=agentcore.ProtocolType.HTTP,
            platform_version=agentcore.PlatformVersion.V2,
            environment_variables={
                "AWS_REGION": self.region,
                "BASE_PATH": "/app/data/afore_pension.db",
                "AGENT_MODEL_ID": self.node.try_get_context("agent_model_id") or "",
                "KB_ID": self.node.try_get_context("kb_id") or "",
                "MEMORY_ID": memory.attr_memory_id,
            },
        )
        runtime.add_endpoint("PensionAgentEndpoint")
        self.runtime = runtime

        CfnOutput(self, "AgentRuntimeArn", value=runtime.agent_runtime_arn)
        CfnOutput(self, "AgentRuntimeId", value=runtime.agent_runtime_id)
        CfnOutput(self, "MemoryId", value=memory.attr_memory_id)
