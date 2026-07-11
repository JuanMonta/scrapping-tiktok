"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 04_descubrir_estructura.py
ORDEN DE EJECUCIÓN: Segundo (Flujo de Diagnóstico / Emergencia)

DESCRIPCIÓN:
    Realiza una "autopsia" al HTML local ('diagnostico/contenido_tiktok.html') utilizando un parseador nativo.
    Detecta la presencia de scripts de datos, variables JS del sistema y busca palabras clave
    de control (como Captchas, Login obligatorio o pantallas de error).
    Sirve para saber qué tan bloqueados estamos o si TikTok cambió sus scripts principales.
=============================================================================
"""

import re
from html.parser import HTMLParser


class AnalizadorTikTok(HTMLParser):
    def __init__(self):
        super().__init__()
        self.en_titulo = False
        self.titulo = ""
        self.scripts_encontrados = []
        self.dentro_de_script = False

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self.en_titulo = True
        if tag == "script":
            self.dentro_de_script = True
            # Convertimos los atributos a un diccionario para leerlos fácil
            attrs_dict = dict(attrs)
            if "id" in attrs_dict:
                self.scripts_encontrados.append(f"Script con ID: {attrs_dict['id']}")

    def handle_endtag(self, tag):
        if tag == "title":
            self.en_titulo = False
        if tag == "script":
            self.dentro_de_script = False

    def handle_data(self, data):
        if self.en_titulo:
            self.titulo = data
        if self.dentro_de_script:
            # Si el script contiene variables globales grandes, pescamos los primeros caracteres
            if "window." in data or "constant" in data or "STATE" in data:
                lineas = [linea.strip() for linea in data.split("\n") if linea.strip()]
                if lineas:
                    self.scripts_encontrados.append(
                        f"Contenido clave JS: {lineas[0][:100]}..."
                    )


def ejecutar_diagnostico():
    print("Iniciando autopsia del HTML local...")
    try:
        with open(
            "diagnostico/contenido_tiktok.html", "r", encoding="utf-8"
        ) as archivo:
            html = archivo.read()

        analizador = AnalizadorTikTok()
        analizador.feed(html)

        print("\n=== RESULTADOS DEL DIAGNÓSTICO ===")
        print(f"1. Título real indexado: {analizador.titulo.strip()}")
        print(
            f"2. Total de bloques <script> analizados: {len(analizador.scripts_encontrados)}"
        )
        print("\n3. Estructuras de datos detectadas (Muestra):")
        print("-" * 60)

        # Mostramos los primeros 15 scripts o variables interesantes que encontramos
        for s in analizador.scripts_encontrados[:15]:
            print(f" * {s}")
        print("-" * 60)

        # Buscaremos palabras clave sospechosas por si acaso
        print("\n4. Verificación de palabras de control:")
        for palabra in [
            "verify",
            "captcha",
            "security",
            "login",
            "something went wrong",
        ]:
            coincidencias = len(re.findall(palabra, html, re.IGNORECASE))
            print(f" - Palabra '{palabra}': {coincidencias} coincidencias.")

    except Exception as e:
        print(f"Error en el diagnóstico: {e}")


if __name__ == "__main__":
    ejecutar_diagnostico()
