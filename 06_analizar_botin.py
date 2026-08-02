"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 06_analizar_botin.py
ORDEN DE EJECUCIÓN: Segundo (Flujo de Producción)

DESCRIPCIÓN:
    Analiza la carpeta 'capturas/' buscando TODOS los archivos JSON interceptados.
    Realiza una DOBLE VERIFICACIÓN contra las tablas 'videos' y 'cola_enlaces'
    para evitar re-inyectar videos ya procesados.
    Finalmente, ejecuta una limpieza de disco borrando los JSON ya procesados.
=============================================================================
"""

import json
import os
import sys

import pymysql

import config

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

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


def es_item_video(item):
    """Un item es video solo si tiene ID y un video real o un autor con usuario."""
    if not isinstance(item, dict):
        return False
    tiene_id = any(item.get(clave) for clave in config.LLAVES_ID_VIDEO)
    video = item.get("video")
    autor = item.get("author")
    tiene_marca = isinstance(video, dict) or (
        isinstance(autor, dict)
        and any(autor.get(clave) for clave in config.LLAVES_UNIQUE_ID_USER)
    )
    return tiene_id and tiene_marca


def es_lista_de_videos(nodo):
    """Detecta listas de videos por ESTRUCTURA, sin depender del nombre de la llave."""
    if not isinstance(nodo, list) or not nodo:
        return False
    muestras = [e for e in nodo[:5] if isinstance(e, dict)]
    if not muestras:
        return False
    aciertos = sum(1 for e in muestras if es_item_video(e))
    return aciertos >= max(1, len(muestras) // 2)


def extraer_urls_de_datos(datos):
    urls = set()
    listas_de_videos = []

    def recorrer(nodo):
        if isinstance(nodo, dict):
            for v in nodo.values():
                if es_lista_de_videos(v):
                    listas_de_videos.append(v)
                else:
                    recorrer(v)
        elif isinstance(nodo, list):
            for elemento in nodo:
                recorrer(elemento)

    recorrer(datos)

    for items in listas_de_videos:
        for item in items:
            if not isinstance(item, dict):
                continue
            if isinstance(item.get("item"), dict):
                item = item["item"]
            video_id = next(
                (item.get(clave) for clave in config.LLAVES_ID_VIDEO if item.get(clave)),
                None,
            )
            if not video_id:
                continue
            autor_info = item.get("author")
            usuario = None
            if isinstance(autor_info, dict):
                usuario = next(
                    (
                        autor_info.get(clave)
                        for clave in config.LLAVES_UNIQUE_ID_USER
                        if autor_info.get(clave)
                    ),
                    None,
                )
            if usuario:
                urls.add(f"https://www.tiktok.com/@{usuario}/video/{video_id}")
            else:
                urls.add(f"https://www.tiktok.com/video/{video_id}")
    return urls


def buscar_videos_en_capturas():
    if not os.path.exists(config.DIR_CAPTURAS):
        print(
            f"La carpeta '{config.DIR_CAPTURAS}' no existe todavía. Ejecuta primero tu recolector nativo."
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
    url_a_tag = {}
    archivos_con_datos = 0
    archivos_para_borrar = []

    tag_fallback = config.fuente_descubrimiento()

    for archivo in archivos:
        ruta_completa = os.path.join(config.DIR_CAPTURAS, archivo)
        try:
            with open(ruta_completa, "r", encoding="utf-8") as f:
                datos = json.load(f)
        except (json.JSONDecodeError, UnicodeDecodeError, OSError) as e:
            print(
                f"  [aviso] El archivo {archivo} es ilegible o corrupto y se conserva: {e}"
            )
            continue

        urls_extraidas = extraer_urls_de_datos(datos)
        if urls_extraidas:
            archivos_con_datos += 1
            todas_las_urls.update(urls_extraidas)
            # El tag/fuente viene embebido por 05 (__meta__); si falta, usamos
            # la fuente activa de la sesión (compat con capturas viejas: tag_origen)
            meta = datos.get("__meta__", {}) if isinstance(datos, dict) else {}
            tag_archivo = (
                meta.get("fuente_origen")
                or meta.get("tag_origen")
                or tag_fallback
            )
            for u in urls_extraidas:
                url_a_tag.setdefault(u, tag_archivo)

        # Si el archivo se leyó bien (tenga o no videos útiles), lo marcamos para borrar
        archivos_para_borrar.append(ruta_completa)

    insertados_nuevos = 0
    enlaces_descartados = 0
    error_ingesta = False

    if todas_las_urls:
        print(
            f"\n🌟 Total de videos únicos interceptados en el disco: {len(todas_las_urls)}"
        )
        print("🔌 Conectando a MariaDB para realizar DOBLE VERIFICACIÓN...")

        conexion = None
        try:
            conexion = obtener_conexion_bd()
            cursor = conexion.cursor()

            print("  --> Consultando videos ya procesados en tabla `videos`...")
            cursor.execute("SELECT url_origen FROM videos;")
            urls_en_videos = {fila[0] for fila in cursor.fetchall()}

            print("  --> Consultando videos en espera en tabla `cola_enlaces`...")
            cursor.execute("SELECT url FROM cola_enlaces;")
            urls_en_cola = {fila[0] for fila in cursor.fetchall()}

            # Unimos ambos conjuntos para saber todo lo que el sistema ya conoce
            urls_conocidas = urls_en_videos | urls_en_cola

            # Resta de conjuntos en RAM (Ultrarrápido)
            urls_realmente_nuevas = todas_las_urls - urls_conocidas
            enlaces_descartados = len(todas_las_urls) - len(urls_realmente_nuevas)

            if urls_realmente_nuevas:
                print(
                    f"🎯 Inyectando {len(urls_realmente_nuevas)} enlaces verdaderamente NUEVOS a la cola..."
                )
                cursor.executemany(
                    """
                    INSERT IGNORE INTO cola_enlaces (url, fuente_origen, fecha_agregado) 
                    VALUES (%s, %s, NOW());
                    """,
                    [
                        (url, url_a_tag.get(url, tag_fallback))
                        for url in sorted(urls_realmente_nuevas)
                    ],
                )
                insertados_nuevos = cursor.rowcount
            else:
                print(
                    "ℹ️ Todos los videos interceptados ya existían en tu base de datos o en la cola."
                )

            cursor.close()
        except pymysql.Error as e:
            error_ingesta = True
            print(f"\n[ERROR] No se pudo completar la ingesta en MariaDB: {e}")
            print("Se conservan las capturas en disco para revisarlas manualmente.")
        finally:
            if conexion:
                conexion.close()
    else:
        print(
            f"\n❌ Ninguno de los archivos JSON en '{config.DIR_CAPTURAS}/' contenía videos procesables."
        )
        print(
            "⚠️ Es posible que TikTok haya cambiado su estructura. Se conservan los archivos para diagnóstico."
        )
        print("Ejecuta '02_descubrir_estructura.py' y '05b_validar_llaves.py' para investigar.")

    # =====================================================================
    # 🟢 LIMPIEZA DE DISCO: solo si hubo ingesta exitosa y videos reales
    # =====================================================================
    archivos_borrados = 0
    if archivos_para_borrar and todas_las_urls and not error_ingesta:
        print("\n🧹 Limpiando archivos JSON procesados del disco duro...")
        for ruta in archivos_para_borrar:
            try:
                os.remove(ruta)
                archivos_borrados += 1
            except OSError as e_del:
                print(f"  [aviso] No se pudo borrar {os.path.basename(ruta)}: {e_del}")
    elif archivos_para_borrar:
        print("\nSe conservan los archivos JSON en disco (no hubo ingesta exitosa o no había videos).")

    # Resumen final de la operación
    print("\n" + "=" * 60)
    print("🎯 [RESUMEN DE INGESTA Y LIMPIEZA]")
    print(f"  -> Archivos JSON analizados:      {len(archivos)}")
    print(f"  -> Archivos con videos útiles:    {archivos_con_datos}")
    print(f"  -> Archivos borrados del PC:      {archivos_borrados}")
    print(f"  -> Videos únicos en el botín:     {len(todas_las_urls)}")
    print(f"  -> Descartados por repetidos:     {enlaces_descartados}")
    print(f"  -> ENLACES NUEVOS EN COLA:        {insertados_nuevos}")
    if error_ingesta:
        print("  -> ⚠️ INGESTA INCOMPLETA: las capturas NO se borraron.")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    try:
        buscar_videos_en_capturas()
    except KeyboardInterrupt:
        print("\n⏹️ Ejecución interrumpida por el usuario (Ctrl+C).")
        print("Capturas no ingeridas conservadas en disco. La próxima ejecución reanudará.")
        raise SystemExit(130) from None
