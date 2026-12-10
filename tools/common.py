"""Piezas compartidas de las herramientas: errores, respuestas, base de solo lectura y rangos de entrada.

Las herramientas corren como Lambda detrás de AgentCore Gateway. Todas devuelven
un sobre {"ok": bool, ...} para que el agente reciba errores legibles en vez de excepciones.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

# Rangos de validación. Son límites de sentido común para rechazar entradas absurdas,
# no reglas legales. Revisar con la versión final de las fórmulas.
EDAD_MIN, EDAD_MAX = 18, 100
SEMANAS_MIN, SEMANAS_MAX = 0, 3000
SALARIO_MENSUAL_MIN, SALARIO_MENSUAL_MAX = 1.0, 500_000.0
SALDO_MIN, SALDO_MAX = 0.0, 100_000_000.0


class ToolError(Exception):
    """Error controlado de una herramienta. El mensaje es en español y apto para el usuario."""

    def __init__(self, codigo: str, mensaje: str):
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje


def ok(datos: dict[str, Any]) -> dict[str, Any]:
    return {"ok": True, **datos}


def error(codigo: str, mensaje: str) -> dict[str, Any]:
    return {"ok": False, "error": codigo, "mensaje": mensaje}


def en_rango(nombre: str, valor: Any, minimo: float, maximo: float) -> float:
    """Convierte a float y verifica el rango. Lanza ToolError si no cumple."""
    if isinstance(valor, bool):
        raise ToolError("entrada_invalida", f"{nombre} debe ser un número.")
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        raise ToolError("entrada_invalida", f"{nombre} debe ser un número.") from None
    if numero != numero or numero in (float("inf"), float("-inf")):  # NaN o infinito
        raise ToolError("entrada_invalida", f"{nombre} debe ser un número finito.")
    if not minimo <= numero <= maximo:
        raise ToolError(
            "fuera_de_rango",
            f"{nombre} debe estar entre {minimo:g} y {maximo:g}; recibí {numero:g}.",
        )
    return numero


def validar_edad(valor: Any) -> int:
    return int(en_rango("La edad", valor, EDAD_MIN, EDAD_MAX))


def validar_semanas(valor: Any) -> float:
    return en_rango("Las semanas cotizadas", valor, SEMANAS_MIN, SEMANAS_MAX)


def validar_salario_mensual(valor: Any) -> float:
    return en_rango("El salario mensual", valor, SALARIO_MENSUAL_MIN, SALARIO_MENSUAL_MAX)


def validar_saldo(valor: Any) -> float:
    return en_rango("El saldo de la cuenta individual", valor, SALDO_MIN, SALDO_MAX)


def abrir_base_solo_lectura(ruta: str | Path) -> sqlite3.Connection:
    """Abre la base en modo solo lectura. Si el archivo no existe, falla en vez de crearlo."""
    ruta = Path(ruta)
    if not ruta.exists():
        raise ToolError("base_no_disponible", "La base de datos de referencia no está disponible.")
    conexion = sqlite3.connect(f"file:{ruta}?mode=ro", uri=True)
    conexion.row_factory = sqlite3.Row
    return conexion
