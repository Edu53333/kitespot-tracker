"""
processor.py — KiteSpot Tracker
Limpia y estructura los datos crudos del scraper en un DataFrame de Pandas.
Incluye la matriz Beaufort estricta para recomendación de tamaño de cometa.
"""

import re
import math
import pandas as pd
from datetime import datetime
from typing import Union


# ─────────────────────────────────────────────────────────────────────────────
# Conversión de dirección en grados → texto con emoji
# ─────────────────────────────────────────────────────────────────────────────
DIRECTION_MAP = {
    (0,   22):  "⬆️ N",
    (22,  67):  "↗️ NE",
    (67,  112): "➡️ E",
    (112, 157): "↘️ SE",
    (157, 202): "⬇️ S",
    (202, 247): "↙️ SO",
    (247, 292): "⬅️ O",
    (292, 337): "↖️ NO",
    (337, 360): "⬆️ N",
}


def degrees_to_compass(degrees) -> str:
    """Convierte grados (0-360) a texto con dirección cardinal y emoji."""
    try:
        deg = float(degrees) % 360
        for (low, high), label in DIRECTION_MAP.items():
            if low <= deg < high:
                return label
        return f"{deg:.0f}°"
    except (ValueError, TypeError):
        return str(degrees)


# ─────────────────────────────────────────────────────────────────────────────
# Matriz Beaufort de recomendación de cometa
# Basada en RACHA MÁXIMA × PESO del rider
# ─────────────────────────────────────────────────────────────────────────────

# Franjas de peso en kg (clave = límite superior de la franja)
# Un rider de 75 kg cae en la franja 80 (≤80)
_WEIGHT_BRACKETS = [40, 50, 60, 70, 80, 90, 100, 110, 120]

# Matriz: {fuerza_beaufort: {peso_bracket: "tamaño"}}
_KITE_MATRIX = {
    4: {   # Fuerza 4 — 11 a 16 nudos
        40:  "7m²",
        50:  "8-9m²",
        60:  "10m²",
        70:  "11m²",
        80:  "12+m²",
        90:  "14+m²",
        100: "14+m²",
        110: "14+m²",
        120: "14+m²",
    },
    5: {   # Fuerza 5 — 17 a 21 nudos
        40:  "6m²",
        50:  "6-7m²",
        60:  "7-8m²",
        70:  "8-9m²",
        80:  "10m²",
        90:  "10m²",
        100: "11-12m²",
        110: "12+m²",
        120: "12+m²",
    },
    6: {   # Fuerza 6 — 22 a 27 nudos
        40:  "5m²",
        50:  "5-6m²",
        60:  "6-7m²",
        70:  "7-8m²",
        80:  "8-9m²",
        90:  "9m²",
        100: "9-10m²",
        110: "10+m²",
        120: "10+m²",
    },
    7: {   # Fuerza 7 — 28 a 33 nudos
        40:  "4m²",
        50:  "4-5m²",
        60:  "5m²",
        70:  "5-6m²",
        80:  "6-7m²",
        90:  "7m²",
        100: "8m²",
        110: "8-9m²",
        120: "8-9m²",
    },
}

# Rangos Beaufort: (knots_min, knots_max_inclusive, fuerza)
_BEAUFORT_RANGES = [
    (11, 16, 4),
    (17, 21, 5),
    (22, 27, 6),
    (28, 33, 7),
]

# Tabla de referencia completa para mostrar en la UI
# Formato: lista de (rango_kt, fuerza, dict peso→size)
KITE_REFERENCE_TABLE = [
    {
        "fuerza":  f"F{force}",
        "rango":   f"{lo}–{hi} kt",
        **{str(w): _KITE_MATRIX[force][w] for w in _WEIGHT_BRACKETS},
    }
    for lo, hi, force in _BEAUFORT_RANGES
]


