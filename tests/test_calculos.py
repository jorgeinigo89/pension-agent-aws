"""Pruebas de cálculo. Ejecutar desde la raíz:  PYTHONPATH=. python3 tests/test_calculos.py

Los valores esperados vienen de fuentes externas, no del código:
- Ley 73: el ejemplo de 'misprestaciones.com' (salario 1,000 diarios, veces SM 3.17, cuantía 25.60 %,
  19 incrementos de 2.096 % = 65.424 %). Con 1,488 semanas (500 + 19 x 52).
"""
import sqlite3
import sys
import tempfile
from pathlib import Path

from tools.calculos import calcular_pension_ley73, calcular_pension_ley97, proyectar_pension_por_acumulacion
from tools.ley97 import calcular_pension_ley97 as ley97_directo
from tools import parametros as p

RAIZ = Path(__file__).resolve().parent.parent
FALLOS = []


def check(nombre, condicion, detalle=""):
    print(("OK   " if condicion else "FAIL ") + nombre + (f"  {detalle}" if detalle and not condicion else ""))
    if not condicion:
        FALLOS.append(nombre)


def base_con_factor(edad, factor):
    ruta = Path(tempfile.mkdtemp()) / "factor.db"
    c = sqlite3.connect(ruta)
    c.executescript((RAIZ / "data" / "schema.sql").read_text(encoding="utf-8"))
    c.execute("INSERT INTO esperanza_vida_actuarial (edad, esperanza_anios, factor_anualidad_unitaria) VALUES (?,?,?)",
              (edad, 20.0, factor))
    c.commit()
    c.close()
    return str(ruta)


