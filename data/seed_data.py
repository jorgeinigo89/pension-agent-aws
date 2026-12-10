#!/usr/bin/env python3
"""
Script to create and populate the SQLite database:
agent_project/database/afore_pension.db
Contains official/benchmarked CONSAR, IMSS, and actuarial parameters.
"""
from pathlib import Path
import sqlite3

DB_DIR = Path(__file__).resolve().parent
DB_PATH = DB_DIR / "afore_pension.db"
SCHEMA_PATH = DB_DIR / "schema.sql"


def init_database():
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        cursor.executescript(f.read())

    # 1. AFORE Rendimientos Netos (IRN) por Siefore Generacional (corte 2026)
    rendimientos = [
        # Siefore 90-94 (trabajadores jóvenes, mayor renta variable)
        ("Profuturo", "Siefore 90-94", 6.84, 1),
        ("SURA", "Siefore 90-94", 6.52, 2),
        ("Citibanamex", "Siefore 90-94", 6.18, 3),
        ("XXI Banorte", "Siefore 90-94", 6.05, 4),
        ("Pensionissste", "Siefore 90-94", 5.92, 5),
        ("Principal", "Siefore 90-94", 5.75, 6),
        ("Coppel", "Siefore 90-94", 5.58, 7),
        ("Azteca", "Siefore 90-94", 5.42, 8),
        ("Inbursa", "Siefore 90-94", 5.30, 9),
        ("Invercap", "Siefore 90-94", 5.15, 10),

        # Siefore 85-89
        ("Profuturo", "Siefore 85-89", 6.75, 1),
        ("SURA", "Siefore 85-89", 6.43, 2),
        ("Citibanamex", "Siefore 85-89", 6.10, 3),
        ("XXI Banorte", "Siefore 85-89", 5.98, 4),
        ("Pensionissste", "Siefore 85-89", 5.86, 5),
        ("Principal", "Siefore 85-89", 5.67, 6),
        ("Coppel", "Siefore 85-89", 5.50, 7),
        ("Azteca", "Siefore 85-89", 5.35, 8),
        ("Inbursa", "Siefore 85-89", 5.25, 9),
        ("Invercap", "Siefore 85-89", 5.10, 10),

        # Siefore 80-84
        ("Profuturo", "Siefore 80-84", 6.48, 1),
        ("SURA", "Siefore 80-84", 6.22, 2),
        ("XXI Banorte", "Siefore 80-84", 5.90, 3),
        ("Citibanamex", "Siefore 80-84", 5.85, 4),
        ("Pensionissste", "Siefore 80-84", 5.72, 5),
        ("Principal", "Siefore 80-84", 5.55, 6),
        ("Coppel", "Siefore 80-84", 5.40, 7),
        ("Inbursa", "Siefore 80-84", 5.20, 8),
        ("Azteca", "Siefore 80-84", 5.18, 9),
        ("Invercap", "Siefore 80-84", 4.95, 10),

        # Siefore 70-74
        ("Profuturo", "Siefore 70-74", 6.12, 1),
        ("SURA", "Siefore 70-74", 5.95, 2),
        ("Citibanamex", "Siefore 70-74", 5.70, 3),
        ("XXI Banorte", "Siefore 70-74", 5.65, 4),
        ("Pensionissste", "Siefore 70-74", 5.50, 5),
        ("Principal", "Siefore 70-74", 5.35, 6),
        ("Inbursa", "Siefore 70-74", 5.15, 7),
        ("Coppel", "Siefore 70-74", 5.10, 8),
        ("Azteca", "Siefore 70-74", 5.02, 9),
        ("Invercap", "Siefore 70-74", 4.80, 10),

        # Siefore 60-64 (cercanos a retiro, portafolio más conservador)
        ("Profuturo", "Siefore 60-64", 5.65, 1),
        ("SURA", "Siefore 60-64", 5.52, 2),
        ("XXI Banorte", "Siefore 60-64", 5.38, 3),
        ("Pensionissste", "Siefore 60-64", 5.30, 4),
        ("Citibanamex", "Siefore 60-64", 5.25, 5),
        ("Principal", "Siefore 60-64", 5.10, 6),
        ("Inbursa", "Siefore 60-64", 4.98, 7),
        ("Coppel", "Siefore 60-64", 4.90, 8),
        ("Azteca", "Siefore 60-64", 4.82, 9),
        ("Invercap", "Siefore 60-64", 4.60, 10),

        # Siefore Básica de Pensiones (SB0 - ya pensionados o retiro inminente)
        ("Pensionissste", "Básica de Pensiones (SB0)", 5.20, 1),
        ("Profuturo", "Básica de Pensiones (SB0)", 5.15, 2),
        ("SURA", "Básica de Pensiones (SB0)", 5.10, 3),
        ("XXI Banorte", "Básica de Pensiones (SB0)", 5.02, 4),
        ("Citibanamex", "Básica de Pensiones (SB0)", 4.95, 5),
        ("Principal", "Básica de Pensiones (SB0)", 4.88, 6),
        ("Inbursa", "Básica de Pensiones (SB0)", 4.80, 7),
        ("Coppel", "Básica de Pensiones (SB0)", 4.75, 8),
        ("Azteca", "Básica de Pensiones (SB0)", 4.68, 9),
        ("Invercap", "Básica de Pensiones (SB0)", 4.52, 10),
    ]
    cursor.executemany(
        """INSERT INTO afore_rendimientos (afore, siefore, irn_porcentaje, ranking_siefore)
           VALUES (?, ?, ?, ?)""",
        rendimientos,
    )

    # 2. AFORE Comisiones (2025-2026 autorizadas por Junta de Gobierno de CONSAR)
    comisiones = [
        ("Pensionissste", 2026, 0.53, 410000.0),
        ("Citibanamex", 2026, 0.57, 1050000.0),
        ("XXI Banorte", 2026, 0.57, 1200000.0),
        ("Profuturo", 2026, 0.57, 980000.0),
        ("SURA", 2026, 0.57, 920000.0),
        ("Principal", 2026, 0.57, 340000.0),
        ("Coppel", 2026, 0.57, 420000.0),
        ("Azteca", 2026, 0.57, 260000.0),
        ("Inbursa", 2026, 0.57, 180000.0),
        ("Invercap", 2026, 0.57, 250000.0),
    ]
    cursor.executemany(
        """INSERT INTO afore_comisiones (afore, anio, comision_porcentaje, saldo_administrado_mdp)
           VALUES (?, ?, ?, ?)""",
        comisiones,
    )

    # 3. Requisitos de semanas cotizadas bajo Ley 97 (reforma Dic 2020)
    ley97_req = [
        (2021, 750, 60, 65, "Año inicial de reforma LSS 2020"),
        (2022, 775, 60, 65, "+25 semanas por año"),
        (2023, 800, 60, 65, "+25 semanas por año"),
        (2024, 825, 60, 65, "+25 semanas por año"),
        (2025, 850, 60, 65, "+25 semanas por año"),
        (2026, 875, 60, 65, "Año vigente 2026 (+25 semanas)"),
        (2027, 900, 60, 65, "+25 semanas por año"),
        (2028, 925, 60, 65, "+25 semanas por año"),
        (2029, 950, 60, 65, "+25 semanas por año"),
        (2030, 975, 60, 65, "+25 semanas por año"),
        (2031, 1000, 60, 65, "Tope meta definitivo de la reforma (1,000 semanas)"),
    ]
    cursor.executemany(
        """INSERT INTO ley97_requisitos (anio, semanas_minimas, edad_minima_cesantia, edad_minima_vejez, nota)
           VALUES (?, ?, ?, ?, ?)""",
        ley97_req,
    )

    # 4. Tabla Art. 167 Ley del Seguro Social 1973 (Cuantía básica e incrementos anuales)
    ley73_tabla = [
        (1, 1.00, 1.00, 80.00, 0.563),
        (2, 1.01, 1.25, 77.11, 0.814),
        (3, 1.26, 1.50, 58.18, 1.178),
        (4, 1.51, 1.75, 49.23, 1.430),
        (5, 1.76, 2.00, 42.67, 1.615),
        (6, 2.01, 2.25, 37.65, 1.756),
        (7, 2.26, 2.50, 33.68, 1.868),
        (8, 2.51, 2.75, 30.48, 1.958),
        (9, 2.76, 3.00, 27.83, 2.033),
        (10, 3.01, 3.25, 25.60, 2.096),
        (11, 3.26, 3.50, 23.70, 2.149),
        (12, 3.51, 3.75, 22.07, 2.195),
        (13, 3.76, 4.00, 20.65, 2.235),
        (14, 4.01, 4.25, 19.39, 2.271),
        (15, 4.26, 4.50, 18.29, 2.302),
        (16, 4.51, 4.75, 17.30, 2.330),
        (17, 4.76, 5.00, 16.41, 2.355),
        (18, 5.01, 5.25, 15.61, 2.377),
        (19, 5.26, 5.50, 14.88, 2.398),
        (20, 5.51, 5.75, 14.22, 2.416),
        (21, 5.76, 6.00, 13.62, 2.433),
        (22, 6.01, 25.00, 13.00, 2.450),
    ]
    cursor.executemany(
        """INSERT INTO ley73_tabla_art167 (id, veces_uma_min, veces_uma_max, porcentaje_cuantia_basica, porcentaje_incremento_anual)
           VALUES (?, ?, ?, ?, ?)""",
        ley73_tabla,
    )

    # 5. Parámetros actuariales y económicos vigentes (México)
    params = [
        ("UMA_DIARIA", 108.57, "MXN/día", "Valor diario de la Unidad de Medida y Actualización"),
        ("UMA_MENSUAL", 3300.53, "MXN/mes", "Valor mensual oficial de la UMA"),
        ("SALARIO_MINIMO_GENERAL", 248.93, "MXN/día", "Salario mínimo general diario"),
        ("TOPE_SALARIAL_COTIZACION_UMAS", 25.0, "UMAs", "Límite superior legal de cotización IMSS (Art. 28 LSS)"),
        ("TASA_INTERES_TECNICO_ACTUARIAL", 0.035, "anual", "Tasa técnica de descuento real para cálculo de Renta Vitalicia (CNSF)"),
        ("FACTOR_DECRETO_FOX", 1.11, "factor", "Incremento del 11% por Decreto Presidencial de 2004 en pensiones Ley 73"),
        ("FACTOR_ASIGNACION_CONYUGE", 0.15, "factor", "Asignación familiar del 15% por esposa o concubina (Art. 164 LSS 73)"),
        ("FACTOR_ASIGNACION_HIJO", 0.10, "factor", "Asignación familiar del 10% por hijo menor de 16 (o hasta 25 si estudia)"),
        ("FACTOR_AYUDA_ASISTENCIAL_SOLO", 0.15, "factor", "Ayuda asistencial del 15% cuando no hay cónyuge ni descendientes"),
        ("SEMANAS_BASE_LEY73", 500.0, "semanas", "Semanas mínimas para derecho y base de cuantía básica en Ley 73"),
    ]
    cursor.executemany(
        """INSERT INTO parametros_actuariales (clave, valor, unidad, descripcion)
           VALUES (?, ?, ?, ?)""",
        params,
    )

    # 6. Tabla de Esperanza de Vida y Factor Actuarial de Anualidad Unitaria (CNSF / IMSS)
    esperanzas = [
        (60, 22.4, 15.65),  # Edad 60: esperanza 22.4 años restantes, factor anualidad unitaria
        (61, 21.6, 15.20),
        (62, 20.8, 14.78),
        (63, 20.0, 14.34),
        (64, 19.2, 13.91),
        (65, 18.5, 13.48),  # Edad 65: retiro por vejez estándar
        (66, 17.7, 13.02),
        (67, 17.0, 12.58),
        (68, 16.2, 12.14),
        (69, 15.5, 11.68),
        (70, 14.8, 11.25),
    ]
    cursor.executemany(
        """INSERT INTO esperanza_vida_actuarial (edad, esperanza_anios, factor_anualidad_unitaria)
           VALUES (?, ?, ?)""",
        esperanzas,
    )

    conn.commit()
    conn.close()
    print(f"Database successfully created and seeded at: {DB_PATH}")


if __name__ == "__main__":
    init_database()
