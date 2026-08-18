"""
debug_scraper.py — Diagnóstico del scraper de Windguru
Ejecuta: python debug_scraper.py
"""

import json
import sys
import io

# Forzar UTF-8 en stdout para Windows (evita UnicodeEncodeError con emojis)
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from playwright.sync_api import sync_playwright

URL = "https://www.windguru.cz/48"
TIMEOUT = 60_000

def debug_windguru(url: str):
    print(f"\n{'='*60}")
    print(f"  DIAGNÓSTICO WINDGURU SCRAPER")
    print(f"  URL: {url}")
    print(f"{'='*60}\n")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
        )
        page = context.new_page()
        page.set_default_timeout(TIMEOUT)

        print("[1] Navegando a la página...")
        page.goto(url, wait_until="domcontentloaded", timeout=TIMEOUT)

        # Esperar a que cargue JS
        print("[2] Esperando 8 segundos para que cargue el JS...")
        page.wait_for_timeout(8000)

        # ── Inspeccionar variables globales de window ──────────────────────────
        print("\n[3] Variables 'wg_' encontradas en window:")
        wg_vars = page.evaluate("""
            () => {
                const found = [];
                for (const key of Object.keys(window)) {
                    if (key.startsWith('wg_') || key.includes('fcst') || key.includes('forecast')) {
                        const val = window[key];
                        const type = typeof val;
                        const isArr = Array.isArray(val);
                        const preview = isArr
                            ? `Array[${val.length}]`
                            : (type === 'object' && val !== null)
                                ? `Object{${Object.keys(val).slice(0,5).join(',')}}`
                                : String(val).substring(0, 80);
                        found.push({ key, type, preview });
                    }
                }
                return found;
            }
        """)
        if wg_vars:
            for v in wg_vars:
                print(f"   window.{v['key']} ({v['type']}) → {v['preview']}")
        else:
            print("   ⚠️  Ninguna variable wg_ encontrada.")

        # ── Buscar el objeto de datos del forecast ─────────────────────────────
        print("\n[4] Buscando datos de pronóstico en window...")
        forecast_data = page.evaluate("""
            () => {
                // Buscar en todos los objetos del window que tengan WINDSPD o wind
                for (const key of Object.keys(window)) {
                    const val = window[key];
                    if (val && typeof val === 'object' && !Array.isArray(val)) {
                        if (val.WINDSPD || val.wind || val.fcst) {
                            const data = val.fcst || val;
                            return {
                                source: key,
                                keys: Object.keys(data).slice(0, 20),
                                WINDSPD_sample: (data.WINDSPD || data.wind || []).slice(0, 5),
                                GUST_sample: (data.GUST || data.gust || []).slice(0, 5),
                                SMER_sample: (data.SMER || data.smer || data.dir || []).slice(0, 5),
                                HOURS_sample: (data.hours || data.hour || data.HOUR || []).slice(0, 5),
                            };
                        }
                    }
                }
                return null;
            }
        """)

        if forecast_data:
            print(f"   ✅ Datos encontrados en: window.{forecast_data['source']}")
            print(f"   Claves disponibles: {forecast_data['keys']}")
            print(f"   WINDSPD (primeros 5): {forecast_data['WINDSPD_sample']}")
            print(f"   GUST    (primeros 5): {forecast_data['GUST_sample']}")
            print(f"   SMER    (primeros 5): {forecast_data['SMER_sample']}")
            print(f"   HOURS   (primeros 5): {forecast_data['HOURS_sample']}")
        else:
            print("   ❌ No se encontró el objeto de pronóstico estándar.")

        # ── Buscar en el DOM las filas de la tabla ─────────────────────────────
        print("\n[5] Buscando filas <tr id='...'> con datos de viento...")
        dom_rows = page.evaluate("""
            () => {
                const rows = Array.from(document.querySelectorAll('tr[id]'));
                const found = [];
                for (const row of rows) {
                    const id = row.id;
                    if (id.includes('WIND') || id.includes('GUST') || id.includes('HOUR') || id.includes('SMER')) {
                        const cells = Array.from(row.querySelectorAll('td'));
                        const values = cells.map(c => c.textContent.trim()).filter(t => t).slice(0, 6);
                        found.push({ id, count: cells.length, sample: values });
                    }
                }
                return found.slice(0, 15);
            }
        """)
        if dom_rows:
            for r in dom_rows:
                print(f"   tr#{r['id']} ({r['count']} celdas) → {r['sample']}")
        else:
            print("   ❌ No se encontraron filas con IDs de viento en el DOM.")

        # ── Captura de pantalla para ver qué cargó ─────────────────────────────
        screenshot_path = "debug_screenshot.png"
        page.screenshot(path=screenshot_path, full_page=False)
        print(f"\n[6] Screenshot guardado en: {screenshot_path}")

        # ── Buscar en el HTML el script con los datos ──────────────────────────
        print("\n[7] Buscando 'WINDSPD' en el source de la página...")
        content = page.content()
        idx = content.find("WINDSPD")
        if idx >= 0:
            snippet = content[max(0, idx-100):idx+200]
            print(f"   Encontrado en posición {idx}:")
            print(f"   ...{snippet[:300]}...")
        else:
            print("   ❌ 'WINDSPD' no aparece en el HTML fuente.")

        # ── Revisar si hay iframes ─────────────────────────────────────────────
        print("\n[8] Iframes en la página:")
        frames = page.frames
        for f in frames:
            print(f"   Frame: {f.url[:80]}")

        context.close()
        browser.close()

    print(f"\n{'='*60}")
    print("  DIAGNÓSTICO COMPLETADO")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else URL
    debug_windguru(url)
