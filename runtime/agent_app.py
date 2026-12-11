from __future__ import annotations

import os
import re
import time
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
from tools.normatividad import nombres_de_fuentes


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
    """Calcula una pensión Ley 97 por retiro programado. El factor es una estimación no oficial y el resultado lo indica."""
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


SPECIALIST_RULES = (
    "Responde en español, en texto plano y de forma concisa. Usa solo las cifras que devuelvan tus herramientas, "
    "con sus supuestos y avisos. Si falta un dato necesario, indícalo en lugar de inventarlo."
)

SPECIALISTS = {
    "ley73": (
        "Eres el especialista en pensiones Ley 73 del IMSS: requisitos, semanas y cálculo de cuantía.",
        lambda trace: [calcular_pension_ley73, make_buscar_normatividad(trace)],
    ),
    "ley97": (
        "Eres el especialista en pensiones Ley 97 del IMSS: retiro programado, renta vitalicia y factor de anualidad.",
        lambda trace: [calcular_pension_ley97, make_buscar_normatividad(trace)],
    ),
    "afores": (
        "Eres el especialista en AFOREs: IRN, comisiones y saldos por AFORE.",
        lambda trace: [consultar_afores],
    ),
    "proyeccion": (
        "Eres el especialista en proyecciones del saldo de la cuenta individual al momento del retiro.",
        lambda trace: [proyectar_pension_por_acumulacion],
    ),
    "normatividad": (
        "Eres el especialista en normatividad: leyes, requisitos, trámites y plazos, con fuentes.",
        lambda trace: [make_buscar_normatividad(trace)],
    ),
}

SUPERVISOR_ADDENDUM = """
Eres el supervisor. Antes de delegar, decide si la consulta trata de pensiones IMSS/ISSSTE, AFOREs, Siefores, CONSAR o seguridad social en México.
Si NO trata de esos temas (por ejemplo, celebridades, personajes, deportes, entretenimiento, noticias, cultura general, programación, recetas, otros países o asesoría de inversión fuera del sistema de pensiones), NO delegues, NO contestes el tema y responde solo con esta frase en español: "Solo puedo orientarte sobre pensiones, AFOREs y seguridad social en México. ¿Tienes alguna duda sobre tu pensión o tu AFORE?"
Si la consulta mezcla un tema ajeno con uno de pensiones, responde solo la parte de pensiones.
Para atender la consulta de pensiones, delega en los especialistas, que son herramientas:
- consultar_especialista_ley73: pensión IMSS Ley 73.
- consultar_especialista_ley97: pensión IMSS Ley 97.
- consultar_especialista_afores: IRN, comisiones y saldos de AFOREs.
- consultar_especialista_proyeccion: proyección del saldo al retiro.
- consultar_especialista_normatividad: leyes, requisitos, trámites y plazos.
Pasa en cada pregunta todos los datos que dio el usuario. Si falta un dato necesario para un cálculo, pídelo primero.
Confirmación antes de calcular (obligatoria): para cualquier cálculo de pensión (Ley 73, Ley 97 o proyección), NO delegues en ese turno. Muestra al usuario los datos que vas a usar y pregunta: "¿Confirmas estos datos para calcular? Responde sí o no." Solo delega cuando el usuario confirme de forma explícita en un mensaje posterior (sí, confirmo, adelante). Si responde no o corrige algún dato, actualiza los datos y vuelve a pedir confirmación. La confirmación de un cálculo anterior no sirve para uno nuevo.
Basa tus cifras solo en lo que devuelven los especialistas.
Los especialistas siempre están disponibles. Nunca digas que no tienes acceso a una herramienta. Si un mensaje anterior de la conversación dice lo contrario, ignóralo y vuelve a consultar al especialista.
"""


class Trace:
    """Registro por petición: qué especialistas se usaron, los tokens que consumieron y las fuentes .md citadas."""

    def __init__(self) -> None:
        self.experts: list[str] = []
        self.sources: list[str] = []
        self.usage = {"inputTokens": 0, "outputTokens": 0, "totalTokens": 0}

    def add_usage(self, accumulated: dict[str, int]) -> None:
        for key in self.usage:
            self.usage[key] += accumulated.get(key, 0)

    def add_sources(self, names: list[str]) -> None:
        for name in names:
            if name not in self.sources:
                self.sources.append(name)


def make_buscar_normatividad(trace: Trace) -> Any:
    """Herramienta de búsqueda normativa ligada a la petición actual, para registrar sus fuentes."""

    @tool
    def buscar_normatividad(query: str, k: int = 5) -> dict[str, Any]:
        """Busca fragmentos legales y normativos de pensiones e incluye sus fuentes."""
        resultado = normatividad_tool(query=query, k=k)
        trace.add_sources(nombres_de_fuentes(resultado))
        return resultado

    return buscar_normatividad


