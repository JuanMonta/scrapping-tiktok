"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 02_analizar_botin.py
ORDEN DE EJECUCIÓN: Segundo (Flujo de Producción)

DESCRIPCIÓN:
    Analiza la carpeta 'capturas/' buscando TODOS los archivos JSON interceptados.
    Extrae y acumula de forma limpia las URLs definitivas de TikTok, elimina
    duplicados entre diferentes lotes y las guarda en 'registros/enlaces_videos.txt'.
=============================================================================
"""

import os
import json
import config

# Configuración de rutas
# Aseguramos la creación de carpetas utilizando las rutas centralizadas
os.makedirs(config.DIR_CAPTURAS, exist_ok=True)
os.makedirs(config.DIR_REGISTROS, exist_ok=True)


def extraer_urls_de_datos(datos):
    """Analiza el JSON e intenta construir las URLs reales de los videos"""
    urls = []

    # Buscador recursivo para localizar la lista de videos (itemList o aweme_list)
    def encontrar_items(obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k in ["itemList", "aweme_list", "items"] and isinstance(v, list):
                    return v
                resultado = encontrar_items(v)
                if resultado:
                    return resultado
        elif isinstance(obj, list):
            for elemento in obj:
                resultado = encontrar_items(elemento)
                if resultado:
                    return resultado
        return None

    items = encontrar_items(datos)

    if not items:
        return urls

    for item in items:
        try:
            video_id = item.get("id") or item.get("aweme_id")

            # Intentamos obtener el nickname del autor para crear la URL perfecta
            author_info = item.get("author", {})
            usuario = None
            if isinstance(author_info, dict):
                usuario = author_info.get("uniqueId") or author_info.get("unique_id")

            if video_id:
                if usuario:
                    urls.append(f"https://www.tiktok.com/@{usuario}/video/{video_id}")
                else:
                    # Alternativa si no encontramos el usuario (TikTok redirecciona automáticamente con solo el ID)
                    urls.append(f"https://www.tiktok.com/video/{video_id}")
        except Exception:
            continue

    return urls


def buscar_videos_en_capturas():
    if not os.path.exists(config.DIR_CAPTURAS):
        print(
            f"La carpeta '{config.DIR_CAPTURAS}' no existe todavía. Ejecuta primero 'recolector_nativo.py'."
        )
        return

    archivos = [
        f
        for f in os.listdir(config.DIR_CAPTURAS)
        if f.startswith("api_capturada_") and f.endswith(".json")
    ]

    if not archivos:
        print("No se encontraron archivos de captura en la carpeta 'capturas'.")
        return

    print(
        f"Detectados {len(archivos)} archivos en '{config.DIR_CAPTURAS}'. Procesando botín masivo..."
    )

    # 🆕 CONJUNTO PARA ACUMULAR TODOS LOS ENLACES DE TODOS LOS ARCHIVOS
    todas_las_urls = set()
    archivos_con_datos = 0

    for archivo in archivos:
        try:
            ruta_completa = os.path.join(config.DIR_CAPTURAS, archivo)
            with open(ruta_completa, "r", encoding="utf-8") as f:
                datos = json.load(f)

            urls_extraidas = extraer_urls_de_datos(datos)

            if urls_extraidas:
                archivos_con_datos += 1
                # 🆕 Acumulamos en el set (elimina duplicados automáticamente)
                todas_las_urls.update(urls_extraidas)
                print(
                    f"  -> +{len(urls_extraidas)} URLs leídas de '{archivo}' (Total acumulado único: {len(todas_las_urls)})"
                )

        except Exception as e:
            print(f"  ⚠️ Error leyendo el archivo {archivo}: {e}")
            continue

    # 🆕 GUARDADO FINAL DESPUÉS DE RECORRER TODOS LOS ARCHIVOS
    if todas_las_urls:
        print("\n" + "=" * 60)
        print(
            f"🎯 [RESUMEN DEL BOTÍN] Se extrajeron datos de {archivos_con_datos} archivos JSON."
        )
        print(f"🌟 Total de videos únicos listos para procesar: {len(todas_las_urls)}")
        print("=" * 60)

        # Guardamos la lista consolidada
        with open(config.ARCHIVO_ENLACES, "w", encoding="utf-8") as f_salida:
            for url in sorted(todas_las_urls):
                f_salida.write(f"{url}\n")

        print(
            f"✅ ¡Archivo maestro de enlaces guardado exitosamente en:\n   {config.ARCHIVO_ENLACES}!"
        )
    else:
        print(
            "\n❌ Ninguno de los archivos JSON en 'capturas/' contenía una lista de videos procesable."
        )


if __name__ == "__main__":
    buscar_videos_en_capturas()
