"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 02_descubrir_estructura.py
ORDEN DE EJECUCIÓN: Segundo (Flujo de Diagnóstico / Emergencia)

DESCRIPCIÓN:
    Realiza una "autopsia" completa al HTML local ('diagnostico/contenido_tiktok.html').
    Detecta y cataloga todos los elementos estructurales de la página:
      - Título y meta tags (SEO / OpenGraph)
      - Todos los bloques <script> (ID, src externo, type y contenido clasificado)
      - Contenedores de datos JSON (__UNIVERSAL_DATA_FOR_REHYDRATION__ y similares)
      - Iframes sospechosos (captchas, login)
      - Variables globales de JavaScript (window.*)
    Finalmente ejecuta un barrido de palabras de control por categoría y genera
    un semáforo de riesgo que indica qué tan bloqueados estamos por TikTok.
=============================================================================
"""

import os
import re
import sys
from html.parser import HTMLParser

import config

# Evita errores de codificacion al imprimir emojis en la consola de Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

UMBRAL_CRITICAS_ROJO = 2


class AnalizadorTikTok(HTMLParser):
    def __init__(self):
        super().__init__()
        self.titulo = ""
        self.meta_tags = []
        self.scripts = []
        self.iframes = []
        self.variables_globales = []
        self.contenedores_datos = []
        self._en_titulo = False
        self._en_script = False
        self._script_actual = None

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)

        if tag == "title":
            self._en_titulo = True

        elif tag == "meta":
            info = {k: v for k, v in attrs if v}
            if info:
                self.meta_tags.append(info)

        elif tag == "script":
            self._en_script = True
            self._script_actual = {
                "tipo": "externo" if attrs_dict.get("src") else "inline",
                "id": attrs_dict.get("id", ""),
                "src": attrs_dict.get("src", ""),
                "type": attrs_dict.get("type", ""),
                "snippet": "",
            }
            if self._script_actual["id"] in config.CONTENEDORES_DATOS_SCRIPT:
                self.contenedores_datos.append(self._script_actual["id"])

        elif tag == "iframe":
            self.iframes.append(attrs_dict.get("src", "") or "(sin src)")

    def handle_endtag(self, tag):
        if tag == "title":
            self._en_titulo = False
        elif tag == "script":
            self._en_script = False
            self.scripts.append(self._script_actual)
            self._script_actual = None

    def handle_data(self, data):
        if self._en_titulo and not self.titulo:
            self.titulo = data.strip()

        if self._en_script and self._script_actual is not None:
            texto = data.strip()
            if not texto:
                return

            if not self._script_actual["snippet"]:
                self._script_actual["snippet"] = texto[:120]

                if self._script_actual["tipo"] == "inline":
                    if texto.startswith(("{", "[")):
                        self._script_actual["tipo"] = "datos_json"
                    elif "window." in texto:
                        self._script_actual["tipo"] = "variables_js"
                    elif re.search(r"\b(function|const|let|var)\b", texto[:500]):
                        self._script_actual["tipo"] = "codigo_js"
                    else:
                        self._script_actual["tipo"] = "texto"

            if "window." in texto and len(self.variables_globales) < 10:
                vars_encontradas = re.findall(r"window\.(\w+)\s*=", texto)
                self.variables_globales.extend(
                    f"window.{v}" for v in vars_encontradas if v
                )


def detectar_contenedores_por_regex(html):
    """Barrido de respaldo por regex por si el parser se pierde con HTML malformado."""
    contenedores = set()
    for nombre in config.CONTENEDORES_DATOS_SCRIPT:
        if re.search(r'id="' + re.escape(nombre) + r'"', html):
            contenedores.add(nombre)
    return contenedores


def barrido_palabras_control(html):
    """Cuenta coincidencias por categoría. Solo informativo (los nombres de SDK son normales)."""
    reporte = {}
    total = 0
    for categoria, palabras in config.CONTROL_SEGURIDAD_POR_CATEGORIA.items():
        coincidencias = {
            palabra: len(re.findall(re.escape(palabra), html, re.IGNORECASE))
            for palabra in palabras
        }
        presentes = {p: c for p, c in coincidencias.items() if c > 0}
        subtotal = sum(presentes.values())
        total += subtotal
        reporte[categoria] = {"palabras": presentes, "total": subtotal}
    return reporte, total


def evaluar_riesgo(html, contenedores_presentes):
    """Semáforo real: se basa en frases críticas y en la presencia del contenedor de datos."""
    criticas = {}
    for palabra in config.PALABRAS_CONTROL_CRITICAS:
        cant = len(re.findall(re.escape(palabra), html, re.IGNORECASE))
        if cant:
            criticas[palabra] = cant
    total_criticas = sum(criticas.values())

    if not contenedores_presentes:
        nivel = "ROJO (El contenedor de datos cambio de nombre o desaparecio)"
    elif total_criticas >= UMBRAL_CRITICAS_ROJO:
        nivel = "ROJO (Alta probabilidad de bloqueo)"
    elif total_criticas == 1:
        nivel = "AMARILLO (Posible deteccion)"
    else:
        nivel = "VERDE (Sesion aparentemente sana)"
    return criticas, total_criticas, nivel


def ejecutar_diagnostico():
    print("Iniciando autopsia completa del HTML local...")

    if not os.path.exists(config.ARCHIVO_HTML_DIAG):
        print(f"\n[ERROR] No existe el archivo '{config.ARCHIVO_HTML_DIAG}'.")
        print("Primero ejecuta '01_recolector_tiktok.py' para capturar el HTML.")
        return

    try:
        with open(config.ARCHIVO_HTML_DIAG, "r", encoding="utf-8") as archivo:
            html = archivo.read()

        analizador = AnalizadorTikTok()
        analizador.feed(html)

        contenedores = sorted(
            set(analizador.contenedores_datos) | detectar_contenedores_por_regex(html)
        )

        print("\n=== 1. TITULO DE LA PAGINA ===")
        print(f" {analizador.titulo or '(sin titulo detectado)'}")

        print("\n=== 2. META TAGS (SEO / OpenGraph) ===")
        if analizador.meta_tags:
            for meta in analizador.meta_tags[:15]:
                if "property" in meta:
                    print(
                        f"  property={meta['property']} -> {meta.get('content', '')[:80]}"
                    )
                elif "name" in meta:
                    print(f"  name={meta['name']} -> {meta.get('content', '')[:80]}")
                elif "charset" in meta:
                    print(f"  charset={meta.get('charset')}")
                else:
                    print(f"  {meta}")
        else:
            print("  (sin meta tags detectados)")

        print("\n=== 3. BLOQUES <script> ===")
        print(f"  Total: {len(analizador.scripts)}")
        print("-" * 60)
        for i, s in enumerate(analizador.scripts, 1):
            if s["tipo"] == "externo":
                print(f"  [{i:02d}] Externo | src: {s['src'][:90]}")
            else:
                detalle_id = f" | id: {s['id']}" if s["id"] else ""
                detalle_type = f" | type: {s['type']}" if s["type"] else ""
                print(f"  [{i:02d}] {s['tipo'].upper()}{detalle_id}{detalle_type}")
                if s["snippet"]:
                    print(f"        contenido: {s['snippet']}...")
        print("-" * 60)

        print("\n=== 4. CONTENEDORES DE DATOS (Rehidratacion JSON) ===")
        if contenedores:
            for c in contenedores:
                print(f"  [ENCONTRADO] {c}")
        else:
            print("  [AVISO] Ningun contenedor de datos conocido detectado.")
            print("  TikTok pudo haber cambiado el nombre de su contenedor.")

        print("\n=== 5. IFRAMES (posibles captchas / login) ===")
        if analizador.iframes:
            for iframe in analizador.iframes[:10]:
                print(f"  {iframe[:100]}")
        else:
            print("  (sin iframes detectados)")

        print("\n=== 6. VARIABLES GLOBALES window.* ===")
        if analizador.variables_globales:
            for v in analizador.variables_globales[:10]:
                print(f"  {v}")
        else:
            print("  (sin variables globales window.* detectadas)")

        print("\n=== 7. BARRIDO DE PALABRAS DE CONTROL (INFORMATIVO) ===")
        print(
            "  (Los nombres de SDK como verify/captcha/login son NORMALES en una pagina sana)"
        )
        reporte, _total = barrido_palabras_control(html)
        for categoria, datos in reporte.items():
            print(f"  [{categoria}] total: {datos['total']}")
            if datos["palabras"]:
                for palabra, cant in sorted(
                    datos["palabras"].items(), key=lambda x: -x[1]
                ):
                    print(f"      - {palabra}: {cant}")
            else:
                print("      - (ninguna coincidencia)")

        print("\n=== 8. SEMAFORO DE RIESGO (basado en frases criticas) ===")
        criticas, total_criticas, nivel = evaluar_riesgo(html, bool(contenedores))
        print(f"  Contenedor de datos presente: {'SI' if contenedores else 'NO'}")
        if criticas:
            print(f"  Frases criticas encontradas: {total_criticas}")
            for palabra, cant in criticas.items():
                print(f"      - {palabra}: {cant}")
        else:
            print("  Frases criticas encontradas: 0")
        print(f"  Nivel: {nivel}")

    except Exception as e:  # noqa: BLE001 - el diagnostico debe reportar cualquier fallo
        print(f"Error en el diagnostico: {e}")


if __name__ == "__main__":
    try:
        ejecutar_diagnostico()
    except KeyboardInterrupt:
        print("\n⏹️ Ejecución interrumpida por el usuario (Ctrl+C).")
        raise SystemExit(130) from None
