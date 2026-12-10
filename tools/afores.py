"""consultar_afores: rendimiento neto (IRN) y comisión por AFORE, desde la base de referencia.

Solo lee la base. Devuelve también la fecha de corte para que el agente pueda decir qué tan vigentes son los datos.
"""
from __future__ import annotations

import unicodedata
from typing import Any

from tools.common import ToolError, abrir_base_solo_lectura, error, ok


def _normalizar(texto: str) -> str:
    """Minúsculas y sin acentos, para comparar nombres de AFORE."""
    sin_acentos = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in sin_acentos if not unicodedata.combining(c)).lower().strip()


def consultar_afores(ruta_base: str, afore: str | None = None, anio: int | None = None) -> dict[str, Any]:
    """Devuelve IRN por AFORE y comisiones. Si se da `afore`, filtra por coincidencia parcial."""
    try:
        conexion = abrir_base_solo_lectura(ruta_base)
    except ToolError as e:
        return error(e.codigo, e.mensaje)

    try:
        rendimientos = [dict(r) for r in conexion.execute(
            "SELECT afore, siefore, irn_porcentaje, ranking_siefore, fecha_corte "
            "FROM afore_rendimientos ORDER BY ranking_siefore, afore")]
        comisiones_sql = "SELECT afore, anio, comision_porcentaje, saldo_administrado_mdp FROM afore_comisiones"
        parametros: list[Any] = []
        if anio is not None:
            comisiones_sql += " WHERE anio = ?"
            parametros.append(int(anio))
        comisiones = [dict(r) for r in conexion.execute(comisiones_sql + " ORDER BY afore", parametros)]
    finally:
        conexion.close()

    if afore:
        buscado = _normalizar(afore)
        rendimientos = [r for r in rendimientos if buscado in _normalizar(r["afore"])]
        comisiones = [c for c in comisiones if buscado in _normalizar(c["afore"])]
        if not rendimientos and not comisiones:
            return error("afore_no_encontrada", f"No encontré la AFORE '{afore}' en la base de referencia.")

    fechas = sorted({r["fecha_corte"] for r in rendimientos if r.get("fecha_corte")})
    return ok({
        "rendimientos": rendimientos,
        "comisiones": comisiones,
        "fecha_corte": fechas[-1] if fechas else None,
        "advertencia": "Datos de referencia: verificar vigencia con CONSAR antes de usarlos en una respuesta pública.",
    })
