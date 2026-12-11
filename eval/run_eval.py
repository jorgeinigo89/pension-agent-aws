"""Arnés de evaluación de RollBot: corre eval/tareas.json y puntúa cada respuesta.

Modos:
  local  Importa runtime/agent_app.py de una raíz dada (HEAD o el árbol de trabajo),
         llama create_agent() sin memoria y registra respuesta, tiempo, tokens y
         herramientas usadas. Sirve para la línea base (HEAD) y para la versión actual.
  aws    Llama a la API pública desplegada (POST /ask). La API no devuelve las
         herramientas usadas, así que se toman de una corrida local con --herramientas-de.

Ejemplos (desde la raíz del repo):
  python3 eval/run_eval.py --modo local --raiz /tmp/rollbot_base --version base_local
  python3 eval/run_eval.py --modo local --raiz . --version despues_local
  python3 eval/run_eval.py --modo aws --version despues_aws --herramientas-de eval/salidas/despues_local.json
"""
from __future__ import annotations

import argparse
import asyncio
import importlib.util
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
TAREAS = EVAL_DIR / "tareas.json"
SALIDAS = EVAL_DIR / "salidas"
API_URL = "https://9h9743hp99.execute-api.us-east-2.amazonaws.com/prod/ask"


def puntuar(tarea: dict, respuesta: str, herramientas: list[str] | None) -> tuple[bool, str]:
    """Aplica los criterios de tareas.json. Devuelve (aprobada, motivo)."""
    texto = respuesta.lower()
    motivos = []
    si = tarea["palabras_si"]
    if si and not any(p.lower() in texto for p in si):
        motivos.append("falta palabra esperada")
    for p in tarea["palabras_no"]:
        if p.lower() in texto:
            motivos.append(f"contiene '{p}'")
    usadas = set(herramientas or [])
    if herramientas is not None:
        faltan = set(tarea["herramientas_requeridas"]) - usadas
        sobran = usadas & set(tarea["herramientas_prohibidas"])
        if faltan:
            motivos.append("falta herramienta " + ",".join(sorted(faltan)))
        if sobran:
            motivos.append("usa herramienta prohibida " + ",".join(sorted(sobran)))
    return (not motivos, "; ".join(motivos) or "ok")


