"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 06_analizar_botin.py
ORDEN DE EJECUCIÓN: Segundo (Flujo de Producción)

DESCRIPCIÓN:
    Analiza la carpeta 'capturas/' buscando TODOS los archivos JSON interceptados.
    Extrae y acumula de forma limpia las URLs definitivas de TikTok e inyecta
    los nuevos enlaces directamente en la tabla temporal 'cola_enlaces' de MariaDB.
=============================================================================
"""

import os
import json
import pymysql
import config

os.makedirs(config.DIR_CAPTURAS, exist_ok=True)


def obtener_conexion_bd():
    return pymysql.connect(
        host=config.BD_CONFIG["host"],
        port=config.BD_CONFIG["port"],
        user=config.BD_CONFIG["user"],
        password=config.BD_CONFIG["password"],
        database=config.BD_CONFIG["database"],
        charset=config.BD_CONFIG["charset"],
        autocommit=True,
    )


def extraer_urls_de_datos(datos):
    urls = []

    def encontrar_items(obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k in config.LLAVES_LISTAS_TIKTOK and isinstance(v, list):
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
            video_id = next(
                (item.get(key) for key in config.LLAVES_ID_VIDEO if item.get(key)), None
            )
            author_info = item.get("author", {})
            usuario = None
            if isinstance(author_info, dict):
                usuario = next(
                    (
                        author_info.get(key)
                        for key in config.LLAVES_UNIQUE_ID_USER
                        if author_info.get(key)
                    ),
                    None,
                )

            if video_id:
                if usuario:
                    urls.append(f"https://www.tiktok.com/@{usuario}/video/{video_id}")
                else:
                    urls.append(f"https://www.tiktok.com/video/{video_id}")
        except Exception:
            continue
    return urls


def buscar_videos_en_capturas():
    if not os.path.exists(config.DIR_CAPTURAS):
        print(
            f"La carpeta '{config.DIR_CAPTURAS}' no existe todavía. Ejecuta primero '05_recolector_nativo.py'."
        )
        return

    archivos = [
        f
        for f in os.listdir(config.DIR_CAPTURAS)
        if f.startswith(config.PREFIX_ARCHIVOS_CAPTURA) and f.endswith(".json")
    ]
    if not archivos:
        print(
            f"No se encontraron archivos de captura en la carpeta '{config.DIR_CAPTURAS}'."
        )
        return

    print(
        f"Detectados {len(archivos)} archivos en '{config.DIR_CAPTURAS}'. Procesando botín..."
    )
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
                todas_las_urls.update(urls_extraidas)
        except Exception as e:
            print(f"  ⚠️ Error leyendo el archivo {archivo}: {e}")
            continue

    if todas_las_urls:
        print(f"\n🌟 Total de videos únicos interceptados: {len(todas_las_urls)}")
        print("🔌 Conectando a MariaDB para inyectar en `cola_enlaces`...")

        conexion = obtener_conexion_bd()
        cursor = conexion.cursor()

        insertados_nuevos = 0
        for url in sorted(todas_las_urls):
            # INSERT IGNORE evita errores si el enlace ya existía en la cola
            filas_afectadas = cursor.execute(
                """
                INSERT IGNORE INTO cola_enlaces (url, fecha_agregado) 
                VALUES (%s, NOW());
            """,
                (url,),
            )
            insertados_nuevos += filas_afectadas

        cursor.close()
        conexion.close()

        print("\n" + "=" * 60)
        print(f"🎯 [RESUMEN DE INGESTA A BASE DE DATOS]")
        print(f"  -> Archivos JSON procesados: {archivos_con_datos}")
        print(f"  -> Enlaces nuevos agregados a la cola: {insertados_nuevos}")
        print(
            f"  -> Enlaces que ya existían en cola: {len(todas_las_urls) - insertados_nuevos}"
        )
        print("=" * 60 + "\n")
    else:
        print(
            f"\n❌ Ninguno de los archivos JSON en '{config.DIR_CAPTURAS}/' contenía videos procesables."
        )


if __name__ == "__main__":
    buscar_videos_en_capturas()
