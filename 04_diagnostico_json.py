"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 04_diagnostico_json.py
ORDEN DE EJECUCIÓN: Cuarto (Flujo de Diagnóstico / Emergencia)

DESCRIPCIÓN:
    Carga y analiza el archivo 'diagnostico/datos_rehidratados.json'.
    Inspecciona variables críticas de la sesión, tales como: región asignada,
    idioma, tipo de dispositivo, si el bot logró iniciar sesión correctamente,
    y analiza de forma preventiva si existen alarmas o flags de "Detección de Bot" activas.
=============================================================================
"""

import json

import config


def analizar_detalles_contexto():
    print("Analizando datos del contexto capturado...")
    try:
        with open(config.ARCHIVO_JSON_DIAG, "r", encoding="utf-8") as f:
            datos = json.load(f)

        # Accedemos de forma segura al contexto de la app
        app_context = datos.get("__DEFAULT_SCOPE__", {}).get("webapp.app-context", {})

        print("\n=== DETALLES DE SESIÓN EN DETECTADOS ===")
        print(f"1. Región detectada: {app_context.get('region', 'No especificada')}")
        print(f"2. Idioma: {app_context.get('language', 'No especificado')}")
        print(f"3. Dispositivo: {app_context.get('deviceType', 'No especificado')}")
        print(f"4. ¿Está logueado?: {app_context.get('isLoggedIn', 'No especificado')}")

        # Buscamos si existe alguna advertencia o parámetro de bot
        bot_keys = [
            k
            for k in app_context
            if "bot" in k.lower() or "abnormal" in k.lower()
        ]
        if bot_keys:
            print("\n=== ALERTAS DE SEGURIDAD ===")
            for key in bot_keys:
                print(f" - {key}: {app_context[key]}")
        else:
            print(
                "\n--> No se detectaron llaves de bloqueo por bot explícitas en el contexto."
            )

    except Exception as e:  # noqa: BLE001 - el diagnostico debe reportar cualquier fallo
        print(f"Error al analizar el JSON: {e}")


if __name__ == "__main__":
    try:
        analizar_detalles_contexto()
    except KeyboardInterrupt:
        print("\n⏹️ Ejecución interrumpida por el usuario (Ctrl+C).")
        raise SystemExit(130) from None
