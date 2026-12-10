-- Schema for agent_project/database/afore_pension.db

CREATE TABLE IF NOT EXISTS afore_rendimientos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    afore TEXT NOT NULL,
    siefore TEXT NOT NULL,
    irn_porcentaje REAL NOT NULL,
    ranking_siefore INTEGER,
    fecha_corte TEXT DEFAULT '2026-06'
);

CREATE TABLE IF NOT EXISTS afore_comisiones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    afore TEXT NOT NULL,
    anio INTEGER NOT NULL,
    comision_porcentaje REAL NOT NULL,
    saldo_administrado_mdp REAL
);

CREATE TABLE IF NOT EXISTS ley97_requisitos (
    anio INTEGER PRIMARY KEY,
    semanas_minimas INTEGER NOT NULL,
    edad_minima_cesantia INTEGER DEFAULT 60,
    edad_minima_vejez INTEGER DEFAULT 65,
    nota TEXT
);

CREATE TABLE IF NOT EXISTS ley73_tabla_art167 (
    id INTEGER PRIMARY KEY,
    veces_uma_min REAL NOT NULL,
    veces_uma_max REAL NOT NULL,
    porcentaje_cuantia_basica REAL NOT NULL,
    porcentaje_incremento_anual REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS parametros_actuariales (
    clave TEXT PRIMARY KEY,
    valor REAL NOT NULL,
    unidad TEXT NOT NULL,
    descripcion TEXT
);

CREATE TABLE IF NOT EXISTS esperanza_vida_actuarial (
    edad INTEGER PRIMARY KEY,
    esperanza_anios REAL NOT NULL,
    factor_anualidad_unitaria REAL NOT NULL
);