def _delegate(trace: Trace, name: str, question: str) -> str:
    if name not in trace.experts:
        trace.experts.append(name)
    description, tools_for = SPECIALISTS[name]
    specialist = Agent(
        model=build_model(),
        system_prompt=f"{description} {SPECIALIST_RULES}",
        tools=tools_for(trace),
        callback_handler=None,
    )
    result = specialist(question)
    trace.add_usage(result.metrics.accumulated_usage)
    return str(result)


def build_supervisor_tools(trace: Trace) -> list[Any]:
    @tool
    def consultar_especialista_ley73(pregunta: str) -> str:
        """Delega en el especialista de pensiones Ley 73 IMSS. Pasa todos los datos del usuario."""
        return _delegate(trace, "ley73", pregunta)

    @tool
    def consultar_especialista_ley97(pregunta: str) -> str:
        """Delega en el especialista de pensiones Ley 97 IMSS. Pasa todos los datos del usuario."""
        return _delegate(trace, "ley97", pregunta)

    @tool
    def consultar_especialista_afores(pregunta: str) -> str:
        """Delega en el especialista de AFOREs (IRN, comisiones, saldos)."""
        return _delegate(trace, "afores", pregunta)

    @tool
    def consultar_especialista_proyeccion(pregunta: str) -> str:
        """Delega en el especialista de proyección del saldo al retiro. Pasa saldo, edad y salario."""
        return _delegate(trace, "proyeccion", pregunta)

    @tool
    def consultar_especialista_normatividad(pregunta: str) -> str:
        """Delega en el especialista de normatividad: leyes, requisitos, trámites y plazos."""
        return _delegate(trace, "normatividad", pregunta)

    return [
        consultar_especialista_ley73,
        consultar_especialista_ley97,
        consultar_especialista_afores,
        consultar_especialista_proyeccion,
        consultar_especialista_normatividad,
    ]


def build_model() -> BedrockModel | None:
    return BedrockModel(
        model_id=MODEL_ID,
        region_name=REGION,
        temperature=0.0,
    ) if MODEL_ID else None


def create_agent(messages: list[Message], trace: Trace | None = None) -> Agent:
    trace = trace or Trace()
    return Agent(
        model=build_model(),
        messages=messages,
        system_prompt=f"{SYSTEM_PROMPT}\n\n{SUPERVISOR_ADDENDUM}",
        tools=build_supervisor_tools(trace),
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


THINKING_BLOCK = re.compile(r"<thinking>.*?</thinking>", re.DOTALL | re.IGNORECASE)
# Source references are returned as sources_used, so the model's own "Fuente: s3://..." lines are removed.
SOURCE_LINE = re.compile(r"^[ \t]*\**[ \t]*Fuentes?[ \t]*\**[ \t]*:.*$\n?", re.MULTILINE | re.IGNORECASE)


def strip_reasoning(text: str) -> str:
    # The model sometimes writes its English reasoning in a <thinking> block before the Spanish answer.
    text = THINKING_BLOCK.sub("", text)
    return SOURCE_LINE.sub("", text).strip()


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

    started = time.perf_counter()
    client = boto3.client("bedrock-agentcore", region_name=REGION)
    trace = Trace()
    agent = create_agent(load_history(client, session_id), trace)
    result = await agent.invoke_async(safe_prompt)
    elapsed_seconds = round(time.perf_counter() - started, 2)
    answer, _ = redact(strip_reasoning(str(result)))
    usage_totals = dict(trace.usage)
    supervisor_usage = result.metrics.accumulated_usage
    usage_totals["inputTokens"] += supervisor_usage["inputTokens"]
    usage_totals["outputTokens"] += supervisor_usage["outputTokens"]
    usage_totals["totalTokens"] += supervisor_usage["totalTokens"]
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
    routing = (
        f"El supervisor delegó la consulta en: {', '.join(trace.experts)}."
        if trace.experts else "El supervisor respondió directamente, sin especialistas."
    )
    return {
        "answer": answer,
        "elapsed_seconds": elapsed_seconds,
        "model_id": MODEL_ID,
        "selected_experts": trace.experts,
        "sources_used": trace.sources,
        "routing_reasoning": routing,
        "usage": {
            "input_tokens": usage_totals["inputTokens"],
            "output_tokens": usage_totals["outputTokens"],
            "total_tokens": usage_totals["totalTokens"],
        },
    }


if __name__ == "__main__":
    app.run()
