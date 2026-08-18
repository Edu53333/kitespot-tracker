"""
app.py — KiteSpot Tracker
Dashboard interactivo de Streamlit para kitesurfistas.
Scraping de Windguru + procesamiento de datos + visualización con semáforo.
"""

import os
import re
import json
import time
import streamlit as st
import pandas as pd
import altair as alt
from dotenv import load_dotenv

from scraper import scrape_windguru, DEFAULT_WINDGURU_URL
from processor import (
    build_dataframe, apply_kite_rules, get_summary_stats,
    get_kite_size, get_gust_warning, KITE_REFERENCE_TABLE,
)

# ─────────────────────────────────────────────────────────────────────────────
# Sistema de spots favoritos
# ─────────────────────────────────────────────────────────────────────────────
_APP_DIR   = os.path.dirname(os.path.abspath(__file__))
SPOTS_FILE = os.path.join(_APP_DIR, "spots.json")

# Spots predefinidos — se usan si el archivo no existe todavía
_DEFAULT_SPOTS: dict[str, str] = {
    "Tarifa":                  "https://www.windguru.cz/43",
    "El Médano (Tenerife)":    "https://www.windguru.cz/48",
    "Fuerteventura (Sotavento)": "https://www.windguru.cz/57",
    "Varkiza (Grecia)":        "https://www.windguru.cz/1",
    "Essaouira (Marruecos)":   "https://www.windguru.cz/37",
}


def load_spots() -> dict[str, str]:
    """Carga los spots desde el archivo JSON. Crea el archivo con los defaults si no existe."""
    if os.path.exists(SPOTS_FILE):
        try:
            with open(SPOTS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and data:
                    return data
        except Exception:
            pass
    save_spots(_DEFAULT_SPOTS)
    return dict(_DEFAULT_SPOTS)


def save_spots(spots: dict[str, str]) -> None:
    """Guarda los spots en el archivo JSON."""
    with open(SPOTS_FILE, "w", encoding="utf-8") as f:
        json.dump(spots, f, ensure_ascii=False, indent=2)


# ─────────────────────────────────────────────────────────────────────────────
# Configuración de la página
# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="KiteSpot Tracker",
    page_icon="🪁",
    layout="wide",
    initial_sidebar_state="expanded",
)

load_dotenv()

