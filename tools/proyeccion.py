"""Proyección del saldo de la cuenta individual por acumulación (Ley 97).

Supuestos (se devuelven en la respuesta):
- Las aportaciones se hacen cada mes sobre el salario base de cotización, en pesos de hoy, sin crecimiento salarial.
- Cuotas RCV: patrón 2% (retiro) + patrón 3.150% + trabajador 1.125% + cuota social 0.225% (cesantía y vejez).
- El rendimiento es REAL y NETO de comisiones; lo da el usuario o el agente, no se inventa aquí.
- Solo se modela el salario de hasta 1 salario mínimo (tramos superiores no verificados).
"""
from __future__ import annotations

from typing import Any

from tools import parametros as p
from tools.common import ToolError, en_rango, error, ok, validar_edad, validar_saldo


def proyectar_saldo(saldo_actual: float, salario_diario: float, meses: int, rendimiento_real_neto: float) -> float:
    """Saldo al final de 'meses' meses. Mensual: saldo x (1+r_m) + aportación."""
    tasa_cuotas = p.TASA_PATRON_RETIRO + p.TASA_PATRON_CYV_HASTA_1SM + p.TASA_TRABAJADOR_CYV + p.TASA_CUOTA_SOCIAL_CYV
    aportacion = salario_diario * p.DIAS_MES * tasa_cuotas
    tasa_mensual = (1 + rendimiento_real_neto) ** (1 / 12) - 1
    saldo = saldo_actual
    for _ in range(meses):
        saldo = saldo * (1 + tasa_mensual) + aportacion
    return saldo


def proyectar_pension_por_acumulacion(entrada: dict[str, Any]) -> dict[str, Any]:
    try:
        edad_actual = validar_edad(entrada.get("edad_actual"))
        saldo = validar_saldo(entrada.get("saldo_actual"))
        salario = en_rango("El salario diario de cotización", entrada.get("salario_diario"), 1, 50_000)
        edad_retiro = int(en_rango("La edad de retiro", entrada.get("edad_retiro", 65), p.EDAD_RETIRO_MIN, p.EDAD_RETIRO_MAX))
        rendimiento = en_rango("El rendimiento real neto", entrada.get("rendimiento_real_neto"), -0.05, 0.15)
    except ToolError as e:
        return error(e.codigo, e.mensaje)

    if edad_retiro <= edad_actual:
        return error("entrada_invalida", "La edad de retiro debe ser mayor que la edad actual.")
    if salario > p.SM_GENERAL_2026_DIARIO:
        return error("tramo_no_verificado",
                     "Las cuotas por encima de 1 salario mínimo no están verificadas; no se proyecta todavía.")

    meses = (edad_retiro - edad_actual) * 12
    saldo_final = proyectar_saldo(saldo, salario, meses, rendimiento)
    return ok({
        "saldo_al_retiro": round(saldo_final, 2),
        "anios_al_retiro": edad_retiro - edad_actual,
        "aportacion_mensual": round(salario * p.DIAS_MES * (p.TASA_PATRON_RETIRO + p.TASA_PATRON_CYV_HASTA_1SM
                                                          + p.TASA_TRABAJADOR_CYV + p.TASA_CUOTA_SOCIAL_CYV), 2),
        "supuestos": {
            "pesos": "de hoy",
            "crecimiento_salarial": 0,
            "rendimiento_real_neto_anual": rendimiento,
            "cuotas_sobre_SBC": "6.5 % (2 + 3.150 + 1.125 + 0.225)",
        },
    })
