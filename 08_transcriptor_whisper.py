"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 08_transcriptor_whisper.py
ORDEN DE EJECUCIÓN: Cuarto (Flujo de Producción)

DESCRIPCIÓN:
    Escanea la carpeta 'videos_tiktok_scrap' de forma recursiva.
    Inyecta dinámicamente la ruta de FFmpeg en el PATH de ejecución para que
    Whisper pueda procesar los audios sin configuraciones globales en Windows.
=============================================================================
"""

import os
import json
import whisper

# ⚠️ CONFIGURACIÓN DE TU RUTA DE FFMPEG
# Whisper necesita la CARPETA contenedora, no el archivo .exe directo.
CARPETA_FFMPEG = r"D:\JellyFinServer\JellyFinTools"

# Inyectamos dinámicamente la carpeta en el PATH del sistema para este script
if os.path.exists(CARPETA_FFMPEG):
    os.environ["PATH"] += os.path.pathsep + CARPETA_FFMPEG
else:
    print(f"[ALERTA] No se encontró la carpeta de FFmpeg en: {CARPETA_FFMPEG}")

DIRECTORIO_RAIZ = "videos_tiktok_scrap"


def iniciar_transcripcion_pipeline():
    # 1. Cargar el modelo en memoria
    print("🤖 Cargando modelo Whisper ('base')... Por favor, espera.")
    modelo = whisper.load_model("base")
    print("✅ Modelo cargado correctamente.\n")

    # 2. Escaneo recursivo de la estructura de carpetas
    if not os.path.exists(DIRECTORIO_RAIZ):
        print(f"[ERROR] No existe la carpeta raíz '{DIRECTORIO_RAIZ}'.")
        return

    encontrados = 0
    procesados = 0

    # Recorremos todas las subcarpetas buscando archivos de audio
    for root, dirs, files in os.walk(DIRECTORIO_RAIZ):
        if "audio.mp3" in files:
            encontrados += 1
            ruta_audio = os.path.join(root, "audio.mp3")
            ruta_txt = os.path.join(root, "transcripcion.txt")
            ruta_json = os.path.join(root, "datos_analiticos.json")

            # Evitamos procesar dos veces el mismo video si ya tiene transcripción
            if os.path.exists(ruta_txt):
                continue

            print(f"[{encontrados}] Procesando audio en: {os.path.basename(root)}")

            try:
                # Ejecutar la transcripción indicando el idioma español
                resultado = modelo.transcribe(ruta_audio, language="es")

                # ESTRUCTURACIÓN INTELIGENTE DE PÁRRAFOS
                parrafos = []
                parrafo_actual = ""

                for segmento in resultado.get("segments", []):
                    texto_segmento = segmento["text"].strip()

                    # Unimos el texto cuidando los espacios
                    if parrafo_actual:
                        parrafo_actual += " " + texto_segmento
                    else:
                        parrafo_actual = texto_segmento

                    # Si termina en puntuación fuerte y ya tiene más de 120 caracteres, cortamos el párrafo
                    if (
                        texto_segmento.endswith((".", "?", "!"))
                        and len(parrafo_actual) > 120
                    ):
                        parrafos.append(parrafo_actual)
                        parrafo_actual = ""

                # Si sobró texto que no terminó en punto, lo agregamos como el último párrafo
                if parrafo_actual:
                    parrafos.append(parrafo_actual)

                # Unimos todos los párrafos con doble salto de línea
                texto_transcrito_formateado = "\n\n".join(parrafos)

                # Guardar en un archivo de texto independiente
                with open(ruta_txt, "w", encoding="utf-8") as f_txt:
                    f_txt.write(texto_transcrito_formateado)

                # Inyectar la transcripción en tu JSON analítico existente
                if os.path.exists(ruta_json):
                    with open(ruta_json, "r", encoding="utf-8") as f_json:
                        datos_analiticos = json.load(f_json)

                    datos_analiticos["transcripcion_whisper"] = (
                        texto_transcrito_formateado
                    )

                    with open(ruta_json, "w", encoding="utf-8") as f_json:
                        json.dump(
                            datos_analiticos, f_json, indent=4, ensure_ascii=False
                        )

                print(
                    f"  --> ✅ Transcripción guardada exitosamente en párrafos estructurados."
                )
                procesados += 1

            except Exception as e:
                print(f"  --> ❌ Error transcribiendo este archivo: {e}")

    print(
        f"\n🎉 ¡Proceso finalizado! Se encontraron {encontrados} carpetas de video y se transcribieron {procesados} nuevas."
    )


if __name__ == "__main__":
    iniciar_transcripcion_pipeline()
