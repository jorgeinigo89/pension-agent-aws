import asyncio
import importlib.util
import json
import os
import unittest
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ["AWS_EC2_METADATA_DISABLED"] = "true"

from starlette.testclient import TestClient

from runtime import agent_app

spec = importlib.util.spec_from_file_location(
    "web_handler", Path(__file__).resolve().parents[1] / "lambda" / "handler.py"
)
web_handler = importlib.util.module_from_spec(spec)
spec.loader.exec_module(web_handler)

SESSION = "1234567890abcdef1234567890abcdef"


class FakeMemory:
    def __init__(self):
        self.events = {}

    def list_events(self, **kwargs):
        key = (kwargs["actorId"], kwargs["sessionId"])
        return {"events": list(reversed(self.events.get(key, [])))[:kwargs["maxResults"]]}

    def create_event(self, **kwargs):
        key = (kwargs["actorId"], kwargs["sessionId"])
        self.events.setdefault(key, []).append({
            "eventTimestamp": kwargs["eventTimestamp"],
            "payload": kwargs["payload"],
        })


class SessionMemoryTests(unittest.TestCase):
    def test_turns_are_redacted_recalled_and_isolated(self):
        memory = FakeMemory()
        observed_history = []

        class FakeResult:
            metrics = SimpleNamespace(accumulated_usage={"inputTokens": 120, "outputTokens": 40, "totalTokens": 160})

            def __str__(self):
                return "<thinking>User asked about privacy.</thinking>\n\nRespuesta al usuario@example.com"

        class FakeAgent:
            async def invoke_async(self, prompt):
                self.prompt = prompt
                return FakeResult()

        def make_agent(messages, trace=None):
            observed_history.append(messages)
            return FakeAgent()

        with patch.object(agent_app, "MEMORY_ID", "test-memory"), \
             patch.object(agent_app.boto3, "client", return_value=memory), \
             patch.object(agent_app, "create_agent", side_effect=make_agent):
            first = asyncio.run(agent_app.handler({
                "prompt": "Mi correo es usuario@example.com", "session_id": SESSION,
            }))
            asyncio.run(agent_app.handler({"prompt": "Continúa", "session_id": SESSION}))
            asyncio.run(agent_app.handler({"prompt": "Hola", "session_id": "f" * 32}))

        self.assertNotIn("usuario@example.com", first["answer"])
        self.assertNotIn("<thinking>", first["answer"])
        self.assertEqual(first["usage"]["total_tokens"], 160)
        self.assertGreaterEqual(first["elapsed_seconds"], 0)
        self.assertEqual(observed_history[0], [])
        self.assertEqual([m["role"] for m in observed_history[1]], ["user", "assistant"])
        self.assertNotIn("usuario@example.com", str(memory.events))
        self.assertEqual(observed_history[2], [])

    def test_events_are_loaded_in_chronological_order(self):
        memory = FakeMemory()
        for day in (2, 1):
            memory.create_event(
                actorId="anonymous", sessionId=SESSION,
                eventTimestamp=datetime(2026, 1, day, tzinfo=timezone.utc),
                payload=[{"conversational": {"role": "USER", "content": {"text": str(day)}}}],
            )
        self.assertEqual(
            [message["content"][0]["text"] for message in agent_app.load_history(memory, SESSION)],
            ["1", "2"],
        )

    def test_missing_memory_or_session_fails(self):
        with patch.object(agent_app, "MEMORY_ID", ""):
            with self.assertRaises(RuntimeError):
                asyncio.run(agent_app.handler({"prompt": "Hola", "session_id": SESSION}))
        with self.assertRaises(ValueError):
            asyncio.run(agent_app.handler({"prompt": "Hola", "session_id": "invalid"}))

    def test_bridge_passes_session_and_no_browser_history(self):
        class RuntimeClient:
            def invoke_agent_runtime(self, **kwargs):
                payload = json.loads(kwargs["payload"])
                self.asserted_payload = payload
                return {"response": BytesIO(b'{"answer":"ok"}')}

        client = RuntimeClient()
        with patch.object(web_handler, "RUNTIME_ARN", "arn"), \
             patch.object(web_handler, "client", client):
            result = web_handler.handler({
                "httpMethod": "POST",
                "body": json.dumps({"question": "Hola", "session_id": SESSION, "history": ["untrusted"]}),
            }, None)
            self.assertEqual(result["statusCode"], 200)
            self.assertEqual(client.asserted_payload, {"prompt": "Hola", "session_id": SESSION})
            invalid = web_handler.handler({
                "httpMethod": "POST",
                "body": json.dumps({"question": "Hola"}),
            }, None)
            self.assertEqual(invalid["statusCode"], 400)

    def test_bridge_scopes_memory_by_browser_session(self):
        class RuntimeClient:
            def __init__(self):
                self.sessions = []

            def invoke_agent_runtime(self, **kwargs):
                self.sessions.append(json.loads(kwargs["payload"])["session_id"])
                return {"response": BytesIO(b'{"answer":"ok"}')}

        other = "b" * 32
        client = RuntimeClient()
        with patch.object(web_handler, "RUNTIME_ARN", "arn"), \
             patch.object(web_handler, "client", client):
            for session in (SESSION, other, SESSION):
                event = {"httpMethod": "POST", "body": json.dumps({"question": "Hola", "session_id": session})}
                self.assertEqual(web_handler.handler(event, None)["statusCode"], 200)
        self.assertEqual(client.sessions, [SESSION, other, SESSION])

    def test_bridge_cors_only_allows_configured_origin(self):
        with patch.object(web_handler, "ALLOWED_ORIGINS", ["https://chatroll.com.mx"]):
            allowed = web_handler.handler({"httpMethod": "GET", "headers": {"Origin": "https://chatroll.com.mx"}}, None)
            denied = web_handler.handler({"httpMethod": "GET", "headers": {"origin": "https://example.com"}}, None)
        self.assertEqual(allowed["headers"]["Access-Control-Allow-Origin"], "https://chatroll.com.mx")
        self.assertNotIn("Access-Control-Allow-Origin", denied["headers"])

    def test_agentcore_http_response_matches_bridge(self):
        memory = FakeMemory()

        class FakeResult:
            metrics = SimpleNamespace(accumulated_usage={"inputTokens": 1, "outputTokens": 2, "totalTokens": 3})

            def __str__(self):
                return "Respuesta de prueba"

        class FakeAgent:
            async def invoke_async(self, prompt):
                return FakeResult()

        with patch.object(agent_app, "MEMORY_ID", "test-memory"), \
             patch.object(agent_app.boto3, "client", return_value=memory), \
             patch.object(agent_app, "create_agent", return_value=FakeAgent()):
            with TestClient(agent_app.app) as client:
                result = client.post("/invocations", json={"prompt": "Hola", "session_id": SESSION})
        self.assertEqual(result.status_code, 200)
        payload = web_handler.parse_agent_response(result.content)
        self.assertEqual(payload["answer"], "Respuesta de prueba")
        self.assertEqual(payload["usage"]["total_tokens"], 3)

    def test_strip_reasoning_removes_english_thinking_block(self):
        text = "<thinking>The user asks about Ley 97.</thinking>\n\nLa Ley 97 es..."
        self.assertEqual(agent_app.strip_reasoning(text), "La Ley 97 es...")


if __name__ == "__main__":
    unittest.main()
