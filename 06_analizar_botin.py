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
            # Para cuando sea search desenvolvemos el video si viene dentro de "item"
            if "item" in item and isinstance(item["item"], dict):
                item = item["item"]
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
    archivos_con_datos = 0
    archivos_para_borrar = []  # Lista para almacenar rutas de archivos leídos con éxito

    for archivo in archivos:
        try:
            ruta_completa = os.path.join(config.DIR_CAPTURAS, archivo)
            with open(ruta_completa, "r", encoding="utf-8") as f:
                datos = json.load(f)
            urls_extraidas = extraer_urls_de_datos(datos)
            if urls_extraidas:
                archivos_con_datos += 1
                todas_las_urls.update(urls_extraidas)

            # Si el archivo se leyó bien (tenga o no videos útiles), lo marcamos para borrar
            archivos_para_borrar.append(ruta_completa)
        except Exception as e:
            print(f"  ⚠️ Error leyendo el archivo {archivo}: {e}")
            continue

    insertados_nuevos = 0
    enlaces_descartados = 0

    if todas_las_urls:
        print(
            f"\n🌟 Total de videos únicos interceptados en el disco: {len(todas_las_urls)}"
        )
        print("🔌 Conectando a MariaDB para realizar DOBLE VERIFICACIÓN...")

        conexion = obtener_conexion_bd()
        cursor = conexion.cursor()

        # =====================================================================
        # Consultamos 'videos' y 'cola_enlaces' en la BD
        # =====================================================================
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
            for url in sorted(urls_realmente_nuevas):
                filas_afectadas = cursor.execute(
                    """
                    INSERT IGNORE INTO cola_enlaces (url, fecha_agregado) 
                    VALUES (%s, NOW());
                """,
                    (url,),
                )
                insertados_nuevos += filas_afectadas
        else:
            print(
                "ℹ️ Todos los videos interceptados ya existían en tu base de datos o en la cola."
            )

        cursor.close()
        conexion.close()
    else:
        print(
            f"\n❌ Ninguno de los archivos JSON en '{config.DIR_CAPTURAS}/' contenía videos procesables."
        )

    # =====================================================================
    # 🟢 LIMPIEZA DE DISCO (Garbage Collection Transaccional)
    # =====================================================================
    archivos_borrados = 0
    if archivos_para_borrar:
        print("\n🧹 Limpiando archivos JSON procesados del disco duro...")
        for ruta in archivos_para_borrar:
            try:
                os.remove(ruta)
                archivos_borrados += 1
            except Exception as e_del:
                print(f"  ⚠️ No se pudo borrar {os.path.basename(ruta)}: {e_del}")

    # Resumen final de la operación
    print("\n" + "=" * 60)
    print("🎯 [RESUMEN DE INGESTA Y LIMPIEZA]")
    print(f"  -> Archivos JSON analizados:      {len(archivos)}")
    print(f"  -> Archivos borrados del PC:      {archivos_borrados}")
    print(f"  -> Videos únicos en el botín:     {len(todas_las_urls)}")
    print(f"  -> Descartados por repetidos:     {enlaces_descartados}")
    print(f"  -> ENLACES NUEVOS EN COLA:        {insertados_nuevos}")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    buscar_videos_en_capturas()