def get_kite_size(weight_kg: float, max_gust_knots: float) -> str:
    """
    Calcula el tamaño de cometa recomendado basándose en la RACHA MÁXIMA
    y el peso del rider, usando la matriz Beaufort estricta.

    Args:
        weight_kg:       Peso del rider en kilogramos.
        max_gust_knots:  Racha máxima de viento en nudos.

    Returns:
        String con el tamaño recomendado (ej: "9m²", "7-8m²") o mensaje de alerta.
    """
    try:
        gust = float(max_gust_knots)
        weight = float(weight_kg)
    except (TypeError, ValueError):
        return "—"

    # ── Regla de seguridad: rachas extremas ──────────────────────────────────
    if gust > 33:
        return "⚠️ PELIGRO"

    # ── Viento insuficiente ──────────────────────────────────────────────────
    if gust < 11:
        return "— (< F4)"

    # ── Buscar fuerza Beaufort ───────────────────────────────────────────────
    beaufort = None
    for lo, hi, force in _BEAUFORT_RANGES:
        if lo <= gust <= hi:
            beaufort = force
            break
    if beaufort is None:
        return "—"

    # ── Buscar franja de peso (primer bracket ≥ weight) ─────────────────────
    weight_key = None
    for bracket in _WEIGHT_BRACKETS:
        if weight <= bracket:
            weight_key = bracket
            break
    if weight_key is None:
        weight_key = 120  # rider muy pesado → usar la franja máxima

    return _KITE_MATRIX[beaufort][weight_key]


def get_gust_warning(avg_wind: float, max_gust: float) -> dict:
    """
    Evalúa si las condiciones son peligrosamente racheadas.

    Regla: si (max_gust − avg_wind) ≥ 8 kt → condición de alerta.

    Returns:
        dict con 'alert' (bool), 'spread' (float), 'message' (str), 'level' (str).
    """
    try:
        spread = float(max_gust) - float(avg_wind)
    except (TypeError, ValueError):
        return {"alert": False, "spread": 0, "message": "", "level": "ok"}

    if max_gust > 33:
        return {
            "alert": True,
            "spread": spread,
            "message": "⚠️ PELIGRO — Rachas extremas (>33 kt). No navegar.",
            "level": "danger",
        }
    if spread >= 8:
        return {
            "alert": True,
            "spread": spread,
            "message": f"⚠️ Viento muy racheado (+{spread:.0f} kt sobre promedio). Navega con precaución.",
            "level": "warning",
        }
    return {"alert": False, "spread": spread, "message": "", "level": "ok"}


# ─────────────────────────────────────────────────────────────────────────────
# Helpers internos
# ─────────────────────────────────────────────────────────────────────────────

