from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import boto3
from bedrock_agentcore import BedrockAgentCoreApp
from strands import Agent, tool
from strands.models import BedrockModel
from strands.types.content import Message

from agent.privacy import redact
from tools.afores import consultar_afores as consultar_afores_tool
from tools.calculos import calcular_pension_ley73 as ley73_tool
from tools.calculos import calcular_pension_ley97 as ley97_tool
from tools.calculos import proyectar_pension_por_acumulacion as proyeccion_tool
from tools.normatividad import buscar_normatividad as normatividad_tool


app = BedrockAgentCoreApp()
REGION = os.environ.get("AWS_REGION", "us-east-2")
MODEL_ID = os.environ.get("AGENT_MODEL_ID", "")
BASE_PATH = os.environ.get("BASE_PATH", "/app/data/afore_pension.db")
MEMORY_ID = os.environ.get("MEMORY_ID", "")

APP_DIR = Path(__file__).resolve().parent
ROOT = APP_DIR if (APP_DIR / "prompts").is_dir() else APP_DIR.parent
PROMPT_PATH = Path(os.environ.get("SYSTEM_PROMPT_PATH", ROOT / "prompts" / "system_prompt.md"))

with PROMPT_PATH.open("r", encoding="utf-8") as prompt_file:
    SYSTEM_PROMPT = prompt_file.read()


@tool
def buscar_normatividad(query: str, k: int = 5) -> dict[str, Any]:
    """Busca fragmentos legales y normativos de pensiones e incluye sus fuentes."""
    return normatividad_tool(query=query, k=k)


@tool
def consultar_afores(afore: str | None = None, anio: int | None = None) -> dict[str, Any]:
    """Consulta IRN y comisiones de AFORE desde la base de referencia."""
    return consultar_afores_tool(ruta_base=BASE_PATH, afore=afore, anio=anio)


@tool
def calcular_pension_ley73(
    edad: int,
    semanas_cotizadas: float,
    salario_promedio_diario: float,
) -> dict[str, Any]:
    """Calcula una pensión Ley 73 IMSS con los datos proporcionados."""
    return ley73_tool({
        "edad": edad,
        "semanas_cotizadas": semanas_cotizadas,
        "salario_promedio_diario": salario_promedio_diario,
    })


@tool
def calcular_pension_ley97(
    edad: int,
    semanas_cotizadas: float,
    saldo_cuenta_individual: float,
) -> dict[str, Any]:
    """Consulta si procede un cálculo Ley 97 y devuelve el resultado cuando el factor esté autorizado."""
    return ley97_tool({
        "edad": edad,
        "semanas_cotizadas": semanas_cotizadas,
        "saldo_cuenta_individual": saldo_cuenta_individual,
    })


@tool
def proyectar_pension_por_acumulacion(
    edad_actual: int,
    saldo_actual: float,
    salario_diario: float,
    edad_retiro: int = 65,
    rendimiento_real_neto: float = 0.0,
) -> dict[str, Any]:
    """Proyecta el saldo acumulado al retiro bajo los supuestos proporcionados."""
    return proyeccion_tool({
        "edad_actual": edad_actual,
        "saldo_actual": saldo_actual,
        "salario_diario": salario_diario,
        "edad_retiro": edad_retiro,
        "rendimiento_real_neto": rendimiento_real_neto,
    })


def create_agent(messages: list[Message]) -> Agent:
    model = BedrockModel(
        model_id=MODEL_ID,
        region_name=REGION,
        temperature=0.0,
    ) if MODEL_ID else None

    return Agent(
        model=model,
        messages=messages,
        system_prompt=SYSTEM_PROMPT,
        tools=[
            buscar_normatividad,
            consultar_afores,
            calcular_pension_ley73,
            calcular_pension_ley97,
            proyectar_pension_por_acumulacion,
        ],
        callback_handler=None,
    )


def load_history(client: Any, session_id: str) -> list[Message]:
    result = client.list_events(
        memoryId=MEMORY_ID,
        actorId="anonymous",
        sessionId=session_id,
        includePayloads=True,
        maxResults=10,
    )
    messages: list[Message] = []
    for event in sorted(result["events"], key=lambda item: item["eventTimestamp"]):
        for item in event["payload"]:
            conversational = item.get("conversational", {})
            text = conversational.get("content", {}).get("text")
            role = conversational.get("role")
            if isinstance(text, str) and role in ("USER", "ASSISTANT"):
                safe_text, _ = redact(text)
                messages.append({
                    "role": "user" if role == "USER" else "assistant",
                    "content": [{"text": safe_text}],
                })
    return messages


@app.entrypoint
async def handler(request: dict[str, Any]):
    prompt = request.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("prompt must be a non-empty string")
    session_id = request.get("session_id")
    if not isinstance(session_id, str) or not re.fullmatch(r"[a-f0-9]{32}", session_id):
        raise ValueError("session_id must be a 32-character lowercase hexadecimal token")
    if not MEMORY_ID:
        raise RuntimeError("MEMORY_ID is not configured")

    safe_prompt, found = redact(prompt)
    if found:
        safe_prompt = (
            f"{safe_prompt}\n"
            "La solicitud contenía datos personales que fueron omitidos antes de procesarla."
        )

    client = boto3.client("bedrock-agentcore", region_name=REGION)
    agent = create_agent(load_history(client, session_id))
    result = await agent.invoke_async(safe_prompt)
    answer, _ = redact(str(result))
    if not answer.strip():
        raise RuntimeError("Agent returned an empty response")
    client.create_event(
        memoryId=MEMORY_ID,
        actorId="anonymous",
        sessionId=session_id,
        eventTimestamp=datetime.now(timezone.utc),
        payload=[
            {"conversational": {"role": "USER", "content": {"text": safe_prompt}}},
            {"conversational": {"role": "ASSISTANT", "content": {"text": answer}}},
        ],
    )
    return {"answer": answer}


if __name__ == "__main__":
    app.run()
