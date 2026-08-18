"""
scraper.py â€” KiteSpot Tracker
Extrae datos meteorolÃ³gicos de Windguru usando Playwright (modo headless).

ESTRUCTURA REAL DE WINDGURU (confirmada por debug):
  - Los datos estÃ¡n en filas <tr> con IDs exactos:
      tr#tabid_0_0_WINDSPD  â†’ velocidad del viento (116 celdas)
      tr#tabid_0_0_GUST     â†’ rachas
      tr#tabid_0_0_SMER     â†’ direcciÃ³n (imÃ¡genes con rotaciÃ³n CSS, no texto)
      tr#tabid_0_0_HOUR     â†’ horas
      tr#tabid_0_0_FDATETIME â†’ fechas
  - NO hay variables JS globales 'wg_*' con los datos en bruto.
  - El formato del ID es tabid_{modelo}_{submodelo}_{TIPO}
    Modelo 0 = WG (primer modelo mostrado, por defecto)
"""

import re
import json
import time
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeoutError

# URL por defecto: Windguru spot Tarifa (spot #48)
DEFAULT_WINDGURU_URL = "https://www.windguru.cz/43"

PAGE_TIMEOUT = 60_000
TABLE_TIMEOUT = 30_000

# Prefijo del modelo principal a usar (WG = modelo 0)
MODEL_PREFIX = "tabid_0_0"


def _log(msg: str) -> None:
    """Print seguro para Windows: elimina caracteres no-ASCII problemÃ¡ticos."""
    try:
        print(msg)
    except UnicodeEncodeError:
        safe = msg.encode("ascii", errors="replace").decode("ascii")
        print(safe)


def _get_row_values(page, row_id: str) -> list:
    """Extrae los valores de texto de todas las celdas <td> de una fila por ID."""
    try:
        values = page.evaluate(f"""
            () => {{
                const row = document.querySelector('tr#{row_id}');
                if (!row) return [];
                const cells = Array.from(row.querySelectorAll('td'));
                return cells.map(c => c.textContent.trim());
            }}
        """)
        return [v for v in (values or []) if v != ""]
    except Exception as e:
        _log(f"[scraper] Error leyendo fila #{row_id}: {e}")
        return []


def _get_direction_degrees(page, row_id: str) -> list:
    """
    Extrae la direcciÃ³n del viento desde la fila SMER.
    Windguru usa <span title="WNW (301Â°)"><svg ...></svg></span>
    Leemos el atributo 'title' del span y extraemos los grados del parÃ©ntesis.
    """
    try:
        directions = page.evaluate(f"""
            () => {{
                const row = document.querySelector('tr#{row_id}');
                if (!row) return [];
                const cells = Array.from(row.querySelectorAll('td'));
                return cells.map(cell => {{
                    // El span con title contiene la direcciÃ³n textual y los grados
                    const span = cell.querySelector('span[title]');
                    if (span) {{
                        const title = span.getAttribute('title');
                        // Formato: "WNW (301Â°)" â†’ extraer 301
                        const match = title.match(/\\((\\d+)Â°\\)/);
                        if (match) return match[1];
                        return title;
                    }}
                    return 'â€”';
                }});
            }}
        """)
        return [str(d) for d in (directions or [])]
    except Exception as e:
        _log(f"[scraper] Error leyendo direcciÃ³n #{row_id}: {e}")
        return []


def _get_hours(page, model_prefix: str) -> list:
    """
    Obtiene las etiquetas de hora/fecha.
    Windguru usa la fila 'tabid_0_0_dates' con valores como 'Mo17.20h', 'Tu18.03h'.
    Parseamos esos strings a un formato legible 'Lun 17:20', 'Mar 18:03'.
    """
    DAY_MAP = {
        "Mo": "Lu", "Tu": "Ma", "We": "Mi",
        "Th": "Ju", "Fr": "Vi", "Sa": "Sa", "Su": "Do",
    }

    raw = _get_row_values(page, f"{model_prefix}_dates")
    if not raw:
        return []

    result = []
    for val in raw:
        # Formato esperado: "Mo17.20h" â†’ dÃ­a=Mo, fecha_num=17, hora=20h
        match = re.match(r"([A-Za-z]{2})(\d+)\.(\d+)h?", val)
        if match:
            day_en, day_num, hour = match.groups()
            day_es = DAY_MAP.get(day_en[:2], day_en[:2])
            result.append(f"{day_es} {day_num} {hour}h")
        else:
            result.append(val)

    return result



