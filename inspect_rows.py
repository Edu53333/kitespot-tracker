"""Script rápido para ver todos los IDs de fila del modelo tabid_0_0"""
import time
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    br = p.chromium.launch(headless=True)
    ctx = br.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64)")
    pg = ctx.new_page()
    pg.goto("https://www.windguru.cz/48", wait_until="domcontentloaded", timeout=60000)
    pg.wait_for_selector("tr#tabid_0_0_WINDSPD", timeout=30000)
    time.sleep(2)

    rows = pg.evaluate("""() => {
        const rows = Array.from(document.querySelectorAll("tr[id^='tabid_0_0']"));
        return rows.map(r => ({
            id: r.id,
            cells: r.querySelectorAll("td").length,
            sample: Array.from(r.querySelectorAll("td")).slice(0,4).map(c => c.textContent.trim())
        }));
    }""")

    print(f"Total filas tabid_0_0: {len(rows)}\n")
    for r in rows:
        print(f"  {r['id']}  | {r['cells']} celdas | {r['sample']}")

    # También inspeccionar la dirección de viento más a fondo
    print("\n--- Celdas SMER (primeras 3) ---")
    smer_data = pg.evaluate("""() => {
        const row = document.querySelector("tr#tabid_0_0_SMER");
        if (!row) return "NO ENCONTRADA";
        const cells = Array.from(row.querySelectorAll("td")).slice(0, 5);
        return cells.map(c => ({
            text: c.textContent.trim(),
            innerHTML: c.innerHTML.substring(0, 200)
        }));
    }""")
    for cell in (smer_data if isinstance(smer_data, list) else []):
        print(f"  text: '{cell['text']}' | HTML: {cell['innerHTML'][:150]}")

    br.close()
