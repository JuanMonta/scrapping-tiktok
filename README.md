# 🧠 TikTok Analytics BI & Generative AI Engine 📊

Un ecosistema integral de Inteligencia de Negocios (BI), Extracción de Datos Evasiva (*Scraping Anti-Bot*) y Procesamiento con Inteligencia Artificial Generativa Local para TikTok.

Este sistema intercepta tráfico de red en tiempo real, almacena y normaliza métricas en una base de datos relacional MariaDB, transcribe audios localmente con **OpenAI Whisper**, genera vectores semánticos con **Sentence Transformers** y ofrece dos interfaces web en **Streamlit**: un Dashboard Analítico Ultra Rápido y un Asistente BI Conversacional impulsado por **Qwen 2.5 Coder** (100% local con Ollama) capaz de redactar SQL en tiempo real y renderizar gráficos interactivos con **Plotly**.

---

## 🌟 Características Principales

*   🥷 **Radar de Red Evasivo (Scraping Anti-Bot):** Utiliza *Playwright* con un perfil persistente de Microsoft Edge (`user_data_dir`), simulación de retención humana, ahorro de recursos (bloqueo de multimedia para ahorrar RAM/CPU) y un "Perro Guardián" (*Watchdog*) que auto-recarga el feed cuando detecta estancamientos.
*   🗄️ **Almacenamiento Relacional Normalizado:** Arquitectura en **MariaDB / MySQL** con colas transaccionales (`cola_enlaces`), seguimiento de métricas longitudinales y control automático de videos caídos, borrados o baneados.
*   🎙️ **Pipeline IA de Audio a Vector:** Descarga selectiva de audios MP3 con `yt-dlp`, transcripción automática con **Whisper (base)** y generación de Embeddings de 384 dimensiones para búsquedas semánticas conceptuales ("¿de qué habla el video?").
*   🧠 **Cerebro Text-to-SQL & RAG Secuencial:** Integración local con **Qwen 2.5 Coder (7B)** utilizando *Few-Shot Prompting* y un Glosario de Negocio inyectado para traducir lenguaje natural a consultas SQL precisas sin alucinaciones ni sobrecarga de VRAM.
*   📈 **Doble Interfaz Web con Memoria Persistente:**
    *   **Dashboard Estático (`app_dashboard.py`):** Panel tradicional ultrarrápido con selectores y pestañas (cero consumo de GPU).
    *   **BI Conversacional (`app_bi.py`):** Chatbot con memoria de corto plazo en disco (`historial_chat.json`), aprendizaje de personalidad del usuario (`perfil_usuario.txt`) y renderizado automático de gráficos Plotly (pasteles, barras, líneas, dispersión e histogramas).

---

## 📋 Prerrequisitos del Sistema

Antes de comenzar, asegúrate de tener instalado en tu computadora:

1.  **Python 3.12** (Imprescindible para entornos virtuales y compilación de librerías).
2.  **MariaDB o MySQL Server** (Corriendo localmente en el puerto 3306 por defecto o el que uses).
3.  **FFmpeg** (Obligatorio para la conversión de audios MP3 con yt-dlp y Whisper).
    *   *Nota:* Debes conocer la ruta donde está instalado (ej. `C:\FFmpeg\bin` o `D:\Media\FFmpeg`).
    *  Puedes descargarlo aquí [Github-FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds/releases), los ejecutables .exe están dentro del directorio 'bin'.