def scrape_windguru(url: str = DEFAULT_WINDGURU_URL) -> dict:
    """
    FunciÃ³n principal de scraping.
    Navega a Windguru con Playwright y extrae la tabla del modelo WG (tabid_0_0).

    Returns:
        dict con claves: hours, wind_knots, gust_knots, direction
        o dict con 'error' si algo falla.
    """
    _log(f"[scraper] Iniciando scraping de: {url}")

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-dev-shm-usage",
                "--disable-blink-features=AutomationControlled",
            ],
        )

        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
            locale="es-ES",
        )

        page = context.new_page()
        page.set_default_timeout(PAGE_TIMEOUT)

        try:
            print("[scraper] Navegando a la pÃ¡gina...")
            page.goto(url, wait_until="domcontentloaded", timeout=PAGE_TIMEOUT)

            # Intentar cerrar el banner de cookies si aparece
            try:
                cookie_btn = page.wait_for_selector(
                    "button:has-text('Accept'), button:has-text('Aceptar'), "
                    "[id*='cookie'] button, [class*='cookie'] button",
                    timeout=5000,
                )
                if cookie_btn:
                    cookie_btn.click()
                    print("[scraper] Banner de cookies cerrado.")
                    time.sleep(1)
            except Exception:
                pass

            # Esperar a que aparezca la tabla principal del modelo WG
            print("[scraper] Esperando tabla de pronÃ³stico (tabid_0_0_WINDSPD)...")
            try:
                page.wait_for_selector(
                    f"tr#{MODEL_PREFIX}_WINDSPD",
                    timeout=TABLE_TIMEOUT,
                )
                print("[scraper] Tabla detectada correctamente.")
            except PWTimeoutError:
                print("[scraper] Timeout en selector principal, intentando alternativas...")
                try:
                    page.wait_for_selector("tr[id*='WINDSPD']", timeout=10_000)
                except PWTimeoutError:
                    print("[scraper] No se encontrÃ³ ninguna tabla. La pÃ¡gina puede no haber cargado.")

            # Dar tiempo extra al JS para renderizar completamente
            time.sleep(3)

            # â”€â”€ Detectar quÃ© modelo estÃ¡ disponible â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
            available_model = page.evaluate("""
                () => {
                    const row = document.querySelector('tr[id*="_WINDSPD"]');
                    if (!row) return null;
                    // Extraer el prefijo del ID (e.g. "tabid_0_0" de "tabid_0_0_WINDSPD")
                    const match = row.id.match(/^(tabid_\\d+_\\d+)_WINDSPD$/);
                    return match ? match[1] : null;
                }
            """)

            model = available_model or MODEL_PREFIX
            _log(f"[scraper] Usando modelo: {model}")

            # â”€â”€ Extraer datos por fila â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
            _log(f"[scraper] Extrayendo WINDSPD...")
            wind_knots = _get_row_values(page, f"{model}_WINDSPD")

            _log(f"[scraper] Extrayendo GUST...")
            gust_knots = _get_row_values(page, f"{model}_GUST")

            _log(f"[scraper] Extrayendo SMER (direcciÃ³n)...")
            direction = _get_direction_degrees(page, f"{model}_SMER")

            _log(f"[scraper] Extrayendo horas...")
            hours = _get_hours(page, model)

            # Log de resultados
            _log(f"[scraper] Viento: {len(wind_knots)} valores â†’ muestra: {wind_knots[:6]}")
            _log(f"[scraper] Rachas: {len(gust_knots)} valores â†’ muestra: {gust_knots[:6]}")
            _log(f"[scraper] DirecciÃ³n: {len(direction)} valores â†’ muestra: {direction[:6]}")
            _log(f"[scraper] Horas: {len(hours)} valores â†’ muestra: {hours[:6]}")

            if not wind_knots:
                return {
                    "error": (
                        "No se pudieron extraer datos de viento de Windguru. "
                        "La estructura de la web puede haber cambiado. "
                        f"Modelo buscado: {model}_WINDSPD"
                    )
                }

            return {
                "wind_knots": wind_knots,
                "gust_knots": gust_knots,
                "direction": direction,
                "hours": hours,
                "dates": [],
                "model": model,
            }

        except PWTimeoutError:
            return {
                "error": (
                    f"Timeout: La pÃ¡gina tardÃ³ demasiado en cargar ({PAGE_TIMEOUT / 1000}s). "
                    "Comprueba la URL y tu conexiÃ³n a internet."
                )
            }
        except Exception as e:
            return {"error": f"Error inesperado durante el scraping: {str(e)}"}
        finally:
            context.close()
            browser.close()
            print("[scraper] Navegador cerrado.")