# ─────────────────────────────────────────────────────────────────────────────
# CSS personalizado — diseño premium
# ─────────────────────────────────────────────────────────────────────────────
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=Space+Grotesk:wght@400;500;600;700&display=swap');

    /* Variables de color */
    :root {
        --ocean-deep:   #0a1628;
        --ocean-mid:    #0d2137;
        --ocean-light:  #1a3a5c;
        --wave-blue:    #1e6fa8;
        --sky-blue:     #38a8f5;
        --foam-white:   #e8f4fd;
        --wind-green:   #22c55e;
        --gust-orange:  #f97316;
        --danger-red:   #ef4444;
        --warn-yellow:  #eab308;
        --text-primary: #f0f8ff;
        --text-muted:   #8bafc8;
        --card-bg:      rgba(255,255,255,0.04);
        --card-border:  rgba(56,168,245,0.15);
        --card-shadow:  0 4px 24px rgba(0,0,0,0.3);
    }

    /* Fondo global */
    .stApp {
        background: linear-gradient(160deg, var(--ocean-deep) 0%, var(--ocean-mid) 50%, #0c1e30 100%);
        font-family: 'Inter', sans-serif;
        color: var(--text-primary);
    }

    /* Ocultar elementos por defecto de Streamlit */
    #MainMenu, footer, header { visibility: hidden; }
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }

    /* ── Sidebar ── */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #071120 0%, #0d1f33 100%);
        border-right: 1px solid var(--card-border);
    }
    [data-testid="stSidebar"] .stMarkdown h3 {
        color: var(--sky-blue);
        font-family: 'Space Grotesk', sans-serif;
        font-size: 0.85rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.12em;
        margin-top: 1.5rem;
        margin-bottom: 0.5rem;
    }

    /* ── Título principal ── */
    .main-title {
        font-family: 'Space Grotesk', sans-serif;
        font-size: clamp(2rem, 4vw, 3.2rem);
        font-weight: 700;
        color: var(--text-primary);
        letter-spacing: -0.02em;
        line-height: 1.1;
    }
    .main-subtitle {
        font-size: 1rem;
        color: var(--text-muted);
        font-weight: 400;
        margin-top: 0.25rem;
        margin-bottom: 1.5rem;
    }
    .spot-badge {
        display: inline-block;
        background: rgba(56,168,245,0.12);
        border: 1px solid rgba(56,168,245,0.3);
        color: var(--sky-blue);
        font-size: 0.78rem;
        font-weight: 600;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        padding: 0.2rem 0.7rem;
        border-radius: 99px;
        margin-bottom: 0.6rem;
    }

    /* ── Tarjetas de métricas ── */
    .metric-card {
        background: var(--card-bg);
        border: 1px solid var(--card-border);
        border-radius: 14px;
        padding: 1.1rem 1.4rem;
        box-shadow: var(--card-shadow);
        backdrop-filter: blur(8px);
        transition: transform 0.2s ease, box-shadow 0.2s ease;
    }
    .metric-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 32px rgba(0,0,0,0.4);
    }
    .metric-label {
        font-size: 0.72rem;
        font-weight: 600;
        letter-spacing: 0.1em;
        text-transform: uppercase;
        color: var(--text-muted);
        margin-bottom: 0.35rem;
    }
    .metric-value {
        font-family: 'Space Grotesk', sans-serif;
        font-size: 2rem;
        font-weight: 700;
        color: var(--text-primary);
        line-height: 1;
    }
    .metric-unit {
        font-size: 0.85rem;
        color: var(--text-muted);
        font-weight: 400;
        margin-left: 0.2rem;
    }
    .metric-green  .metric-value { color: var(--wind-green); }
    .metric-orange .metric-value { color: var(--gust-orange); }
    .metric-blue   .metric-value { color: var(--sky-blue); }

    /* ── Sección de gráfico ── */
    .section-header {
        font-family: 'Space Grotesk', sans-serif;
        font-size: 1.05rem;
        font-weight: 600;
        color: var(--text-primary);
        margin-bottom: 0.75rem;
        margin-top: 1.5rem;
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }

    /* ── Tabla de semáforo ── */
    .status-table-wrap {
        background: var(--card-bg);
        border: 1px solid var(--card-border);
        border-radius: 14px;
        padding: 1rem;
        box-shadow: var(--card-shadow);
    }

    /* Estado rows */
    .estado-navegable     { color: #22c55e; font-weight: 600; }
    .estado-racha         { color: #f97316; font-weight: 600; }
    .estado-debil         { color: #eab308; font-weight: 600; }
    .estado-no            { color: #ef4444; font-weight: 600; }

    /* ── Divider ── */
    .divider {
        height: 1px;
        background: linear-gradient(90deg, transparent, var(--card-border), transparent);
        margin: 1.5rem 0;
    }

    /* ── Info box de error ── */
    .error-box {
        background: rgba(239,68,68,0.1);
        border: 1px solid rgba(239,68,68,0.3);
        border-radius: 10px;
        padding: 1rem 1.2rem;
        color: #fca5a5;
        font-size: 0.92rem;
    }

    /* ── Hora badge en tabla ── */
    .hora-badge {
        background: rgba(56,168,245,0.1);
        border-radius: 6px;
        padding: 2px 8px;
        font-family: 'Space Grotesk', monospace;
        font-size: 0.88rem;
        font-weight: 500;
        color: var(--sky-blue);
    }

    /* ── Botón actualizar ── */
    .stButton > button {
        background: linear-gradient(135deg, var(--wave-blue), var(--sky-blue)) !important;
        color: white !important;
        border: none !important;
        border-radius: 10px !important;
        font-family: 'Space Grotesk', sans-serif !important;
        font-weight: 600 !important;
        letter-spacing: 0.03em !important;
        padding: 0.5rem 1.2rem !important;
        transition: opacity 0.2s !important;
    }
    .stButton > button:hover { opacity: 0.88 !important; }

    /* Sliders */
    [data-testid="stSlider"] .st-emotion-cache-1p2n2i3 { color: var(--sky-blue); }

    /* Scrollbar */
    ::-webkit-scrollbar { width: 6px; height: 6px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: var(--ocean-light); border-radius: 3px; }
    </style>
    """,
    unsafe_allow_html=True,
)


# ─────────────────────────────────────────────────────────────────────────────
# Funciones auxiliares
# ─────────────────────────────────────────────────────────────────────────────

@st.cache_data(ttl=1800, show_spinner=False)
def load_data(url: str) -> dict:
    """Carga datos del scraper con caché de 30 minutos."""
    return scrape_windguru(url)


def render_metric_card(label: str, value, unit: str = "", css_class: str = "") -> str:
    return f"""
    <div class="metric-card {css_class}">
        <div class="metric-label">{label}</div>
        <div class="metric-value">{value}<span class="metric-unit">{unit}</span></div>
    </div>
    """


def color_estado(estado: str) -> str:
    """Devuelve el HTML con color según el estado."""
    mapping = {
        "✅ Navegable": "estado-navegable",
        "💨 Rachas peligrosas": "estado-racha",
        "⚠️ Viento débil": "estado-debil",
        "❌ No navegable": "estado-no",
    }
    css = mapping.get(estado, "")
    return f'<span class="{css}">{estado}</span>'


def get_kite_size(weight_kg: float, wind_knots: float) -> str:
    """
    Calcula el tamaño de cometa recomendado en m² según el peso del rider
    y la velocidad del viento. Basado en tablas estándar de la industria.

    Franjas de peso (kg): <60 | 60-70 | 70-80 | 80-90 | >90
    """
    if wind_knots < 8:
        return "—"
    if wind_knots > 50:
        return "🚫 Muy fuerte"

    # [wind_min, wind_max, [talla_<60, 60-70, 70-80, 80-90, >90]]
    table = [
        (8,  12, [17, 17, 17, 17, 17]),
        (12, 15, [14, 14, 17, 17, 17]),
        (15, 18, [12, 12, 14, 14, 17]),
        (18, 22, [10, 10, 12, 12, 14]),
        (22, 26, [9,   9, 10, 10, 12]),
        (26, 30, [7,   7,  9,  9, 10]),
        (30, 35, [6,   6,  7,  7,  9]),
        (35, 99, [5,   5,  6,  6,  7]),
    ]

    weight_thresholds = [60, 70, 80, 90]
    w_idx = 0
    for threshold in weight_thresholds:
        if weight_kg >= threshold:
            w_idx += 1

    for w_min, w_max, sizes in table:
        if w_min <= wind_knots < w_max:
            return f"{sizes[w_idx]}m²"

    return "—"


# Mapa de abreviatura de día → nombre completo (español e inglés)
_DAY_FULL = {
    "L": "Lunes",    "M": "Martes",   "X": "Miércoles", "J": "Jueves",
    "V": "Viernes",  "S": "Sábado",   "D": "Domingo",
    "Lu": "Lunes",   "Ma": "Martes",  "Mi": "Miércoles", "Ju": "Jueves",
    "Vi": "Viernes", "Sa": "Sábado",  "Do": "Domingo",
    "Mo": "Lunes",   "Tu": "Martes",  "We": "Miércoles", "Th": "Jueves",
    "Fr": "Viernes",
}


def hora_to_day_key(hora: str) -> str:
    """Extrae la clave de día de una hora como 'L17.20h' → 'L17'."""
    m = re.match(r"^([A-Za-z]+)(\d+)", hora)
    return (m.group(1) + m.group(2)) if m else hora


def hora_to_day_label(hora: str) -> str:
    """Convierte 'L17.20h' → 'Lunes 17'."""
    m = re.match(r"^([A-Za-z]+)(\d+)", hora)
    if m:
        letters, num = m.group(1), m.group(2)
        name = _DAY_FULL.get(letters, letters)
        return f"{name} {num}"
    return hora


def hora_to_week_label(hora: str) -> str:
    """
    Convierte 'L17.20h' → 'Sem. 33 (11–17 ago)' usando la semana ISO real.
    Maneja cruce de mes automáticamente.
    """
    from datetime import date, timedelta
    _MONTHS_ES = ['', 'ene', 'feb', 'mar', 'abr', 'may', 'jun',
                  'jul', 'ago', 'sep', 'oct', 'nov', 'dic']
    m = re.match(r'^[A-Za-z]+(\d+)', hora)
    if not m:
        return "—"
    day_num = int(m.group(1))
    today = date.today()
    # Intentar construir la fecha correcta
    try:
        # Si el día del mes ya pasó → es mes siguiente
        if day_num < today.day - 1:
            if today.month == 12:
                forecast_date = date(today.year + 1, 1, day_num)
            else:
                forecast_date = date(today.year, today.month + 1, day_num)
        else:
            forecast_date = today.replace(day=day_num)

        iso_week   = forecast_date.isocalendar()[1]
        week_start = forecast_date - timedelta(days=forecast_date.weekday())  # lunes
        week_end   = week_start + timedelta(days=6)                           # domingo

        if week_start.month == week_end.month:
            rng = f"{week_start.day}–{week_end.day} {_MONTHS_ES[week_start.month]}"
        else:
            rng = (f"{week_start.day} {_MONTHS_ES[week_start.month]}"
                   f"–{week_end.day} {_MONTHS_ES[week_end.month]}")

        return f"Sem. {iso_week}  ({rng})"
    except (ValueError, AttributeError):
        return f"Semana de día {day_num}"


def enrich_df_with_days(df: pd.DataFrame) -> pd.DataFrame:
    """Añade columnas _day_key, _day_label y _week_label al DataFrame."""
    df = df.copy()
    df["_day_key"]    = df["Hora"].apply(hora_to_day_key)
    df["_day_label"]  = df["Hora"].apply(hora_to_day_label)
    df["_week_label"] = df["Hora"].apply(hora_to_week_label)
    return df


# ─────────────────────────────────────────────────────────────────────────────
# Sidebar — Controles
# ─────────────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(
        """
        <div style="text-align:center; padding: 1rem 0 0.5rem;">
            <span style="font-size: 2.5rem;">🪁</span>
            <div style="font-family:'Space Grotesk',sans-serif; font-size:1.1rem;
                        font-weight:700; color:#e8f4fd; margin-top:0.3rem;">
                KiteSpot Tracker
            </div>
            <div style="font-size:0.72rem; color:#8bafc8; letter-spacing:0.08em;
                        text-transform:uppercase; margin-top:0.2rem;">
                Windguru Analyzer
            </div>
        </div>
        <div style="height:1px; background:rgba(56,168,245,0.15); margin:1rem 0;"></div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("### 📍 Mis Spots Favoritos")

    # Cargar spots del archivo JSON
    spots = load_spots()
    spot_names = list(spots.keys())

    # Selectbox principal — elegir spot por nombre
    selected_spot = st.selectbox(
        "Spot",
        options=spot_names,
        index=0,
        label_visibility="collapsed",
        help="Selecciona tu spot favorito. Puedes añadir o eliminar spots abajo.",
    )
    spot_url = spots[selected_spot]

    # Mostrar URL del spot seleccionado (solo lectura, informativo)
    st.caption(f"🔗 [{spot_url}]({spot_url})")

    # ── Panel para añadir nuevo spot ──────────────────────────────────────────
    with st.expander("➕ Añadir spot"):
        new_name = st.text_input(
            "Nombre del spot",
            placeholder="Ej: Tarifa Norte",
            key="new_spot_name",
        )
        new_url = st.text_input(
            "URL de Windguru",
            placeholder="https://www.windguru.cz/43",
            key="new_spot_url",
        )
        if st.button("💾 Guardar spot", use_container_width=True, key="btn_save_spot"):
            if new_name.strip() and new_url.strip():
                spots[new_name.strip()] = new_url.strip()
                save_spots(spots)
                st.success(f"✅ '{new_name.strip()}' guardado")
                st.rerun()
            else:
                st.warning("Rellena el nombre y la URL.")

    # ── Eliminar spot seleccionado ────────────────────────────────────────────
    with st.expander("🗑️ Eliminar spot"):
        st.caption(f"Spot actual: **{selected_spot}**")
        if st.button(
            f"🗑️ Eliminar '{selected_spot}'",
            use_container_width=True,
            key="btn_del_spot",
            type="primary",
        ):
            if len(spots) > 1:
                del spots[selected_spot]
                save_spots(spots)
                st.rerun()
            else:
                st.error("Debes tener al menos un spot guardado.")

    refresh = st.button("🔄 Actualizar datos", use_container_width=True)
    if refresh:
        st.cache_data.clear()
        st.rerun()

    st.markdown("### ⚙️ Reglas de Navegación")

    min_wind = st.slider(
        "🌬️ Viento mínimo (kt)",
        min_value=5,
        max_value=30,
        value=15,
        step=1,
        help="Viento base mínimo para considerar el spot navegable.",
    )

    max_gust = st.slider(
        "💨 Rachas máximas (kt)",
        min_value=20,
        max_value=60,
        value=30,
        step=1,
        help="Límite de seguridad en rachas. Por encima de este valor se considera peligroso.",
    )

    st.markdown(
        f"""
        <div style="background:rgba(56,168,245,0.07); border:1px solid rgba(56,168,245,0.2);
                    border-radius:10px; padding:0.8rem 1rem; margin-top:0.5rem; font-size:0.82rem;
                    color:#8bafc8; line-height:1.6;">
            <b style="color:#38a8f5;">Configuración activa</b><br>
            Viento: <b style="color:#22c55e;">{min_wind} kt</b> mínimo<br>
            Rachas: <b style="color:#f97316;">{max_gust} kt</b> máximo
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("### 🏄 Mi Perfil de Rider")

    peso_kg = st.number_input(
        "⚖️ Tu peso (kg)",
        min_value=40,
        max_value=130,
        value=75,
        step=1,
        help="Tu peso en kg para calcular el tamaño de cometa recomendado.",
    )

    st.markdown(
        f"""
        <div style="background:rgba(56,168,245,0.07); border:1px solid rgba(56,168,245,0.2);
                    border-radius:10px; padding:0.8rem 1rem; margin-top:0.5rem; font-size:0.82rem;
                    color:#8bafc8; line-height:1.6;">
            <b style="color:#38a8f5;">Configuración activa</b><br>
            Viento: <b style="color:#22c55e;">{min_wind} kt</b> mínimo<br>
            Rachas: <b style="color:#f97316;">{max_gust} kt</b> máximo<br>
            Peso: <b style="color:#a78bfa;">{peso_kg} kg</b>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div style="height:1px; background:rgba(56,168,245,0.15); margin:1.5rem 0 1rem;"></div>
        <div style="font-size:0.7rem; color:#4a6a84; text-align:center; line-height:1.6;">
            Datos: <a href="https://www.windguru.cz" target="_blank"
            style="color:#38a8f5; text-decoration:none;">Windguru</a><br>
            Caché renovada cada 30 min
        </div>
        """,
        unsafe_allow_html=True,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Cabecera principal
# ─────────────────────────────────────────────────────────────────────────────
spot_name = spot_url.rstrip("/").split("/")[-1]
st.markdown(
    f"""
    <div class="spot-badge">🌊 Windguru · Spot #{spot_name}</div>
    <div class="main-title">KiteSpot Tracker</div>
    <div class="main-subtitle">Pronóstico meteorológico analizado para kitesurfistas</div>
    """,
    unsafe_allow_html=True,
)


# ─────────────────────────────────────────────────────────────────────────────
# Cargar y procesar datos
# ─────────────────────────────────────────────────────────────────────────────
with st.spinner("⏳ Cargando pronóstico desde Windguru..."):
    raw_data = load_data(spot_url)

# Comprobar si hubo error en el scraping
if "error" in raw_data:
    st.markdown(
        f'<div class="error-box">🚨 <b>Error al cargar datos:</b><br>{raw_data["error"]}</div>',
        unsafe_allow_html=True,
    )
    st.info(
        "💡 **Consejos:** Comprueba que la URL de Windguru sea correcta y tengas conexión a internet. "
        "Windguru puede bloquear scrapers ocasionalmente — intenta actualizar en unos minutos."
    )
    st.stop()

# Procesar datos
try:
    df_raw = build_dataframe(raw_data)
    df_full = apply_kite_rules(df_raw, min_wind=min_wind, max_gust=max_gust)
    df_full = enrich_df_with_days(df_full)
except ValueError as e:
    st.markdown(
        f'<div class="error-box">⚠️ <b>Error procesando datos:</b><br>{str(e)}</div>',
        unsafe_allow_html=True,
    )
    st.stop()

# ── Filtros de semana y día en la sidebar ────────────────────────────────────
ALL_WEEKS = "🗓️ Todas las semanas"
ALL_DAYS  = "📆 Todos los días"

available_weeks = list(dict.fromkeys(df_full["_week_label"].tolist()))

with st.sidebar:
    st.markdown("### 🗓️ Filtro de semana")
    week_options = [ALL_WEEKS] + available_weeks
    selected_week = st.selectbox(
        "Semana",
        options=week_options,
        index=0,
        label_visibility="collapsed",
        help="Filtra el pronóstico por semana ISO.",
    )

# Filtrar primero por semana
if selected_week == ALL_WEEKS:
    df_week = df_full.copy()
else:
    df_week = df_full[df_full["_week_label"] == selected_week].copy()

# Los días disponibles cambian según la semana seleccionada
available_day_labels = list(dict.fromkeys(df_week["_day_label"].tolist()))

with st.sidebar:
    st.markdown("### 📅 Filtro de días")
    day_options   = [ALL_DAYS] + available_day_labels
    selected_days = st.multiselect(
        "Días",
        options=day_options,
        default=[ALL_DAYS],
        label_visibility="collapsed",
        help="Filtra por día concreto. Los días disponibles se actualizan según la semana elegida.",
    )

# Aplicar filtro de días sobre el df ya filtrado por semana
if ALL_DAYS in selected_days or not selected_days:
    df = df_week.copy()
else:
    df = df_week[df_week["_day_label"].isin(selected_days)].copy()

# Recalcular stats sobre el df filtrado
df = df.reset_index(drop=True)
stats = get_summary_stats(df)

# ── Cometa recomendada: usa RACHA MÁXIMA (no el promedio) ────────────────────
racha_max_filtrada  = stats["racha_max"]
avg_wind_filtered   = stats["viento_promedio"]
recommended_kite    = get_kite_size(peso_kg, racha_max_filtrada)

# ── Alerta de viento racheado ─────────────────────────────────────────────────
gust_warn = get_gust_warning(avg_wind_filtered, racha_max_filtrada)


# ─────────────────────────────────────────────────────────────────────────────
# Métricas resumen + Cometa recomendada
# ─────────────────────────────────────────────────────────────────────────────
col1, col2, col3, col4, col5, col6 = st.columns(6)

with col1:
    st.markdown(
        render_metric_card("Viento promedio", stats["viento_promedio"], "kt", "metric-blue"),
        unsafe_allow_html=True,
    )
with col2:
    st.markdown(
        render_metric_card("Viento máximo", stats["viento_max"], "kt", "metric-green"),
        unsafe_allow_html=True,
    )
with col3:
    st.markdown(
        render_metric_card("Racha máxima", stats["racha_max"], "kt", "metric-orange"),
        unsafe_allow_html=True,
    )
with col4:
    st.markdown(
        render_metric_card("Horas navegables", stats["horas_navegables"], f"/{stats['total_horas']}h", ""),
        unsafe_allow_html=True,
    )
with col5:
    st.markdown(
        render_metric_card("Mejor hora", stats["mejor_hora"], "", "metric-green"),
        unsafe_allow_html=True,
    )
with col6:
    # Colores según estado de peligro
    is_danger  = racha_max_filtrada > 33
    is_warning = gust_warn["alert"] and not is_danger
    if is_danger:
        kite_color_card = "rgba(239,68,68,0.15)"
        kite_border     = "rgba(239,68,68,0.5)"
        kite_text_color = "#ef4444"
    elif is_warning:
        kite_color_card = "rgba(249,115,22,0.15)"
        kite_border     = "rgba(249,115,22,0.5)"
        kite_text_color = "#f97316"
    elif recommended_kite == "— (< F4)":
        kite_color_card = "rgba(74,106,132,0.1)"
        kite_border     = "rgba(74,106,132,0.3)"
        kite_text_color = "#8bafc8"
    else:
        kite_color_card = "rgba(167,139,250,0.15)"
        kite_border     = "rgba(167,139,250,0.4)"
        kite_text_color = "#a78bfa"

    st.markdown(
        f"""
        <div class="metric-card" style="background:{kite_color_card}; border-color:{kite_border};
             text-align:center;">
            <div class="metric-label">🪁 Cometa recomendada</div>
            <div style="font-family:'Space Grotesk',sans-serif; font-size:1.5rem;
                        font-weight:800; color:{kite_text_color}; line-height:1.1; margin-top:0.3rem;">
                {recommended_kite}
            </div>
            <div style="font-size:0.65rem; color:#8bafc8; margin-top:0.25rem;">
                {peso_kg} kg · racha {racha_max_filtrada} kt
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown('<div class="divider"></div>', unsafe_allow_html=True)

# ── Banner de alerta de viento racheado ──────────────────────────────────────
if gust_warn["alert"]:
    alert_bg  = "rgba(239,68,68,0.12)"  if gust_warn["level"] == "danger" else "rgba(249,115,22,0.10)"
    alert_brd = "rgba(239,68,68,0.4)"   if gust_warn["level"] == "danger" else "rgba(249,115,22,0.35)"
    alert_col = "#fca5a5"               if gust_warn["level"] == "danger" else "#fdba74"
    st.markdown(
        f"""
        <div style="background:{alert_bg}; border:1px solid {alert_brd}; border-radius:10px;
                    padding:0.75rem 1.2rem; margin-bottom:1rem; font-size:0.9rem; color:{alert_col};
                    display:flex; align-items:center; gap:0.6rem;">
            <span style="font-size:1.3rem;">{'🚨' if gust_warn['level']=='danger' else '⚠️'}</span>
            <span><b>{gust_warn['message']}</b>
            &nbsp;&nbsp;<span style="opacity:0.7; font-size:0.8rem;">
            (promedio {avg_wind_filtered} kt · racha {racha_max_filtrada} kt ·
            diferencia {gust_warn['spread']:.0f} kt)</span></span>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Gráfico de líneas — Altair
# ─────────────────────────────────────────────────────────────────────────────
st.markdown('<div class="section-header">📈 Evolución del viento</div>', unsafe_allow_html=True)

# Preparar datos en formato long para Altair
df_chart = df[["Hora", "Viento_Nudos", "Rachas_Nudos"]].copy()
df_long = df_chart.melt(
    id_vars="Hora",
    value_vars=["Viento_Nudos", "Rachas_Nudos"],
    var_name="Tipo",
    value_name="Nudos",
)

# Mapeo de nombres legibles
df_long["Tipo"] = df_long["Tipo"].map(
    {"Viento_Nudos": "Viento (kt)", "Rachas_Nudos": "Rachas (kt)"}
)

# Paleta de colores
color_scale = alt.Scale(
    domain=["Viento (kt)", "Rachas (kt)"],
    range=["#38a8f5", "#f97316"],
)

# Línea de viento mínimo
rule_min = (
    alt.Chart(pd.DataFrame({"y": [min_wind], "label": [f"Mín. {min_wind} kt"]}))
    .mark_rule(strokeDash=[6, 4], color="#22c55e", strokeWidth=1.5)
    .encode(
        y="y:Q",
        tooltip=alt.Tooltip("label:N"),
    )
)

# Línea de rachas máximas
rule_max = (
    alt.Chart(pd.DataFrame({"y": [max_gust], "label": [f"Máx. {max_gust} kt"]}))
    .mark_rule(strokeDash=[6, 4], color="#ef4444", strokeWidth=1.5)
    .encode(
        y="y:Q",
        tooltip=alt.Tooltip("label:N"),
    )
)


# Área sombreada bajo la curva de viento
area = (
    alt.Chart(df_chart)
    .mark_area(
        color=alt.Gradient(
            gradient="linear",
            stops=[
                alt.GradientStop(color="rgba(56,168,245,0.25)", offset=0),
                alt.GradientStop(color="rgba(56,168,245,0.0)", offset=1),
            ],
            x1=1, x2=1, y1=1, y2=0,
        ),
        line=False,
    )
    .encode(
        x=alt.X("Hora:N", sort=None, axis=alt.Axis(labelColor="#8bafc8", tickColor="#1a3a5c", domainColor="#1a3a5c")),
        y=alt.Y("Viento_Nudos:Q", scale=alt.Scale(zero=False)),
    )
)

# Líneas principales
lines = (
    alt.Chart(df_long)
    .mark_line(point=alt.OverlayMarkDef(filled=True, size=50), strokeWidth=2.5)
    .encode(
        x=alt.X(
            "Hora:N",
            sort=None,
            axis=alt.Axis(
                title="Hora del día",
                labelColor="#8bafc8",
                titleColor="#8bafc8",
                tickColor="#1a3a5c",
                domainColor="#1a3a5c",
                labelFontSize=11,
            ),
        ),
        y=alt.Y(
            "Nudos:Q",
            axis=alt.Axis(
                title="Velocidad (nudos)",
                labelColor="#8bafc8",
                titleColor="#8bafc8",
                gridColor="rgba(56,168,245,0.08)",
                domainColor="#1a3a5c",
            ),
        ),
        color=alt.Color("Tipo:N", scale=color_scale, legend=alt.Legend(
            orient="top-right",
            labelColor="#8bafc8",
            titleColor="#8bafc8",
            labelFontSize=12,
        )),
        tooltip=[
            alt.Tooltip("Hora:N", title="Hora"),
            alt.Tooltip("Tipo:N", title="Medida"),
            alt.Tooltip("Nudos:Q", title="Velocidad (kt)", format=".1f"),
        ],
    )
)

chart = (
    (area + lines + rule_min + rule_max)
    .configure_view(strokeWidth=0, fill="rgba(10,22,40,0.4)")
    .configure(background="transparent")
    .properties(height=320)
    .interactive()
)

st.altair_chart(chart, use_container_width=True)

st.markdown('<div class="divider"></div>', unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# Tabla semáforo
# ─────────────────────────────────────────────────────────────────────────────
st.markdown('<div class="section-header">🚦 Semáforo de navegabilidad</div>', unsafe_allow_html=True)

# Leyenda compacta
leg_col1, leg_col2, leg_col3, leg_col4 = st.columns(4)
leg_col1.markdown('<span class="estado-navegable">✅ Navegable</span> — Condiciones ideales', unsafe_allow_html=True)
leg_col2.markdown('<span class="estado-debil">⚠️ Viento débil</span> — Insuficiente para kite', unsafe_allow_html=True)
leg_col3.markdown('<span class="estado-racha">💨 Rachas peligrosas</span> — Por encima del límite', unsafe_allow_html=True)
leg_col4.markdown('<span class="estado-no">❌ No navegable</span> — Sin condiciones', unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# Construir tabla HTML personalizada
table_rows = ""
for _, row in df.iterrows():
    estado_html = color_estado(row["Estado"])
    racha_val = f"{row['Rachas_Nudos']:.1f}" if pd.notna(row["Rachas_Nudos"]) else "—"
    kite_size = get_kite_size(peso_kg, row["Rachas_Nudos"])   # usa racha, no promedio
    # Color de la celda de cometa
    kite_color = "#a78bfa"
    if kite_size in ("—", "🚫 Muy fuerte"):
        kite_color = "#4a6a84"
    table_rows += f"""
    <tr>
        <td><span class="hora-badge">{row['Hora']}</span></td>
        <td style="text-align:center; font-weight:600; color:#38a8f5;">{row['Viento_Nudos']:.1f} kt</td>
        <td style="text-align:center; font-weight:600; color:#f97316;">{racha_val} kt</td>
        <td style="text-align:center; color:#8bafc8;">{row['Direccion']}</td>
        <td style="text-align:center; font-weight:700; color:{kite_color};">{kite_size}</td>
        <td style="text-align:center;">{estado_html}</td>
    </tr>
    """

table_html = f"""
<div class="status-table-wrap">
    <table style="width:100%; border-collapse:collapse; font-size:0.9rem;">
        <thead>
            <tr style="border-bottom:1px solid rgba(56,168,245,0.2);">
                <th style="text-align:left; padding:0.6rem 0.8rem; color:#8bafc8;
                           font-size:0.72rem; text-transform:uppercase; letter-spacing:0.1em;
                           font-weight:600;">Hora</th>
                <th style="text-align:center; padding:0.6rem 0.8rem; color:#8bafc8;
                           font-size:0.72rem; text-transform:uppercase; letter-spacing:0.1em;
                           font-weight:600;">Viento</th>
                <th style="text-align:center; padding:0.6rem 0.8rem; color:#8bafc8;
                           font-size:0.72rem; text-transform:uppercase; letter-spacing:0.1em;
                           font-weight:600;">Rachas</th>
                <th style="text-align:center; padding:0.6rem 0.8rem; color:#8bafc8;
                           font-size:0.72rem; text-transform:uppercase; letter-spacing:0.1em;
                           font-weight:600;">Dirección</th>
                <th style="text-align:center; padding:0.6rem 0.8rem; color:#a78bfa;
                           font-size:0.72rem; text-transform:uppercase; letter-spacing:0.1em;
                           font-weight:600;">🪁 Cometa</th>
                <th style="text-align:center; padding:0.6rem 0.8rem; color:#8bafc8;
                           font-size:0.72rem; text-transform:uppercase; letter-spacing:0.1em;
                           font-weight:600;">Estado</th>
            </tr>
        </thead>
        <tbody>
            {table_rows}
        </tbody>
    </table>
</div>
"""

st.html(table_html)

# ─────────────────────────────────────────────────────────────────────────────
# Panel de calculadora de cometa — Matriz Beaufort estricta
# ─────────────────────────────────────────────────────────────────────────────
st.markdown('<div class="divider"></div>', unsafe_allow_html=True)
st.markdown('<div class="section-header">🪁 Tabla Beaufort — Tamaños de cometa</div>', unsafe_allow_html=True)

kite_col1, kite_col2 = st.columns([1, 2])

with kite_col1:
    # Determinar color de la tarjeta según el nivel de alerta
    card_border = kite_border  # reutilizamos el color ya calculado
    peso_franja = (
        '≤40 kg'  if peso_kg <= 40 else
        '≤50 kg'  if peso_kg <= 50 else
        '≤60 kg'  if peso_kg <= 60 else
        '≤70 kg'  if peso_kg <= 70 else
        '≤80 kg'  if peso_kg <= 80 else
        '≤90 kg'  if peso_kg <= 90 else
        '≤100 kg' if peso_kg <= 100 else
        '≤110 kg' if peso_kg <= 110 else
        '≤120 kg'
    )
    st.html(f"""
        <div class="metric-card" style="border-color:{card_border}; text-align:center; padding:1.5rem;">
            <div class="metric-label">Basado en racha máxima</div>
            <div style="font-family:'Space Grotesk',sans-serif; font-size:2.8rem;
                        font-weight:800; color:{kite_text_color}; line-height:1; margin:0.4rem 0;">
                {recommended_kite}
            </div>
            <div style="font-size:0.78rem; color:#8bafc8; margin-top:0.4rem;">
                {peso_kg} kg &nbsp;·&nbsp; racha {racha_max_filtrada} kt
            </div>
        </div>
        <br>
        <div style="background:rgba(167,139,250,0.06); border:1px solid rgba(167,139,250,0.2);
                    border-radius:10px; padding:0.9rem 1rem; font-size:0.8rem; color:#8bafc8;
                    line-height:1.8;">
            <b style="color:#a78bfa;">&#9889; Lógica de seguridad</b><br>
            &bull; Basada en <b>racha máxima</b>, no en promedio<br>
            &bull; &gt; 33 kt &rarr; &#9888;&#65039; PELIGRO (No navegar)<br>
            &bull; Diferencia racha-promedio &ge; 8 kt &rarr; alerta racheada<br><br>
            <b style="color:#a78bfa;">Tu franja de peso:</b><br>
            <b style="color:#a78bfa; font-size:0.9rem;">{peso_franja}</b>
        </div>
    """)

with kite_col2:
    # Construir la tabla Beaufort con la columna del usuario resaltada
    # Columnas: Fuerza | Rango kt | 40kg | 50kg | 60kg | 70kg | 80kg | 90kg | 100kg | 110kg | 120kg
    weights = [40, 50, 60, 70, 80, 90, 100, 110, 120]

    # Determinar el bracket del usuario
    user_bracket = None
    for w in weights:
        if peso_kg <= w:
            user_bracket = w
            break
    if user_bracket is None:
        user_bracket = 120

    # Cabecera
    th_base = "text-align:center; padding:0.45rem 0.5rem; font-size:0.68rem; text-transform:uppercase; letter-spacing:0.07em; font-weight:700;"
    ref_header = f'<th style="{th_base} color:#8bafc8;">Fuerza</th>'
    ref_header += f'<th style="{th_base} color:#8bafc8;">Racha (kt)</th>'
    for w in weights:
        hl = "color:#a78bfa; border-bottom:2px solid #a78bfa;" if w == user_bracket else "color:#4a6a84;"
        ref_header += f'<th style="{th_base} {hl}">{w} kg</th>'

    # Filas
    beaufort_info = [
        ("F4", "11–16"),
        ("F5", "17–21"),
        ("F6", "22–27"),
        ("F7", "28–33"),
    ]
    from processor import _KITE_MATRIX
    force_colors = {"F4": "#38a8f5", "F5": "#22c55e", "F6": "#eab308", "F7": "#ef4444"}

    ref_rows = ""
    for i, (force_label, range_kt) in enumerate(beaufort_info):
        force_num = int(force_label[1])
        row_bg = "background:rgba(255,255,255,0.02);" if i % 2 == 0 else ""
        fc = force_colors[force_label]
        ref_rows += f'<tr style="{row_bg}">'
        ref_rows += f'<td style="text-align:center; padding:0.5rem 0.5rem; color:{fc}; font-weight:700; font-size:0.85rem;">{force_label}</td>'
        ref_rows += f'<td style="text-align:center; padding:0.5rem 0.5rem; color:#8bafc8; font-size:0.8rem;">{range_kt}</td>'
        for w in weights:
            size = _KITE_MATRIX[force_num][w]
            if w == user_bracket:
                ref_rows += f'<td style="text-align:center; padding:0.5rem 0.5rem; color:#a78bfa; font-weight:700; font-size:0.88rem; background:rgba(167,139,250,0.1);">{size}</td>'
            else:
                ref_rows += f'<td style="text-align:center; padding:0.5rem 0.5rem; color:#4a6a84; font-size:0.8rem;">{size}</td>'
        ref_rows += "</tr>"

    beaufort_html = f"""
        <div class="status-table-wrap">
            <div style="font-size:0.72rem; color:#a78bfa; font-weight:600; letter-spacing:0.07em;
                        text-transform:uppercase; margin-bottom:0.6rem;">
                Tu columna resaltada en morado &middot; basado en RACHA M&Aacute;XIMA
            </div>
            <div style="overflow-x:auto;">
            <table style="width:100%; border-collapse:collapse; font-size:0.85rem; min-width:600px;">
                <thead>
                    <tr style="border-bottom:1px solid rgba(56,168,245,0.2);">
                        {ref_header}
                    </tr>
                </thead>
                <tbody>{ref_rows}</tbody>
            </table>
            </div>
            <div style="margin-top:0.6rem; font-size:0.72rem; color:#4a6a84;">
                &gt;33 kt: No navegar &nbsp;|&nbsp;
                F4=Fuerza 4 Beaufort (viento moderado) &nbsp;|&nbsp;
                F7=Fuerza 7 (viento fuerte)
            </div>
        </div>
    """
    st.html(beaufort_html)



# ─────────────────────────────────────────────────────────────────────────────
# Gráfico de barras — distribución de estados
# ─────────────────────────────────────────────────────────────────────────────
st.markdown('<div class="divider"></div>', unsafe_allow_html=True)
st.markdown('<div class="section-header">📊 Distribución de condiciones</div>', unsafe_allow_html=True)

estado_counts = df["Estado"].value_counts().reset_index()
estado_counts.columns = ["Estado", "Horas"]

estado_colors = {
    "✅ Navegable": "#22c55e",
    "⚠️ Viento débil": "#eab308",
    "💨 Rachas peligrosas": "#f97316",
    "❌ No navegable": "#ef4444",
}

bar_chart = (
    alt.Chart(estado_counts)
    .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6)
    .encode(
        x=alt.X("Estado:N", axis=alt.Axis(labelColor="#8bafc8", domainColor="#1a3a5c",
                                           tickColor="#1a3a5c", title=None)),
        y=alt.Y("Horas:Q", axis=alt.Axis(labelColor="#8bafc8", titleColor="#8bafc8",
                                          gridColor="rgba(56,168,245,0.08)", domainColor="#1a3a5c",
                                          title="Horas")),
        color=alt.Color(
            "Estado:N",
            scale=alt.Scale(
                domain=list(estado_colors.keys()),
                range=list(estado_colors.values()),
            ),
            legend=None,
        ),
        tooltip=["Estado:N", "Horas:Q"],
    )
    .configure_view(strokeWidth=0, fill="rgba(10,22,40,0.4)")
    .configure(background="transparent")
    .properties(height=200)
)

st.altair_chart(bar_chart, use_container_width=True)

# ─────────────────────────────────────────────────────────────────────────────
# Footer
# ─────────────────────────────────────────────────────────────────────────────
st.markdown(
    f"""
    <div style="text-align:center; color:#4a6a84; font-size:0.72rem; margin-top:2rem;
                padding-top:1rem; border-top:1px solid rgba(56,168,245,0.1);">
        🪁 KiteSpot Tracker · Datos de <a href="{spot_url}" target="_blank"
        style="color:#38a8f5; text-decoration:none;">Windguru</a> ·
        Umbral: {min_wind} kt mínimo / {max_gust} kt máximo en rachas
    </div>
    """,
    unsafe_allow_html=True,
)