def main():
    # ---------- Ley 73 ----------
    r = calcular_pension_ley73({"salario_promedio_diario": 1000, "semanas_cotizadas": 1488, "edad": 65})
    check("ley73 ejemplo externo ok", r["ok"], str(r))
    if r["ok"]:
        check("ley73 veces SM = 3.17", round(r["veces_salario_minimo"], 2) == 3.17, str(r["veces_salario_minimo"]))
        check("ley73 cuantía 25.60 % e incremento 2.096 %",
              r["cuantia_basica_pct"] == 25.60 and r["incremento_pct_por_52_semanas"] == 2.096)
        check("ley73 19 incrementos", r["periodos_de_incremento"] == 19)
        check("ley73 porcentaje 65.424 %", abs(r["porcentaje_del_salario_antes_edad"] - 65.424) < 0.001,
              str(r["porcentaje_del_salario_antes_edad"]))
        check("ley73 mensual 19,899.80", abs(r["pension_mensual"] - 19899.80) < 0.01, str(r["pension_mensual"]))
        check("ley73 no aplica mínima", r["minima_garantizada_aplicada"] is False)

    r = calcular_pension_ley73({"salario_promedio_diario": 300, "semanas_cotizadas": 500, "edad": 60})
    check("ley73 mínima garantizada cuando la calculada es menor",
          r["ok"] and r["minima_garantizada_aplicada"] and r["pension_mensual"] == p.PMG_LEY73_2026_MENSUAL,
          str(r))

    # frontera de la tabla: 1.00 SM cae en el renglón 80 %; un centavo más, en el 77.11 %
    r1 = calcular_pension_ley73({"salario_promedio_diario": p.SM_GENERAL_2026_DIARIO, "semanas_cotizadas": 500, "edad": 65})
    r2 = calcular_pension_ley73({"salario_promedio_diario": p.SM_GENERAL_2026_DIARIO + 0.01, "semanas_cotizadas": 500, "edad": 65})
    check("ley73 frontera 1.00 SM -> 80 %", r1["ok"] and r1["cuantia_basica_pct"] == 80.0)
    check("ley73 frontera 1.00 SM + 0.01 -> 77.11 %", r2["ok"] and r2["cuantia_basica_pct"] == 77.11)

    r = calcular_pension_ley73({"salario_promedio_diario": 1000, "semanas_cotizadas": 499, "edad": 65})
    check("ley73 499 semanas rechazado", r["error"] == "no_cumple_requisito")
    r = calcular_pension_ley73({"salario_promedio_diario": 1000, "semanas_cotizadas": 1000, "edad": 59})
    check("ley73 edad 59 rechazada", r["error"] == "no_cumple_requisito")
    r = calcular_pension_ley73({"salario_promedio_diario": -1, "semanas_cotizadas": 1000, "edad": 65})
    check("ley73 salario negativo rechazado", r["error"] == "fuera_de_rango")
    r = calcular_pension_ley73({"salario_promedio_diario": 1000, "semanas_cotizadas": 1000, "edad": 62})
    check("ley73 edad 62 aplica 85 %", r["ok"] and r["porcentaje_por_edad"] == 0.85)

    # ---------- Ley 97 ----------
    r = ley97_directo({"edad": 65, "semanas_cotizadas": 1000, "saldo_cuenta_individual": 1_000_000})
    check("ley97 sin permiso: no da cifra", r["error"] == "factor_no_verificado")

    r = ley97_directo({"edad": 60, "semanas_cotizadas": 874, "saldo_cuenta_individual": 1_000_000},
                      ruta_base=base_con_factor(60, 15.0), permitir_factor_sin_verificar=True)
    check("ley97 874 semanas en 2026 rechazado", r["error"] == "no_cumple_requisito")
    r = ley97_directo({"edad": 59, "semanas_cotizadas": 1000, "saldo_cuenta_individual": 1_000_000},
                      ruta_base=base_con_factor(60, 15.0), permitir_factor_sin_verificar=True)
    check("ley97 edad 59 rechazada", r["error"] == "no_cumple_requisito")

    ruta = base_con_factor(65, 15.0)
    r = ley97_directo({"edad": 65, "semanas_cotizadas": 875, "saldo_cuenta_individual": 1_500_000},
                      ruta_base=ruta, permitir_factor_sin_verificar=True)
    check("ley97 875 semanas ok con factor de prueba", r["ok"], str(r))
    if r["ok"]:
        check("ley97 anual = saldo / factor", abs(r["pension_anual"] - 100_000) < 0.01, str(r["pension_anual"]))
        check("ley97 mensual = anual / 12", abs(r["pension_mensual"] - 8333.33) < 0.01, str(r["pension_mensual"]))

    r = ley97_directo({"edad": 65, "semanas_cotizadas": 1000, "saldo_cuenta_individual": 1},
                      ruta_base=base_con_factor(60, 15.0), permitir_factor_sin_verificar=True)
    check("ley97 factor de edad ausente -> error", r["error"] == "factor_no_encontrado")

    # ---------- Proyección ----------
    r = proyectar_pension_por_acumulacion({"edad_actual": 64, "saldo_actual": 0, "salario_diario": 100,
                                           "edad_retiro": 65, "rendimiento_real_neto": 0.0})
    esperado = 100 * 30.4 * 0.065 * 12
    check("proyección sin rendimiento = suma de cuotas", r["ok"] and abs(r["saldo_al_retiro"] - esperado) < 0.01,
          str(r))
    r = proyectar_pension_por_acumulacion({"edad_actual": 40, "saldo_actual": 100_000, "salario_diario": 200,
                                           "edad_retiro": 65, "rendimiento_real_neto": 0.035})
    check("proyección con rendimiento sube el saldo", r["ok"] and r["saldo_al_retiro"] > 100_000)
    r = proyectar_pension_por_acumulacion({"edad_actual": 40, "saldo_actual": 0, "salario_diario": 400,
                                           "edad_retiro": 65, "rendimiento_real_neto": 0.035})
    check("proyección por encima de 1 SM rechazada", r["error"] == "tramo_no_verificado")
    r = proyectar_pension_por_acumulacion({"edad_actual": 40, "saldo_actual": 0, "salario_diario": 200,
                                           "edad_retiro": 65, "rendimiento_real_neto": 0.5})
    check("rendimiento irreal rechazado", r["error"] == "fuera_de_rango")
    r = proyectar_pension_por_acumulacion({"edad_actual": 66, "saldo_actual": 0, "salario_diario": 200,
                                           "edad_retiro": 65, "rendimiento_real_neto": 0.03})
    check("edad de retiro menor que la actual rechazada", r["ok"] is False)

    print()
    print(f"fallos: {len(FALLOS)}")
    sys.exit(1 if FALLOS else 0)


if __name__ == "__main__":
    main()
