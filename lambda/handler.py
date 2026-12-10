import json
import os
import re
import uuid
from typing import Any

import boto3


REGION = os.environ.get("AWS_REGION", "us-east-2")
RUNTIME_ARN = os.environ.get("AGENT_RUNTIME_ARN", "")
client = boto3.client("bedrock-agentcore", region_name=REGION)


def cors_headers() -> dict[str, str]:
    return {
        "Content-Type": "application/json",
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Headers": "Content-Type",
        "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
    }


def response(status: int, body: dict[str, Any]) -> dict[str, Any]:
    return {
        "statusCode": status,
        "headers": cors_headers(),
        "body": json.dumps(body, ensure_ascii=False),
    }


def extract_answer(raw: bytes) -> str:
    payload = json.loads(raw)
    if not isinstance(payload, dict) or not isinstance(payload.get("answer"), str):
        raise ValueError("Invalid agent response")
    return payload["answer"].strip()


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    if event.get("httpMethod") == "OPTIONS":
        return response(200, {"ok": True})
    if event.get("httpMethod") == "GET":
        return response(200, {"ok": True, "status": "ready"})
    if event.get("httpMethod") != "POST":
        return response(405, {"ok": False, "error": "method_not_allowed"})
    if not RUNTIME_ARN:
        return response(500, {"ok": False, "error": "runtime_not_configured"})

    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return response(400, {"ok": False, "error": "invalid_json"})

    if not isinstance(body, dict):
        return response(400, {"ok": False, "error": "invalid_json"})
    question = body.get("question")
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 5000:
        return response(400, {"ok": False, "error": "invalid_question"})
    session_id = body.get("session_id")
    if not isinstance(session_id, str) or not re.fullmatch(r"[a-f0-9]{32}", session_id):
        return response(400, {"ok": False, "error": "invalid_session"})

    try:
        result = client.invoke_agent_runtime(
            agentRuntimeArn=RUNTIME_ARN,
            runtimeSessionId=f"web-{uuid.uuid4()}",
            payload=json.dumps({"prompt": question.strip(), "session_id": session_id}, ensure_ascii=False).encode("utf-8"),
        )
        raw = result["response"].read()
        answer = extract_answer(raw)
        if not answer:
            return response(502, {"ok": False, "error": "empty_agent_response"})
        return response(200, {
            "ok": True,
            "answer": answer,
            "model_used": "Amazon Bedrock / AgentCore",
        })
    except Exception as exc:
        print(f"AgentCore invocation failed: {type(exc).__name__}")
        return response(502, {"ok": False, "error": "agent_unavailable"})