4.  **Ollama (Opcional)** (Para la Inteligencia Artificial Generativa Local).
    *   Descargar e instalar desde [ollama.com](https://ollama.com/).
5.  **Microsoft Edge** (Navegador base utilizado por Playwright para simular sesiones humanas reales).

---

## 🛠️ Guía de Instalación Rápida

### Paso 1: Clonar el Repositorio y Crear el Entorno Virtual
Abre tu terminal dentro de la carpeta del proyecto y ejecuta:

**En Windows:**
* Powershell
```bash
git clone https://github.com/JuanMonta/scrapping-tiktok.git
cd scrapping-tiktok
```

Crea la carpeta del entorno virtual

* Usando la dirección de instalación tu python.exe por ejemplo:
```bash
& "F:\Python\Python3.12x64\python.exe" -m venv .venv
```

* Usando la configuración de variable de entorno de Python en windows 
```bash
python -m venv .venv
```

* Activar el uso de entorno virtual, vital para que las dependencias se mantengan aisladas dentro del proyecto y no de forma global, lo que te permite evitar conflictos con dependencias y versiones de tus librerias globales.
```bash
.\.venv\Scripts\activate
```

### Paso 2: Instalar dependencias de Python
Instalar las dependencias necesarias, de preferencia instalar las dependencias una por una para evitar errores de pip al intentar buscar versiones estables para todas las dependencias del archivo requirements.txt.
* El siguiente comando te permitirá instalar las dependencias en orden uno por uno:
```bash
Get-Content requirements.txt | Where-Object { $_ -and -not $_.StartsWith("#") } | ForEach-Object { pip install $_ }
```

* Si lo quieres intentar de todas formas todo a la vez, puedes hacer:
```bash
pip install -r requirements.txt
```

### Paso 3: Descargar Motores Internos (Navegadores y LLM)  
Una vez terminado el comando anterior, ejecuta las siguientes descargas obligatorias para inicializar las herramientas:

* Descargar los motores de navegador de Playwright (Chromium y Edge)
```bash
playwright install chromium msedge
```

* **(OPCIONAL) Requiere Ollama**: Si deseas usar Streamlit con razonador ia Descargar el modelo de IA Generativa local en Ollama, para mis caso usé `qwen2.5-coder:7b` (Requiere ~4.7 GB de espacio). Caso contrario operará con semántica.
**El uso de IA está desactivada por defecto**
```bash
ollama pull qwen2.5-coder:7b
```
**(Nota: Los modelos de transcriptor Whisper y Sentence Transformers se descargarán automáticamente a tu memoria caché la primera vez que ejecutes sus respectivos scripts).**


### Paso 4: Configurar Variables de Entorno (.env y config.py)

1. Crea un archivo llamado .env en la raíz del proyecto para colocar tus propias credenciales secretas de base de datos:
```bash
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=tu_contraseña_secreta
DB_DATABASE=tiktok_analytics
OLLAMA_HOST=http://localhost:11434
```

2. Inicialización de la Base de Datos: Antes de ejecutar cualquier script, debes construir el esquema relacional en tu servidor SQL. En tu terminal ejecuta:
```bash
python 09_setup_bd.py
```

### Paso 5: 🚀 Flujo de Trabajo y Orden de Ejecución
El proyecto se divide en dos flujos operacionales: Producción Continua (el ciclo diario de extracción y análisis) y Diagnóstico de Emergencia (para auditar cambios en la web de TikTok en caso de bloqueo).

* **A. Flujo de Producción Contínua**

| Orden | Script | Función Principal |
| ------------ | ------------ | ------------ |
| 1 | 05_recolector_nativo.py | Abre automáticamente una ventana de navegador web, hace scroll evasivo e intercepta paquetes JSON limpios en la carpeta capturas/. (Detener con Ctrl+C cuando tengas suficientes). |
| 2 | 06_analizar_botin.py | Lee las capturas, hace doble verificación contra BD para descartar repetidos, inyecta nuevas URLs en la tabla de la bd  `cola_enlaces` y limpia el disco duro. |
| 3 | 07_procesador_videos.py | Lee la cola, descarga metadatos/audios con yt-dlp, marca videos caídos como CAIDO_O_PRIVADO y actualiza métricas si han pasado 'x' cantidad de dias días (Configurables en el archivo de `config.py`).|
| 4 | 08_transcriptor_whisper.py | Escanea los MP3 descargados y los transcribe en párrafos estructurados directamente a la tabla `videos` de la BD. |
| 5 | 10_generador_embeddings.py | Lee las transcripciones y genera matrices vectoriales JSON (384 dimensiones) para habilitar la búsqueda semántica. |

* **B. Flujo de Diagnóstico (Solo en caso de fallos o cambios de TikTok)**

| Orden | Script | Función Principal |
| :---: | :--- | :--- |
| 1 | 01_recolector_tiktok.py | Descarga una fotografía técnica del código HTML crudo real del servidor en diagnostico/contenido_tiktok.html. | 
| 2 | 02_descubrir_estructura.py | Realiza una autopsia al HTML e imprime en terminal todos los bloques 'script' e identificadores globales para descubrir si el nombre del contenedor cambió.| 
| 3 | 03_analizar_html.py | Prueba extraer el bloque de datos de hidratación (`__UNIVERSAL_DATA_FOR_REHYDRATION__`) y extrae URLs ocultas por Regex. | 
| 4 | 04_diagnostico_json.py | Revisa si tu perfil de navegador tiene banderas de bloqueo activas `(bot, isLoggedIn, abnormal)`. | 

## 📊 Interfaz Web (Visualización y BI)
Ejecuta en tu terminal
```bash
streamlit run app_bi.py
``` 
El sistema ofrece dos modalidades para explorar tus datos en el navegador utilizando Streamlit al configurar la variabale `USE_IA` del archivo `config` :

1. Modo Dashboard Estático (Ultra Rápido - Cero IA) `USE_IA=False`
Ideal para consultas cuantitativas instantáneas, tablas y gráficos Plotly sin consumir memoria VRAM de la tarjeta gráfica.

2. Modo Asistente Conversacional (Modelo IA + RAG) `USE_IA=True`
Interactúa en lenguaje natural. Pídele rankings numéricos (Text-to-SQL), búsquedas por tema de conversación en el video (Embeddings) o redacción de guiones inspirados en tus propios datos.

    * 💡 Ejemplos de comandos para el chat:
        * "Hazme un gráfico de pastel con los 5 videos que tienen más likes"
        * "Grafica en una línea cómo han variado las vistas según la fecha de publicación"
        * "¿En qué videos se habló sobre memorias RAM? Dame una tabla limitada a 100 palabras por transcripción"
        * "A partir de los 3 videos más vistos que hablen de tarjetas gráficas, redacta un guion original para TikTok"

    * 🧠 Panel de Aprendizaje: En la barra lateral puedes editar tu perfil personal (`perfil_usuario.txt`) para que la IA adopte tu tono, idioma y formato favorito permanentemente.

## 🛡️ Solución de Problemas Frecuentes
* Error `ModuleNotFoundError`: No module named `torchvision` al iniciar Streamlit:
    * **Causa**: El vigilante de archivos de Streamlit entra en conflicto al escanear la librería transformers buscando módulos de visión artificial.
    * **Solución**: Ejecuta en tu terminal .venv: pip install torchvision.

* Error `FileNotFoundError`: `[WinError 2]` El sistema no puede encontrar el archivo especificado (yt-dlp / Whisper):
    * **Causa**: Python no encuentra el ejecutable de FFmpeg.
    * **Solución**: Revisa la variable `CARPETA_FFMPEG` en `config.py` y asegúrate de que la ruta coincida exactamente con tu carpeta local donde está ffmpeg.exe.

* El gráfico de Streamlit arrojó error de renderizado o colores:
    * **Causa**: Alguna consulta arrojó números como cadenas de texto (string).
    * **Solución**: Nuestros motores `(.._cerebro_bi.py y app_bi.py)` ya cuentan con sanitización automática `(pd.to_numeric)` y paletas hexadecimales de colores predefinidos. Pulsa el botón `"🗑️ Limpiar Historial"` en la barra lateral para borrar cualquier intento corrupto anterior y vuelve a pedir el gráfico.

* El Administrador de Tareas muestra uso de GPU al 0% después de una consulta a la IA:
    * **Causa**: Es el comportamiento normal de Ollama. Una vez que el modelo de IA termina de redactar el SQL o un texto en pocos segundos, libera el uso del procesador gráfico pero mantiene el peso del modelo (por ejemplo si pesa 4.7GB) en la VRAM durante 5 minutos en espera de tu próxima pregunta para no perder velocidad.