def _to_float(value) -> Union[float, None]:
    """Convierte un valor a float, manejando strings con comas, '-', etc."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        if math.isnan(float(value)):
            return None
        return float(value)
    s = str(value).strip().replace(",", ".")
    s = re.sub(r"[a-zA-Z\s]+", "", s)
    if s in ("", "-", "—", "N/A"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _parse_hours(hours_raw: list, dates_raw: list = None) -> list:
    """
    Construye etiquetas de tiempo desde datos crudos de Windguru.
    Formatos soportados: ints (hora 0-23), strings ('00h'), timestamps Unix.
    """
    labels = []
    for h in hours_raw:
        try:
            h_int = int(float(str(h).replace("h", "").strip()))
            if 0 <= h_int <= 23:
                labels.append(f"{h_int:02d}:00")
            else:
                dt = datetime.utcfromtimestamp(h_int)
                labels.append(dt.strftime("%d/%m %H:%M"))
        except (ValueError, TypeError, OSError):
            labels.append(str(h))
    return labels


# ─────────────────────────────────────────────────────────────────────────────
# Procesamiento principal
# ─────────────────────────────────────────────────────────────────────────────

def build_dataframe(raw_data: dict) -> pd.DataFrame:
    """
    Construye un DataFrame limpio desde los datos crudos del scraper.

    Args:
        raw_data: dict con claves 'hours', 'wind_knots', 'gust_knots',
                  'direction', 'dates' (todas listas).

    Returns:
        DataFrame con columnas [Hora, Viento_Nudos, Rachas_Nudos, Direccion, Direccion_Grados]

    Raises:
        ValueError: Si los datos son inválidos o vacíos.
    """
    if not raw_data or "error" in raw_data:
        raise ValueError(raw_data.get("error", "Datos de scraping vacíos o inválidos."))

    wind_raw  = raw_data.get("wind_knots", [])
    gust_raw  = raw_data.get("gust_knots", [])
    hours_raw = raw_data.get("hours", [])
    dir_raw   = raw_data.get("direction", [])
    dates_raw = raw_data.get("dates", [])

    if not wind_raw:
        raise ValueError("No se encontraron datos de velocidad del viento.")

    n = len(wind_raw)
    hours_raw = hours_raw[:n] if hours_raw else [f"{i*3 % 24:02d}:00" for i in range(n)]
    gust_raw  = gust_raw[:n]  if gust_raw  else [None] * n
    dir_raw   = dir_raw[:n]   if dir_raw   else [None] * n

    wind_vals    = [_to_float(v) for v in wind_raw]
    gust_vals    = [_to_float(v) for v in gust_raw]
    dir_vals_raw = [_to_float(v) for v in dir_raw]
    dir_labels   = [degrees_to_compass(d) if d is not None else "—" for d in dir_vals_raw]
    hour_labels  = _parse_hours(hours_raw, dates_raw)

    df = pd.DataFrame({
        "Hora":             hour_labels,
        "Viento_Nudos":     wind_vals,
        "Rachas_Nudos":     gust_vals,
        "Direccion":        dir_labels,
        "Direccion_Grados": dir_vals_raw,
    })

    df = df.dropna(subset=["Viento_Nudos"])
    df = df[df["Viento_Nudos"] > 0].copy()

    df["Viento_Nudos"] = pd.to_numeric(df["Viento_Nudos"], errors="coerce")
    df["Rachas_Nudos"] = pd.to_numeric(df["Rachas_Nudos"], errors="coerce")

    # Si las rachas son nulas, estimar como viento × 1.2
    mask = df["Rachas_Nudos"].isna()
    df.loc[mask, "Rachas_Nudos"] = (df.loc[mask, "Viento_Nudos"] * 1.2).round(1)

    return df.reset_index(drop=True)


def apply_kite_rules(
    df: pd.DataFrame,
    min_wind: float = 15.0,
    max_gust: float = 30.0,
) -> pd.DataFrame:
    """
    Aplica las reglas de navegación y añade la columna 'Estado'.

    - ✅ Navegable:          viento ≥ min_wind AND rachas ≤ max_gust
    - ⚠️ Viento débil:       viento < min_wind AND rachas ≤ max_gust
    - 💨 Rachas peligrosas:  rachas > max_gust
    - ❌ No navegable:        resto
    """
    df = df.copy()

    conditions = [
        df["Rachas_Nudos"] > max_gust,
        (df["Viento_Nudos"] >= min_wind) & (df["Rachas_Nudos"] <= max_gust),
        (df["Viento_Nudos"] < min_wind)  & (df["Rachas_Nudos"] <= max_gust),
    ]
    choices = [
        "💨 Rachas peligrosas",
        "✅ Navegable",
        "⚠️ Viento débil",
    ]

    df["Estado"] = pd.Series([
        next(
            (choice for cond, choice in zip(conditions, choices) if cond.iloc[i]),
            "❌ No navegable",
        )
        for i in range(len(df))
    ])

    return df


def get_summary_stats(df: pd.DataFrame) -> dict:
    """
    Calcula estadísticas resumen del pronóstico.

    Returns:
        dict con métricas clave para mostrar en el dashboard.
    """
    if df.empty:
        return {
            "total_horas": 0, "horas_navegables": 0,
            "viento_promedio": 0.0, "viento_max": 0.0,
            "racha_max": 0.0, "mejor_hora": "—",
        }

    navegable = df[df["Estado"] == "✅ Navegable"]
    return {
        "total_horas":      int(len(df)),
        "horas_navegables": int(len(navegable)),
        "viento_promedio":  float(round(df["Viento_Nudos"].mean(), 1)),
        "viento_max":       float(round(df["Viento_Nudos"].max(), 1)),
        "racha_max":        float(round(df["Rachas_Nudos"].max(), 1)),
        "mejor_hora": (
            str(navegable.loc[navegable["Viento_Nudos"].idxmax(), "Hora"])
            if not navegable.empty else "—"
        ),
    }
