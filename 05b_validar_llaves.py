"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 05b_validar_llaves.py
ORDEN DE EJECUCIÓN: Complemento de 05 (Validación / Diagnóstico)

DESCRIPCIÓN:
    Analiza todas las capturas reales de la API guardadas en 'capturas/'
    y determina EMPÍRICAMENTE cuáles son las llaves correctas del contenedor
    de videos que usa '05_recolector_nativo.py'.

    Concretamente valida:
      1. LLAVES_LISTAS_TIKTOK   -> ¿cuáles llaves contienen listas de videos reales?
      2. LLAVES_ID_VIDEO        -> ¿qué llaves identifican el ID de cada video?
      3. LLAVES_UNIQUE_ID_USER  -> ¿dónde está el nombre de usuario del autor?
    Y además DESCUBRE llaves nuevas que TikTok esté usando ahora y que no
    estén en config.py, para que puedas actualizarlas sin adivinar.

    Resultado: un reporte final que te dice si tu configuración sigue vigente.
=============================================================================
"""

import glob
import json
import os
import sys
from collections import Counter, defaultdict

import config

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def es_item_video(item):
    """Un item es video solo si tiene ID y un video real o un autor con usuario.

    Evita falsos positivos (ej. 'challenges'): los hashtags tienen 'id'+'desc'
    pero NO tienen diccionario 'video' ni 'author.uniqueId'.
    """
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
    """Un nodo es lista de videos si la mayoria de sus primeros items lo son."""
    if not isinstance(nodo, list) or not nodo:
        return False
    muestras = [e for e in nodo[:5] if isinstance(e, dict)]
    if not muestras:
        return False
    aciertos = sum(1 for e in muestras if es_item_video(e))
    return aciertos >= max(1, len(muestras) // 2)


def recorrer_estructura(nodo, listas_por_llave):
    """Barrido recursivo: registra cada llave cuyo valor sea una lista de videos."""
    if isinstance(nodo, dict):
        for k, v in nodo.items():
            if es_lista_de_videos(v):
                listas_por_llave[k].append(v)
            else:
                recorrer_estructura(v, listas_por_llave)
    elif isinstance(nodo, list):
        for elemento in nodo:
            recorrer_estructura(elemento, listas_por_llave)


def es_clave_id(clave):
    return (
        clave == "id"
        or clave == "aweme_id"
        or clave.endswith("_id")
        or clave.endswith("Id")
    )


def ejecutar_validacion():
    print("Iniciando validacion empirica de las llaves del contenedor de videos...")

    archivos = sorted(glob.glob(os.path.join(config.DIR_CAPTURAS, "api_capturada_*.json")))
    if not archivos:
        print(f"\n[ERROR] No hay capturas en '{config.DIR_CAPTURAS}'.")
        print("Ejecuta primero '05_recolector_nativo.py' para generar capturas.")
        return

    # Acumuladores globales
    listas_por_llave = defaultdict(list)
    total_videos = 0
    ids_en_items = Counter()
    autores_claves = Counter()
    items_examinados = 0

    for archivo in archivos:
        try:
            with open(archivo, "r", encoding="utf-8") as f:
                datos = json.load(f)
        except Exception:
            continue

        encontradas = defaultdict(list)
        recorrer_estructura(datos, encontradas)

        for k, listas in encontradas.items():
            listas_por_llave[k].extend(listas)
            for lista in listas:
                total_videos += len(lista)
                for item in lista:
                    items_examinados += 1
                    for clave in item:
                        if es_clave_id(clave) and item[clave]:
                            ids_en_items[clave] += 1
                    autor = item.get("author")
                    if isinstance(autor, dict):
                        for clave in config.LLAVES_UNIQUE_ID_USER:
                            if autor.get(clave):
                                autores_claves[clave] += 1

    print(f"\nArchivos analizados: {len(archivos)}")
    print(f"Videos encontrados en total: {total_videos}")

    print("\n=== 1. LLAVES DE LISTA CONFIGURADAS (LLAVES_LISTAS_TIKTOK) ===")
    configuradas = config.LLAVES_LISTAS_TIKTOK
    for llave in configuradas:
        lista = listas_por_llave.get(llave)
        if lista:
            n_videos = sum(len(l) for l in lista)
            n_bloques = len(lista)
            print(f"  [OK]  '{llave}': {n_bloques} bloques / {n_videos} videos")
        else:
            print(f"  [NO]  '{llave}': no aparecio en ninguna captura")

    # Solo reportamos llaves descubiertas que aparezcan en al menos 2 bloques
    # (evita ruido de falsos positivos como 'challenges' que solo aparece en 1)
    MIN_BLOQUES_NUEVA = 2
    descubiertas = sorted(
        k
        for k in listas_por_llave
        if k not in configuradas and len(listas_por_llave[k]) >= MIN_BLOQUES_NUEVA
    )
    print("\n=== 2. LLAVES DE LISTA DESCUBIERTAS (no estan en config) ===")
    if descubiertas:
        for llave in descubiertas:
            n_videos = sum(len(l) for l in listas_por_llave[llave])
            print(
                f"  [CANDIDATA] '{llave}': {len(listas_por_llave[llave])} bloques / {n_videos} videos"
            )
        print("\n  Si alguna es legitima, agregala a config.LLAVES_LISTAS_TIKTOK.")
    else:
        print("  (todas las llaves de lista encontradas ya estan en config)")

    print("\n=== 3. LLAVES DE ID EN LOS ITEMS (LLAVES_ID_VIDEO) ===")
    for llave in config.LLAVES_ID_VIDEO:
        print(f"  {'[OK]' if ids_en_items.get(llave) else '[NO]'} '{llave}': {ids_en_items.get(llave, 0)} items")
    ids_descubiertos = [k for k in ids_en_items if k not in config.LLAVES_ID_VIDEO]
    if ids_descubiertos:
        print("\n  LLAVES DE ID DESCUBIERTAS (INFORMATIVO, probablemente no son el ID del video):")
        for k in sorted(ids_descubiertos):
            print(f"    '{k}': {ids_en_items[k]} items")

    print("\n=== 4. LLAVES DE AUTOR (LLAVES_UNIQUE_ID_USER) ===")
    for llave in config.LLAVES_UNIQUE_ID_USER:
        print(f"  {'[OK]' if autores_claves.get(llave) else '[NO]'} '{llave}': {autores_claves.get(llave, 0)} autores")

    print("\n=== 5. CONCLUSION ===")
    hay_lista_configurada = any(listas_por_llave.get(llave) for llave in configuradas)
    hay_id_configurado = any(ids_en_items.get(llave) for llave in config.LLAVES_ID_VIDEO)

    if hay_lista_configurada and hay_id_configurado:
        print("  Tu configuracion actual de llaves sigue VIGENTE. 05 funciona correctamente.")
        if descubiertas:
            print(f"  Opcional: revisa las llaves nuevas descubiertas ({', '.join(descubiertas)}).")
    elif descubiertas:
        print("  [ALERTA] Las llaves configuradas NO aparecieron, pero se descubrieron estas:")
        for llave in sorted(descubiertas):
            print(f"     - '{llave}'")
        print("  Actualiza config.LLAVES_LISTAS_TIKTOK con la llave descubierta correcta.")
    else:
        print("  [ALERTA] No se encontraron llaves de video en las capturas.")
        print("  Revisa que las capturas sean de la API de videos (no de otros endpoints).")


if __name__ == "__main__":
    ejecutar_validacion()
