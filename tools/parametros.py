"""Parámetros oficiales con su fuente y estado de verificación.

Regla: un valor marcado 'verificado' tiene fuente primaria (DOF, INEGI, CONASAMI, IMSS, CONSAR).
Un valor 'secundario' viene de fuentes periodísticas o de divulgación cruzadas; hay que confirmarlo
con la fuente primaria antes de usarlo en una respuesta pública.
"""
from __future__ import annotations

import math

# --- Valores de referencia 2026 ---
UMA_DIARIA_2026 = 117.31            # verificado: INEGI, DOF 9-ene-2026, vigente desde 1-feb-2026
SM_GENERAL_2026_DIARIO = 315.04     # verificado: CONASAMI, DOF 9-dic-2025, vigente 1-ene-2026
DIAS_ANIO = 365
DIAS_MES = 30.4                     # convención de la UMA mensual (UMA diaria x 30.4)

# Pensión mínima garantizada Ley 73 (mensual). Secundario: varias notas la dan en 10,636.54;
# una la da en 10,630. Confirmar en IMSS.
PMG_LEY73_2026_MENSUAL = 10636.54

# --- Ley 73: semanas y edades ---
SEMANAS_LEY73_MIN = 500             # secundario, coincide en varias fuentes; confirmar en LSS art. 162-167
EDAD_CESANTIA_MIN = 60              # verificado en varias fuentes
EDAD_VEJEZ = 65

# --- Ley 73: tabla del artículo 167 (LSS 1973) ---
# (límite superior en veces el salario mínimo general, cuantía básica %, incremento % por cada 52 semanas arriba de 500)
# Secundario: 22 renglones tomados de semanas-cotizadas.com.mx y cruzados con varias fuentes (filas 1, 2, 3-5 y 22 coinciden).
# Falta confirmar con el texto del artículo 167 vigente.
ART_167 = [
    (1.00, 80.00, 0.563), (1.25, 77.11, 0.814), (1.50, 58.18, 1.178), (1.75, 49.23, 1.430),
    (2.00, 42.67, 1.615), (2.25, 37.65, 1.756), (2.50, 33.68, 1.868), (2.75, 30.48, 1.958),
    (3.00, 27.83, 2.033), (3.25, 25.60, 2.096), (3.50, 23.70, 2.149), (3.75, 22.07, 2.195),
    (4.00, 20.65, 2.235), (4.25, 19.39, 2.271), (4.50, 18.29, 2.302), (4.75, 17.30, 2.330),
    (5.00, 16.41, 2.355), (5.25, 15.61, 2.377), (5.50, 14.88, 2.398), (5.75, 14.22, 2.416),
    (6.00, 13.62, 2.433), (math.inf, 13.00, 2.450),
]

# Porcentaje de la pensión según la edad de solicitud (cesantía). Secundario: el texto del artículo 156
# de la LSS (Ley 97) lo da así; para Ley 73 no se confirmó el artículo. Confirmar antes de usar.
PORCENTAJE_POR_EDAD = {60: 0.75, 61: 0.80, 62: 0.85, 63: 0.90, 64: 0.95, 65: 1.00}

# --- Ley 97: semanas mínimas (verificado para 2026-2031 con varias fuentes; 2021-2025 vienen de la base de referencia) ---
SEMANAS_LEY97 = {2021: 750, 2022: 775, 2023: 800, 2024: 825, 2025: 850,
                 2026: 875, 2027: 900, 2028: 925, 2029: 950, 2030: 975}
SEMANAS_LEY97_TOPE = 1000           # 2031 en adelante

# --- Cuotas RCV (LSS art. 168). Verificado en varias fuentes para 2026 con salario de hasta 1 SM. ---
TASA_PATRON_RETIRO = 0.02
TASA_PATRON_CYV_HASTA_1SM = 0.03150  # los tramos superiores a 1 SM no están verificados: no se modelan
TASA_TRABAJADOR_CYV = 0.01125
TASA_CUOTA_SOCIAL_CYV = 0.07143 * TASA_PATRON_CYV_HASTA_1SM  # 0.225%, aportación del Gobierno Federal

# --- Factor de anualidad: NO verificado. Debe venir de la tabla publicada por CONSAR. ---
EDAD_RETIRO_MIN = 60
EDAD_RETIRO_MAX = 70
