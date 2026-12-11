"""buscar_normatividad: recuperación de fragmentos del corpus legal en una Knowledge Base de Bedrock.

Solo recupera fragmentos con sus citas. No genera respuesta: el modelo del agente redacta.
Requiere la variable de entorno KB_ID. Sin ella, la herramienta devuelve error en vez de adivinar.
"""
from __future__ import annotations

import os
from typing import Any

from tools.common import error, ok

REGION = os.environ.get("AWS_REGION", "us-east-2")
MAX_RESULTADOS = 10


def buscar_normatividad(query: str, k: int = 5, cliente: Any | None = None) -> dict[str, Any]:
    kb_id = os.environ.get("KB_ID", "")
    if not kb_id:
        return error("kb_no_configurada", "La búsqueda normativa no está configurada.")
    if not isinstance(query, str) or not 3 <= len(query.strip()) <= 500:
        return error("entrada_invalida", "La búsqueda debe tener entre 3 y 500 caracteres.")
    try:
        k = max(1, min(int(k), MAX_RESULTADOS))
    except (TypeError, ValueError):
        return error("entrada_invalida", "k debe ser un entero.")

    if cliente is None:  # pragma: no cover - requiere AWS
        import boto3
        cliente = boto3.client("bedrock-agent-runtime", region_name=REGION)

    respuesta = cliente.retrieve(
        knowledgeBaseId=kb_id,
        retrievalQuery={"text": query.strip()},
        retrievalConfiguration={"vectorSearchConfiguration": {"numberOfResults": k}},
    )
    fragmentos = [
        {
            "texto": r["content"]["text"],
            "fuente": r.get("location", {}).get("s3Location", {}).get("uri"),
            "puntaje": r.get("score"),
        }
        for r in respuesta.get("retrievalResults", [])
    ]
    return ok({"fragmentos": fragmentos})


def nombres_de_fuentes(resultado: dict[str, Any]) -> list[str]:
    """Nombres de archivo únicos (en orden) de los fragmentos recuperados, p. ej. FAQ_Banorte.md."""
    nombres: list[str] = []
    for fragmento in resultado.get("fragmentos", []):
        uri = fragmento.get("fuente") or ""
        nombre = uri.rsplit("/", 1)[-1]
        if nombre and nombre not in nombres:
            nombres.append(nombre)
    return nombres
