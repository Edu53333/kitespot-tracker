# 🪁 KiteSpot Tracker

![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.35+-FF4B4B?logo=streamlit&logoColor=white)
![Playwright](https://img.shields.io/badge/Playwright-Scraping-2EAD33?logo=playwright&logoColor=white)

**KiteSpot Tracker** es un dashboard web interactivo diseñado específicamente para kitesurfistas. Extrae en tiempo real los pronósticos meteorológicos de Windguru y los procesa a través de un motor de reglas personalizadas para decirte exactamente **qué tamaño de cometa montar** y **si es seguro navegar**.

---

## 🎯 ¿Por qué existe este proyecto?

Mirar la tabla bruta de Windguru requiere interpretar mentalmente los datos cruzándolos con tu peso y nivel. Este proyecto automatiza esa decisión con un enfoque estricto en la **seguridad**:
1. Extrae los datos (viento, rachas, dirección) directamente del DOM de Windguru usando un navegador *headless*.
2. Calcula el tamaño ideal de la cometa basándose **siempre en la racha máxima** (no en el viento promedio) cruzado con el **peso del rider**.
3. Aplica advertencias visuales si el viento está demasiado racheado o entra en un rango de peligro extremo (> 33 nudos).

## ✨ Características Principales

*   **🚦 Semáforo de Navegabilidad:** Evalúa cada franja horaria y la clasifica visualmente (✅ Navegable, ⚠️ Viento débil, 💨 Rachas peligrosas, ❌ No navegable).
*   **📐 Calculadora de Cometa Beaufort:** Utiliza una matriz de datos estricta (Fuerzas 4 a 7 de Beaufort vs. pesos de 40kg a 120kg) para recomendar el tamaño exacto de la cometa en metros cuadrados.
*   **🚨 Alertas de Seguridad Inteligentes:** Avisos automáticos si la diferencia entre la racha y el viento base es ≥ 8 nudos, o alertas rojas de "PELIGRO" si las rachas superan los 33 nudos.
*   **📅 Filtros Temporales Encadenados:** Filtra los pronósticos fácilmente por Semana ISO y Día exacto.
*   **📍 Gestor de Spots Favoritos:** Guarda tus localizaciones preferidas (ej: Tarifa, El Médano) y cambia entre ellas con un clic.
*   **📊 Visualización de Datos:** Gráficos interactivos de la evolución del viento a lo largo del tiempo.

## 🛠️ Stack Tecnológico

*   **Frontend & UI:** [Streamlit](https://streamlit.io/) (para crear la interfaz web de forma ágil y 100% en Python).
*   **Scraping:** [Playwright](https://playwright.dev/python/) (para renderizar JavaScript y extraer el DOM oculto de Windguru).
*   **Procesamiento de Datos:** [Pandas](https://pandas.pydata.org/) (limpieza, estructuración y cruce de variables meteorológicas).
*   **Gráficos:** [Altair](https://altair-viz.github.io/).

---

## 🚀 Instalación y Ejecución Local

### Prerrequisitos
*   Python 3.10 o superior instalado.
*   Git instalado.

### Pasos

1. **Clonar el repositorio:**
   `ash
   git clone https://github.com/Edu53333/kitespot-tracker.git
   cd kitespot-tracker
   `

2. **Instalar dependencias:**
   `ash
   pip install -r requirements.txt
   `

3. **Instalar navegadores de Playwright:**
   *Playwright necesita descargar los binarios de Chromium para el scraping.*
   `ash
   python -m playwright install chromium
   `

4. **Arrancar la aplicación:**
   *(En Windows, es importante usar PYTHONUTF8=1 para evitar errores de codificación con los emojis).*
   `powershell
   $env:PYTHONUTF8="1"; python -m streamlit run app.py
   `

La app se abrirá automáticamente en http://localhost:8501.

---

## 🌍 Despliegue en Render.com

Este proyecto está preparado para ser desplegado de forma gratuita en [Render.com](https://render.com) utilizando Docker.

1. Ve a Render.com y crea un nuevo **Web Service**.
2. Conecta el repositorio de GitHub kitespot-tracker.
3. Render detectará automáticamente el archivo Dockerfile.
4. Selecciona el plan *Free* y añade la variable de entorno: PYTHONUTF8 = 1.
5. ¡Despliega!

> **Nota:** El primer despliegue puede tardar varios minutos mientras descarga las librerías de Chromium para el entorno de producción.
