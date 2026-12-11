"""Pruebas sin pytest. Ejecutar desde la raíz del repo:  PYTHONPATH=. python3 tests/test_tools.py"""
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

from tools.afores import consultar_afores
from tools.calculos import calcular_pension_ley73, calcular_pension_ley97, proyectar_pension_por_acumulacion
from tools.common import ToolError, validar_edad, validar_salario_mensual
from tools.normatividad import buscar_normatividad, nombres_de_fuentes

RAIZ = Path(__file__).resolve().parent.parent
FALLOS = []


def check(nombre, condicion, detalle=""):
    print(("OK   " if condicion else "FAIL ") + nombre + (f"  {detalle}" if detalle and not condicion else ""))
    if not condicion:
        FALLOS.append(nombre)


def base_de_prueba() -> str:
    """Construye una base temporal desde schema.sql con datos mínimos de prueba."""
    ruta = Path(tempfile.mkdtemp()) / "prueba.db"
    conexion = sqlite3.connect(ruta)
    conexion.executescript((RAIZ / "data" / "schema.sql").read_text(encoding="utf-8"))
    conexion.executemany(
        "INSERT INTO afore_rendimientos (afore, siefore, irn_porcentaje, ranking_siefore, fecha_corte) VALUES (?,?,?,?,?)",
        [("Profuturo", "Siefore 90-94", 6.84, 1, "2026-06"), ("XXI Banorte", "Siefore 90-94", 6.1, 2, "2026-06")],
    )
    conexion.executemany(
        "INSERT INTO afore_comisiones (afore, anio, comision_porcentaje, saldo_administrado_mdp) VALUES (?,?,?,?)",
        [("Profuturo", 2026, 0.57, 1000.0), ("XXI Banorte", 2026, 0.57, 1200.0)],
    )
    conexion.commit()
    conexion.close()
    return str(ruta)


def main():
    base = base_de_prueba()

    # --- validación de rangos ---
    try:
        validar_edad(17)
        check("edad 17 rechazada", False)
    except ToolError as e:
        check("edad 17 rechazada", e.codigo == "fuera_de_rango")
    try:
        validar_edad("abc")
        check("edad no numérica rechazada", False)
    except ToolError as e:
        check("edad no numérica rechazada", e.codigo == "entrada_invalida")
    try:
        validar_salario_mensual(float("nan"))
        check("NaN rechazado", False)
    except ToolError:
        check("NaN rechazado", True)
    try:
        validar_salario_mensual(True)
        check("booleano rechazado como salario", False)
    except ToolError:
        check("booleano rechazado como salario", True)

    # --- AFORES ---
    r = consultar_afores(base)
    check("afores: devuelve rendimientos", r["ok"] and len(r["rendimientos"]) == 2)
    check("afores: fecha de corte presente", r["fecha_corte"] == "2026-06")
    r = consultar_afores(base, afore="banorte")
    check("afores: búsqueda parcial sin acentos", r["ok"] and r["rendimientos"][0]["afore"] == "XXI Banorte")
    r = consultar_afores(base, afore="inexistente")
    check("afores: AFORE inexistente", r["ok"] is False and r["error"] == "afore_no_encontrada")
    r = consultar_afores(base, anio=2026)
    check("afores: filtro por año", r["ok"] and len(r["comisiones"]) == 2)
    r = consultar_afores("/ruta/que/no/existe.db")
    check("afores: base ausente no se crea", r["ok"] is False and r["error"] == "base_no_disponible"
          and not os.path.exists("/ruta/que/no/existe.db"))

    # --- inyección SQL: el afore se trata como texto ---
    r = consultar_afores(base, afore="x' OR '1'='1")
    check("afores: entrada con comillas no abre la tabla", r["ok"] is False)

    # --- normatividad sin configuración ---
    os.environ.pop("KB_ID", None)
    r = buscar_normatividad("semanas para cesantía")
    check("normatividad sin KB_ID devuelve error", r["ok"] is False and r["error"] == "kb_no_configurada")
    os.environ["KB_ID"] = "kb-prueba"
    r = buscar_normatividad("ab")
    check("normatividad: consulta demasiado corta", r["error"] == "entrada_invalida")

    class ClienteBedrock:
        def retrieve(self, **kwargs):
            self.kwargs = kwargs
            return {"retrievalResults": [{
                "content": {"text": "Fragmento de prueba"},
                "location": {"s3Location": {"uri": "s3://corpus/corpus/ley97.md"}},
                "score": 0.9,
            }]}

    cliente = ClienteBedrock()
    r = buscar_normatividad(" requisitos Ley 97 ", k=3, cliente=cliente)
    check("normatividad: consulta la KB configurada",
          cliente.kwargs["knowledgeBaseId"] == "kb-prueba"
          and cliente.kwargs["retrievalQuery"] == {"text": "requisitos Ley 97"}
          and cliente.kwargs["retrievalConfiguration"]["vectorSearchConfiguration"]["numberOfResults"] == 3)
    check("normatividad: conserva fragmento, fuente y puntaje",
          r["ok"] and r["fragmentos"] == [{
              "texto": "Fragmento de prueba", "fuente": "s3://corpus/corpus/ley97.md", "puntaje": 0.9,
          }])
    check("normatividad: nombres de fuente únicos y sin duplicados",
          nombres_de_fuentes({"fragmentos": [
              {"fuente": "s3://corpus/processed_corpus/FAQ_Banorte.md"},
              {"fuente": "s3://corpus/processed_corpus/FAQ_Banorte.md"},
              {"fuente": "s3://corpus/processed_corpus/faq_ley_97.md"},
              {"fuente": None},
          ]}) == ["FAQ_Banorte.md", "faq_ley_97.md"]
          and nombres_de_fuentes({"ok": False, "error": "kb_no_configurada"}) == [])

    print()
    print(f"fallos: {len(FALLOS)}")
    sys.exit(1 if FALLOS else 0)


if __name__ == "__main__":
    main()
