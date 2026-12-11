import json
import os
import re
import uuid
from typing import Any

import boto3
from botocore.exceptions import ClientError


REGION = os.environ.get("AWS_REGION", "us-east-2")
RUNTIME_ARN = os.environ.get("AGENT_RUNTIME_ARN", "")
ALLOWED_ORIGINS = os.environ.get("ALLOWED_ORIGINS", "").split(",")
client = boto3.client("bedrock-agentcore", region_name=REGION)
MODEL_NAMES = {
    "nova-lite": "Amazon Nova Lite",
    "nova-pro": "Amazon Nova Pro",
    "claude-haiku": "Claude Haiku",
    "claude-sonnet": "Claude Sonnet",
}


def model_label(model_id: str | None) -> str:
    if not model_id:
        return "Amazon Bedrock / AgentCore"
    name = next((label for key, label in MODEL_NAMES.items() if key in model_id), model_id)
    return f"{name} ({model_id}) · Amazon Bedrock / AgentCore"


def cors_headers(event: dict[str, Any]) -> dict[str, str]:
    headers = {
        "Content-Type": "application/json",
        "Vary": "Origin",
        "Access-Control-Allow-Headers": "Content-Type",
        "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
    }
    request_headers = event.get("headers") or {}
    origin = next((value for key, value in request_headers.items() if key.lower() == "origin"), None)
    if origin in ALLOWED_ORIGINS:
        headers["Access-Control-Allow-Origin"] = origin
    return headers


def response(event: dict[str, Any], status: int, body: dict[str, Any]) -> dict[str, Any]:
    return {
        "statusCode": status,
        "headers": cors_headers(event),
        "body": json.dumps(body, ensure_ascii=False),
    }


def parse_agent_response(raw: bytes) -> dict[str, Any]:
    payload = json.loads(raw)
    if not isinstance(payload, dict) or not isinstance(payload.get("answer"), str):
        raise ValueError("Invalid agent response")
    return payload


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    if event.get("httpMethod") == "OPTIONS":
        return response(event, 200, {"ok": True})
    if event.get("httpMethod") == "GET":
        return response(event, 200, {"ok": True, "status": "ready"})
    if event.get("httpMethod") != "POST":
        return response(event, 405, {"ok": False, "error": "method_not_allowed"})
    if not RUNTIME_ARN:
        return response(event, 500, {"ok": False, "error": "runtime_not_configured"})

    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return response(event, 400, {"ok": False, "error": "invalid_json"})

    if not isinstance(body, dict):
        return response(event, 400, {"ok": False, "error": "invalid_json"})
    question = body.get("question")
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 5000:
        return response(event, 400, {"ok": False, "error": "invalid_question"})
    session_id = body.get("session_id")
    if not isinstance(session_id, str) or not re.fullmatch(r"[a-f0-9]{32}", session_id):
        return response(event, 400, {"ok": False, "error": "invalid_session"})

    try:
        result = client.invoke_agent_runtime(
            agentRuntimeArn=RUNTIME_ARN,
            runtimeSessionId=f"web-{uuid.uuid4()}",
            payload=json.dumps({"prompt": question.strip(), "session_id": session_id}, ensure_ascii=False).encode("utf-8"),
        )
        raw = result["response"].read()
        payload = parse_agent_response(raw)
        answer = payload["answer"].strip()
        if not answer:
            return response(event, 502, {"ok": False, "error": "empty_agent_response"})
        return response(event, 200, {
            "ok": True,
            "answer": answer,
            "model_used": model_label(payload.get("model_id")),
            "elapsed_seconds": payload.get("elapsed_seconds"),
            "usage": payload.get("usage"),
            "selected_experts": payload.get("selected_experts", []),
            "sources_used": payload.get("sources_used", []),
            "routing_reasoning": payload.get("routing_reasoning"),
        })
    except ClientError as exc:
        error = exc.response.get("Error", {})
        print(f"AgentCore invocation failed: {error.get('Code', 'ClientError')}: {error.get('Message', '')}")
        return response(event, 502, {"ok": False, "error": "agent_unavailable"})
    except Exception as exc:
        print(f"AgentCore invocation failed: {type(exc).__name__}")
        return response(event, 502, {"ok": False, "error": "agent_unavailable"})
