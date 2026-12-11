"""Puntos de entrada de las herramientas de cálculo para AgentCore Gateway.

Ley 73 y proyección no necesitan la base de datos. Ley 97 la necesita para el factor de anualidad.
"""
from __future__ import annotations

import os
from typing import Any

from tools.ley73 import calcular_pension_ley73 as _ley73
from tools.ley97 import calcular_pension_ley97 as _ley97
from tools.proyeccion import proyectar_pension_por_acumulacion as _proyeccion


def calcular_pension_ley73(entrada: dict[str, Any]) -> dict[str, Any]:
    return _ley73(entrada)


def calcular_pension_ley97(entrada: dict[str, Any]) -> dict[str, Any]:
    # Los factores son una estimación etiquetada (no hay tabla oficial CONSAR); el resultado lo marca como no verificado.
    return _ley97(entrada, ruta_base=os.environ.get("BASE_PATH"), permitir_factor_sin_verificar=True)


def proyectar_pension_por_acumulacion(entrada: dict[str, Any]) -> dict[str, Any]:
    return _proyeccion(entrada)
