"""Cálculo de pensión Ley 97 por retiro programado (y referencia para renta vitalicia).

Fórmula:
  pensión anual = saldo de la cuenta individual / factor de anualidad a la edad de retiro
  pensión mensual = pensión anual / 12

No se encontró una tabla oficial de factores publicada por CONSAR. Los factores de la base son una
estimación propia; por eso el resultado siempre se marca como no verificado. Con
permitir_factor_sin_verificar=False (por defecto) el cálculo se niega a dar una cifra.
"""
from __future__ import annotations

from typing import Any

from tools import parametros as p
from tools.common import ToolError, abrir_base_solo_lectura, en_rango, error, ok, validar_edad, validar_saldo, validar_semanas


def semanas_requeridas(anio: int) -> int:
    if anio in p.SEMANAS_LEY97:
        return p.SEMANAS_LEY97[anio]
    if anio > 2030:
        return p.SEMANAS_LEY97_TOPE
    raise ToolError("anio_no_soportado", f"No hay requisito de semanas para el año {anio}.")


def leer_factor(ruta_base: str, edad: int) -> float:
    conexion = abrir_base_solo_lectura(ruta_base)
    try:
        fila = conexion.execute(
            "SELECT factor_anualidad_unitaria FROM esperanza_vida_actuarial WHERE edad = ?", (edad,)
        ).fetchone()
    finally:
        conexion.close()
    if fila is None:
        raise ToolError("factor_no_encontrado", f"No hay factor de anualidad para la edad {edad}.")
    return float(fila["factor_anualidad_unitaria"])


def calcular_pension_ley97(entrada: dict[str, Any], ruta_base: str | None = None,
                           anio: int = 2026, permitir_factor_sin_verificar: bool = False) -> dict[str, Any]:
    try:
        edad = validar_edad(entrada.get("edad"))
        semanas = validar_semanas(entrada.get("semanas_cotizadas"))
        saldo = validar_saldo(entrada.get("saldo_cuenta_individual"))
        if edad > p.EDAD_RETIRO_MAX:
            raise ToolError("fuera_de_rango", f"La edad para el cálculo debe ser como máximo {p.EDAD_RETIRO_MAX}.")
        requeridas = semanas_requeridas(anio)
    except ToolError as e:
        return error(e.codigo, e.mensaje)

    if edad < 60:
        return error("no_cumple_requisito", "La pensión por cesantía o vejez en Ley 97 requiere 60 años o más.")
    if semanas < requeridas:
        return error("no_cumple_requisito", f"En {anio} la Ley 97 requiere {requeridas} semanas; recibí {semanas:g}.")
    if not permitir_factor_sin_verificar:
        return error("factor_no_verificado",
                     "El factor de anualidad no está verificado con CONSAR. No se calcula la pensión todavía.")
    if ruta_base is None:
        return error("base_no_disponible", "Falta la base de referencia con los factores.")

    try:
        factor = leer_factor(ruta_base, edad)
    except ToolError as e:
        return error(e.codigo, e.mensaje)

    anual = saldo / factor
    modalidad = "vejez" if edad >= 65 else "cesantía en edad avanzada"
    return ok({
        "modalidad": modalidad,
        "modalidad_pension": "retiro programado (referencia; renta vitalicia usa la misma base)",
        "factor_anualidad": factor,
        "factor_verificado": False,
        "advertencia": "El factor de anualidad es una estimación propia, no una cifra oficial de CONSAR. Confirma la pensión con tu AFORE o con el IMSS.",
        "pension_anual": round(anual, 2),
        "pension_mensual": round(anual / 12, 2),
        "semanas_requeridas": requeridas,
        "nota": "Si la pensión mensual queda por debajo de la mínima garantizada, aplica la garantizada; su monto no está verificado.",
    })