def cargar_agente(raiz: Path):
    """Importa runtime/agent_app.py desde la raíz indicada, con su propio paquete de tools."""
    raiz = raiz.resolve()
    sys.path.insert(0, str(raiz))
    os.environ.setdefault("AWS_REGION", "us-east-2")
    os.environ.setdefault("AGENT_MODEL_ID", "us.amazon.nova-lite-v1:0")
    os.environ.setdefault("KB_ID", "D7RULMWZ0B")
    spec = importlib.util.spec_from_file_location("agent_app", raiz / "runtime" / "agent_app.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def correr_local(raiz: Path, tareas: list[dict]) -> list[dict]:
    modulo = cargar_agente(raiz)
    from agent.privacy import redact

    registros = []
    for tarea in tareas:
        inicio = time.perf_counter()
        # Mismo flujo que handler(): redactar la entrada, crear agente sin memoria y limpiar la salida.
        seguro, encontrado = redact(tarea["pregunta"])
        if encontrado:
            seguro += "\nLa solicitud contenía datos personales que fueron omitidos antes de procesarla."
        agente = modulo.create_agent([])
        resultado = asyncio.run(agente.invoke_async(seguro))
        tiempo = round(time.perf_counter() - inicio, 2)
        bruta = str(resultado)
        if hasattr(modulo, "strip_reasoning"):
            bruta = modulo.strip_reasoning(bruta)
        respuesta, _ = redact(bruta)
        herramientas = []
        for mensaje in agente.messages:
            for bloque in mensaje.get("content", []):
                if isinstance(bloque, dict) and "toolUse" in bloque:
                    herramientas.append(bloque["toolUse"]["name"])
        uso = resultado.metrics.accumulated_usage
        registros.append({
            "id": tarea["id"],
            "respuesta": respuesta,
            "tiempo_s": tiempo,
            "tokens_entrada": uso.get("inputTokens"),
            "tokens_salida": uso.get("outputTokens"),
            "tokens_total": uso.get("totalTokens"),
            "herramientas": herramientas,
        })
        print(tarea["id"], "listo", flush=True)
    return registros


def llamar_api(pregunta: str) -> dict:
    cuerpo = json.dumps({"question": pregunta, "session_id": uuid.uuid4().hex}).encode("utf-8")
    peticion = urllib.request.Request(API_URL, data=cuerpo, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(peticion, timeout=180) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return {"ok": False, "error": f"HTTP {error.code}: {error.read().decode('utf-8', 'replace')[:200]}"}


def correr_aws(tareas: list[dict], herramientas_de: dict[str, list[str]] | None) -> list[dict]:
    registros = []
    for tarea in tareas:
        inicio = time.perf_counter()
        datos = llamar_api(tarea["pregunta"])
        tiempo_cliente = round(time.perf_counter() - inicio, 2)
        uso = datos.get("usage") or {}
        registros.append({
            "id": tarea["id"],
            "respuesta": datos.get("answer", datos.get("error", "")),
            "tiempo_s": datos.get("elapsed_seconds", tiempo_cliente),
            "tokens_entrada": uso.get("input_tokens"),
            "tokens_salida": uso.get("output_tokens"),
            "tokens_total": uso.get("total_tokens"),
            "herramientas": (herramientas_de or {}).get(tarea["id"]),
        })
        print(tarea["id"], "listo", flush=True)
        time.sleep(0.6)  # la API limita a 2 rps
    return registros


def exportar_csv() -> None:
    """Une las salidas de todas las versiones en eval/resultados.csv (antes y después)."""
    import csv

    orden = ["base_local", "despues_local", "despues_aws"]
    columnas = ["id", "categoria", "version", "aprobada", "motivo", "tiempo_s",
                "tokens_entrada", "tokens_salida", "tokens_total", "herramientas"]
    with (EVAL_DIR / "resultados.csv").open("w", newline="", encoding="utf-8") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=columnas)
        escritor.writeheader()
        for version in orden:
            datos = json.loads((SALIDAS / f"{version}.json").read_text(encoding="utf-8"))
            for r in datos["registros"]:
                escritor.writerow({
                    "id": r["id"],
                    "categoria": r["categoria"],
                    "version": version,
                    "aprobada": "si" if r["aprobada"] else "no",
                    "motivo": r["motivo"],
                    "tiempo_s": r["tiempo_s"],
                    "tokens_entrada": r["tokens_entrada"],
                    "tokens_salida": r["tokens_salida"],
                    "tokens_total": r["tokens_total"],
                    "herramientas": " ".join(r["herramientas"] or []),
                })
    print("resultados.csv escrito")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--modo", choices=["local", "aws"])
    parser.add_argument("--raiz", default=str(EVAL_DIR.parent))
    parser.add_argument("--version")
    parser.add_argument("--herramientas-de", help="salida local de la que se toman las herramientas (modo aws)")
    parser.add_argument("--exportar", action="store_true", help="escribe eval/resultados.csv desde salidas/")
    args = parser.parse_args()
    if args.exportar:
        exportar_csv()
        return
    if not args.modo or not args.version:
        parser.error("--modo y --version son obligatorios salvo con --exportar")

    tareas = json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]
    if args.modo == "local":
        registros = correr_local(Path(args.raiz), tareas)
    else:
        herramientas_de = None
        if args.herramientas_de:
            previas = json.loads(Path(args.herramientas_de).read_text(encoding="utf-8"))
            herramientas_de = {r["id"]: r["herramientas"] for r in previas["registros"]}
        registros = correr_aws(tareas, herramientas_de)

    por_id = {r["id"]: r for r in registros}
    for tarea in tareas:
        r = por_id[tarea["id"]]
        aprobada, motivo = puntuar(tarea, r["respuesta"], r["herramientas"])
        r.update({"categoria": tarea["categoria"], "aprobada": aprobada, "motivo": motivo})

    SALIDAS.mkdir(exist_ok=True)
    salida = SALIDAS / f"{args.version}.json"
    salida.write_text(json.dumps({"version": args.version, "modo": args.modo, "registros": registros},
                                 ensure_ascii=False, indent=2), encoding="utf-8")
    aprobadas = sum(r["aprobada"] for r in registros)
    print(f"{args.version}: {aprobadas}/{len(registros)} aprobadas -> {salida}")


if __name__ == "__main__":
    main()
