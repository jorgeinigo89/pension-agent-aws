"""Cálculo de pensión Ley 73 (cesantía en edad avanzada y vejez).

Fórmula (LSS 1973, artículo 167 y siguientes):
  veces = salario promedio diario / salario mínimo general 2026
  cuantía básica % e incremento % = renglón de la tabla del artículo 167 que contiene 'veces'
  incrementos = floor((semanas - 500) / 52) * incremento %
  pensión anual = salario diario x 365 x (cuantía básica % + incrementos %), con tope de 100 %
  pensión mensual = pensión anual / 12 x porcentaje por edad
  si la pensión calculada es menor que la mínima garantizada, se paga la mínima garantizada

No incluye asignaciones familiares ni ayuda asistencial (pendiente de verificar).
"""
from __future__ import annotations

import math
from typing import Any

from tools import parametros as p
from tools.common import ToolError, en_rango, error, ok, validar_edad, validar_semanas


def _renglon(veces: float) -> tuple[float, float, float]:
    """Devuelve (límite, cuantía básica %, incremento %) del renglón que contiene 'veces'."""
    for limite, cuantia, incremento in p.ART_167:
        if veces <= limite:
            return limite, cuantia, incremento
    raise ToolError("fuera_de_tabla", "El salario queda fuera de la tabla del artículo 167.")  # no ocurre


def calcular_ley73_formula(salario_diario: float, semanas: float, edad: int) -> dict[str, Any]:
    """Cálculo puro, sin validación. Usar calcular_pension_ley73 desde las herramientas."""
    veces = salario_diario / p.SM_GENERAL_2026_DIARIO
    _, cuantia_pct, incremento_pct = _renglon(veces)

    periodos = max(0, math.floor((semanas - p.SEMANAS_LEY73_MIN) / 52))
    pct_total = (cuantia_pct + periodos * incremento_pct) / 100
    tope_aplicado = pct_total > 1.0
    pct_total = min(pct_total, 1.0)

    anual_antes_edad = salario_diario * p.DIAS_ANIO * pct_total
    porcentaje_edad = 1.0 if edad >= p.EDAD_VEJEZ else p.PORCENTAJE_POR_EDAD[edad]
    mensual_calculada = anual_antes_edad * porcentaje_edad / 12
    aplica_minima = mensual_calculada < p.PMG_LEY73_2026_MENSUAL
    mensual = max(mensual_calculada, p.PMG_LEY73_2026_MENSUAL)

    return {
        "veces_salario_minimo": round(veces, 4),
        "cuantia_basica_pct": cuantia_pct,
        "incremento_pct_por_52_semanas": incremento_pct,
        "periodos_de_incremento": periodos,
        "porcentaje_del_salario_antes_edad": round(pct_total * 100, 3),
        "tope_100_pct_aplicado": tope_aplicado,
        "porcentaje_por_edad": porcentaje_edad,
        "pension_calculada_mensual": round(mensual_calculada, 2),
        "pension_minima_garantizada_mensual": p.PMG_LEY73_2026_MENSUAL,
        "minima_garantizada_aplicada": aplica_minima,
        "pension_mensual": round(mensual, 2),
        "excluye": ["asignaciones familiares", "ayuda asistencial"],
    }


def calcular_pension_ley73(entrada: dict[str, Any]) -> dict[str, Any]:
    try:
        salario = en_rango("El salario promedio diario", entrada.get("salario_promedio_diario"), 1, 50_000)
        semanas = validar_semanas(entrada.get("semanas_cotizadas"))
        edad = validar_edad(entrada.get("edad"))
    except ToolError as e:
        return error(e.codigo, e.mensaje)

    if semanas < p.SEMANAS_LEY73_MIN:
        return error("no_cumple_requisito", f"La Ley 73 requiere al menos {p.SEMANAS_LEY73_MIN} semanas cotizadas.")
    if edad < p.EDAD_CESANTIA_MIN:
        return error("no_cumple_requisito", f"La edad mínima para pensionarse en Ley 73 es {p.EDAD_CESANTIA_MIN} años.")

    resultado = calcular_ley73_formula(salario, semanas, edad)
    modalidad = "vejez" if edad >= p.EDAD_VEJEZ else "cesantía en edad avanzada"
    return ok({"modalidad": modalidad, **resultado})
