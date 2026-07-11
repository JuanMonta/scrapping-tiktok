"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 05_analizar_html.py
ORDEN DE EJECUCIÓN: Tercero (Flujo de Diagnóstico / Emergencia)

DESCRIPCIÓN:
    Examina el archivo 'diagnostico/contenido_tiktok.html' y, mediante expresiones regulares,
    localiza y extrae el bloque de datos JSON oculto de TikTok: '__UNIVERSAL_DATA_FOR_REHYDRATION__'.
    Guarda la información decodificada en 'datos_rehidratados.json', que contiene
    la base de datos con la que TikTok construye visualmente la web en el navegador.
=============================================================================
"""

import json
import re


def analizar_rehydration_local():
    print("Iniciando extracción del bloque __UNIVERSAL_DATA_FOR_REHYDRATION__...")

    try:
        # Leemos el archivo HTML que guardó Obscura
        with open(
            "diagnostico/contenido_tiktok.html", "r", encoding="utf-8"
        ) as archivo:
            html = archivo.read()

        # Expresión regular ajustada al ID exacto que encontraste
        # Al usar ([^<]+) el motor de Python no tiene que ir preguntándose carácter por carácter "¿sigue un  aquí?".
        # Simplemente devora todo el texto de golpe hasta encontrar el siguiente '<' el cierre del script.
        patron_exacto = r'id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>([^<]+)</script>'
        resultado = re.search(patron_exacto, html)

        if resultado:
            print("¡Logrado! Bloque de datos localizado.")
            # Convertimos el texto a un objeto JSON de Python (diccionario)
            datos_json = json.loads(resultado.group(1))

            # Lo guardamos bonito en un archivo para poder revisarlo
            with open(
                "diagnostico/datos_rehidratados.json", "w", encoding="utf-8"
            ) as f_json:
                json.dump(datos_json, f_json, indent=4, ensure_ascii=False)
            print(
                "--> Datos estructurados guardados en 'diagnostico/datos_rehidratados.json'"
            )

            # Vamos a explorar las llaves principales para entender la estructura
            print("\n=== ESTRUCTURA DEL JSON ENCONTRADO ===")
            claves_principales = list(datos_json.keys())
            print(f"Llaves de primer nivel: {claves_principales}")

            # Intentamos navegar en las subllaves típicas de TikTok
            # Usualmente la estructura es: datos_json['__DEFAULT_SCOPE__']['webapp.challenge-detail']
            if "__DEFAULT_SCOPE__" in datos_json:
                sub_claves = list(datos_json["__DEFAULT_SCOPE__"].keys())
                print(f"Llaves dentro de __DEFAULT_SCOPE__: {sub_claves}")

                # Buscamos de forma inteligente si existe alguna lista de videos de forma directa
                texto_json = json.dumps(datos_json)
                urls_escondidas = set(
                    re.findall(
                        re.escape("https://www.tiktok.com/") + r"@[^/]+/video/\d+",
                        texto_json,
                    )
                )

                print(
                    f"\n--> ¡Se detectaron {len(urls_escondidas)} URLs de videos reales dentro del JSON!"
                )
                if urls_escondidas:
                    print("-" * 60)
                    for i, url in enumerate(list(urls_escondidas)[:5]):
                        print(f" Video #{i+1}: {url}")
                    print("-" * 60)

        else:
            print(
                "[Error] No se pudo extraer el JSON. El patrón de la expresión regular falló."
            )

    except Exception as e:
        print(f"Error durante el análisis del JSON: {e}")


if __name__ == "__main__":
    analizar_rehydration_local()
