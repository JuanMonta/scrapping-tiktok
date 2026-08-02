"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: sync_env.py
ORDEN DE EJECUCIÓN: Mantenimiento / Desarrollo

DESCRIPCIÓN:
    Mantiene '.env.example' sincronizado con las variables de entorno que
    realmente lee 'config.py'. La FUENTE DE VERDAD es 'config.py': este script
    lo analiza con AST (sin importarlo, sin cargar dotenv) para descubrir cada
    llamada os.getenv() / os.environ.get() / os.environ[...] y compararla
    contra '.env.example' y contra tu '.env' local.

    ¿Por qué existe? Cuando el proyecto se actualiza desde GitHub, tu '.env'
    local NUNCA se sobrescribe (está en .gitignore), pero el nuevo 'config.py'
    puede exigir variables que tu '.env' aún no tiene, o dejar de usar otras.
    Este script te dice exactamente qué AGREGAR, RENOMBRAR o BORRAR.

    Modos:
      --update-example   Regenera '.env.example' desde config.py: agrega las
                         variables NUEVAS, conserva los valores/comentarios ya
                         escritos en el ejemplo y elimina las BORRADAS.
                         NUNCA toca tu '.env' local.
      --check            (por defecto) Informa el estado de sincronización
                         entre config.py, '.env.example' y tu '.env' local.
                         Solo LEE, no modifica nada.
      --check-ci         Para CI/GitHub Actions: termina con código de salida
                         distinto de 0 si '.env.example' quedó desincronizado
                         con config.py (variables nuevas/borradas).

    Uso típico (desarrollador, antes de publicar un cambio de config.py):
        python sync_env.py --update-example

    Uso típico (usuario, después de hacer 'git pull'):
        python sync_env.py --check
=============================================================================
"""

from __future__ import annotations

import argparse
import ast
import difflib
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


# =============================================================================
# 1. DESCUBRIMIENTO DE VARIABLES EN config.py (mediante AST)
# =============================================================================
def _args_de_getenv(nodo):
    """Extrae (nombre, tiene_default, default) de una llamada getenv/get."""
    args = nodo.args
    if not args:
        return None
    primero = args[0]
    if not (isinstance(primero, ast.Constant) and isinstance(primero.value, str)):
        return None
    nombre = primero.value
    tiene_default = len(args) >= 2
    default = None
    if tiene_default:
        try:
            default = ast.literal_eval(args[1])
        except (ValueError, SyntaxError):
            default = None
    return (nombre, tiene_default, default)


def _extraer_env_de_nodo(nodo):
    """Devuelve (nombre, tiene_default, default) si el nodo lee una env var."""
    if isinstance(nodo, ast.Call):
        func = nodo.func
        # os.getenv(...)
        if (
            isinstance(func, ast.Attribute)
            and isinstance(func.value, ast.Name)
            and func.value.id == "os"
            and func.attr == "getenv"
        ):
            return _args_de_getenv(nodo)
        # os.environ.get(...)
        if (
            isinstance(func, ast.Attribute)
            and isinstance(func.value, ast.Attribute)
            and func.value.attr == "environ"
            and func.attr == "get"
        ):
            return _args_de_getenv(nodo)
    # os.environ["NOMBRE"]  (sin default)
    if isinstance(nodo, ast.Subscript):
        valor = nodo.value
        if (
            isinstance(valor, ast.Attribute)
            and valor.attr == "environ"
            and isinstance(nodo.slice, ast.Constant)
            and isinstance(nodo.slice.value, str)
        ):
            return (nodo.slice.value, False, None)
    return None


def descubrir_variables_en_config(ruta):
    """Analiza config.py y devuelve la lista de variables de entorno leídas."""
    with open(ruta, "r", encoding="utf-8") as f:
        fuente = f.read()
    arbol = ast.parse(fuente)
    lineas = fuente.splitlines()

    # Mapa línea -> título de sección activa (ej. "# 5. CONFIGURACIÓN DE BASE...")
    seccion_por_linea = {}
    seccion_actual = "GENERAL"
    for i, texto in enumerate(lineas, start=1):
        limpio = texto.strip()
        if limpio.startswith("#"):
            contenido = limpio.lstrip("#").strip()
            if contenido and contenido[0].isdigit() and "." in contenido[:3]:
                seccion_actual = contenido
        seccion_por_linea[i] = seccion_actual

    variables = []
    for nodo in ast.walk(arbol):
        extraido = _extraer_env_de_nodo(nodo)
        if extraido:
            nombre, tiene_default, default = extraido
            linea = getattr(nodo, "lineno", 1)
            variables.append(
                {
                    "nombre": nombre,
                    "tiene_default": tiene_default,
                    "default": default,
                    "linea": linea,
                    "seccion": seccion_por_linea.get(linea, "GENERAL"),
                }
            )

    # Eliminamos duplicados conservando el orden de aparición en el código
    variables.sort(key=lambda v: v["linea"])
    vistos = set()
    unicos = []
    for v in variables:
        if v["nombre"] not in vistos:
            vistos.add(v["nombre"])
            unicos.append(v)
    return unicos


# =============================================================================
# 2. LECTURA DE ARCHIVOS .env / .env.example
# =============================================================================
def parsear_archivo_env(ruta):
    """Devuelve (dict nombre -> {valor, linea_texto}, lista de lineas crudas)."""
    resultado = {}
    lineas = []
    if not os.path.exists(ruta):
        return resultado, lineas
    with open(ruta, "r", encoding="utf-8") as f:
        lineas = f.read().splitlines()
    for linea in lineas:
        limpio = linea.strip()
        if not limpio or limpio.startswith("#") or "=" not in limpio:
            continue
        clave, _, valor = limpio.partition("=")
        clave = clave.strip()
        valor = valor.strip().strip('"').strip("'")
        resultado[clave] = {"valor": valor, "linea_texto": linea}
    return resultado, lineas


# =============================================================================
# 3. COMPARACIONES
# =============================================================================
def comparar_variables(vars_config, vars_example):
    """Devuelve (nuevas, eliminadas, cambiadas) según los nombres y defaults."""
    nombres_config = {v["nombre"] for v in vars_config}
    nombres_example = set(vars_example)

    nuevas = sorted(nombres_config - nombres_example)
    eliminadas = sorted(nombres_example - nombres_config)

    default_config = {v["nombre"]: v["default"] for v in vars_config}
    cambiadas = []
    for nombre in sorted(nombres_config & nombres_example):
        valor_documentado = vars_example[nombre]["valor"]
        dflt = default_config.get(nombre)
        # Solo avisamos si el ejemplo documenta un valor no vacío distinto al default
        if valor_documentado and dflt is not None and valor_documentado != str(dflt):
            cambiadas.append(nombre)
    return nuevas, eliminadas, cambiadas


def sugerir_renombres(eliminadas, nuevas):
    """Heurística: empareja nombres viejos/borrados con nuevos parecidos."""
    sugerencias = []
    usadas = set()
    for nueva in nuevas:
        candidata = None
        mejor = 0.0
        for vieja in eliminadas:
            if vieja in usadas:
                continue
            similitud = difflib.SequenceMatcher(None, vieja, nueva).ratio()
            if similitud > 0.55 and similitud > mejor:
                mejor = similitud
                candidata = vieja
        if candidata:
            usadas.add(candidata)
            sugerencias.append((candidata, nueva))
    return sugerencias


# =============================================================================
# 4. REGENERACIÓN DE .env.example
# =============================================================================
def _obtener_encabezado(lineas_viejo):
    """Captura el bloque de comentarios inicial del ejemplo anterior."""
    encabezado = []
    for linea in lineas_viejo:
        limpio = linea.strip()
        if not limpio:
            break
        if limpio.startswith("#"):
            if "===" in limpio:  # separador de sección: termina el encabezado
                break
            encabezado.append(linea)
        else:
            break
    return encabezado


def renderizar_example(vars_config, vars_example, lineas_viejo):
    """Construye el contenido nuevo de '.env.example'."""
    encabezado = _obtener_encabezado(lineas_viejo)
    if not encabezado:
        encabezado = [
            "# Variables de configuración para el archivo .env",
            "# Copia este archivo a '.env' y ajusta los valores según tu entorno.",
        ]

    salida = list(encabezado)
    salida.append("")
    salida.append("# Archivo generado con: python sync_env.py --update-example")
    salida.append("# NO edites a mano este archivo; edita config.py y regenéralo.")

    # Agrupamos por sección manteniendo el orden de aparición en config.py
    secciones_ordenadas = []
    por_seccion = {}
    for v in vars_config:
        seccion = v["seccion"]
        if seccion not in por_seccion:
            por_seccion[seccion] = []
            secciones_ordenadas.append(seccion)
        por_seccion[seccion].append(v)

    for seccion in secciones_ordenadas:
        salida.append("")
        salida.append("# " + "=" * 76)
        salida.append("# " + seccion)
        salida.append("# " + "=" * 76)
        for v in por_seccion[seccion]:
            nombre = v["nombre"]
            vieja = vars_example.get(nombre)
            if vieja and vieja["valor"]:
                # Conservamos la línea original del ejemplo (valor + comentario inline)
                salida.append(vieja["linea_texto"])
            else:
                default = v["default"]
                salida.append(
                    f"{nombre}={default}" if default is not None else f"{nombre}="
                )

    return "\n".join(salida) + "\n"


# =============================================================================
# 5. REPORTES
# =============================================================================
def imprimir_lista(titulo, items, marca, vacio="(ninguna)"):
    print(f"  {titulo}")
    if items:
        for item in items:
            print(f"     {marca} {item}")
    else:
        print(f"     {marca} {vacio}")


def reportar_check(vars_config, vars_example, vars_local, ejemplo_en_orden):
    nuevas, eliminadas, cambiadas = comparar_variables(vars_config, vars_example)

    print("\n=== 1. SINCRO: config.py  <->  .env.example ===")
    imprimir_lista("NUEVAS (en config.py, faltan en .env.example):", nuevas, "[+]")
    imprimir_lista("ELIMINADAS (en .env.example, ya no se leen en config.py):", eliminadas, "[-]")
    imprimir_lista("CAMBIADAS (default de config.py difiere del valor documentado):", cambiadas, "[~]")

    # Diff del .env local usando config.py como fuente de verdad
    nombres_config = {v["nombre"] for v in vars_config}
    nombres_local = set(vars_local)
    a_agregar = sorted(nombres_config - nombres_local)
    a_borrar = sorted(nombres_local - nombres_config)

    print("\n=== 2. TU .env LOCAL (guía de actualización) ===")
    imprimir_lista("AGREGAR a tu .env (los necesita config.py y faltan):", a_agregar, "[+]")
    imprimir_lista("BORRAR de tu .env (ya no los lee config.py):", a_borrar, "[-]")

    requeridas = sorted(
        v["nombre"] for v in vars_config if not v["tiene_default"]
    )
    imprimir_lista(
        "REQUERIDAS (sin default en config.py; debes definirlas):", requeridas, "[!]"
    )

    renombres = sugerir_renombres(eliminadas, nuevas)
    if renombres:
        print("\n=== 3. POSIBLES RENOMBRADOS (verifícalos) ===")
        for vieja, nueva in renombres:
            print(f"     ¿'{vieja}' pasó a llamarse '{nueva}'?")

    print("\n=== 4. SUGERENCIA ===")
    if not ejemplo_en_orden:
        print("  El archivo .env.example NO está sincronizado con config.py.")
        print("  El desarrollador debe regenerarlo con: python sync_env.py --update-example")
    if a_agregar or a_borrar:
        print("  Actualiza tu '.env' según las indicaciones de la sección 2.")
    print()

    return not ejemplo_en_orden


def main():
    parser = argparse.ArgumentParser(
        description="Mantiene .env.example sincronizado con las variables que lee config.py."
    )
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument(
        "--update-example",
        action="store_true",
        help="Regenera .env.example desde config.py (nunca toca tu .env).",
    )
    grupo.add_argument(
        "--check",
        action="store_true",
        help="Compara config.py, .env.example y tu .env local (solo lectura).",
    )
    grupo.add_argument(
        "--check-ci",
        action="store_true",
        help="Sale con código != 0 si .env.example está desincronizado (para CI).",
    )
    parser.add_argument("--config", default=os.path.join(BASE_DIR, "config.py"))
    parser.add_argument("--example", default=os.path.join(BASE_DIR, ".env.example"))
    parser.add_argument("--env", default=os.path.join(BASE_DIR, ".env"))
    args = parser.parse_args()

    if not os.path.exists(args.config):
        print(f"[ERROR] No se encontró el archivo de configuración: {args.config}")
        raise SystemExit(1)

    vars_config = descubrir_variables_en_config(args.config)
    if not vars_config:
        print("[ERROR] No se detectó ninguna variable de entorno en config.py.")
        print("  Busca llamadas os.getenv(...) u os.environ[...].")
        raise SystemExit(1)

    vars_example, lineas_example = parsear_archivo_env(args.example)
    vars_local, _ = parsear_archivo_env(args.env)

    nuevas, eliminadas, cambiadas = comparar_variables(vars_config, vars_example)
    ejemplo_en_orden = not nuevas and not eliminadas

    if args.update_example:
        contenido = renderizar_example(vars_config, vars_example, lineas_example)
        with open(args.example, "w", encoding="utf-8", newline="\n") as f:
            f.write(contenido)
        print(f"✅ '.env.example' regenerado: {args.example}")
        if nuevas:
            print("   Variables NUEVAS agregadas:", ", ".join(nuevas))
        if eliminadas:
            print("   Variables BORRADAS (ya no se usan):", ", ".join(eliminadas))
        if cambiadas:
            print("   Revisa el default de:", ", ".join(cambiadas))
        if not nuevas and not eliminadas and not cambiadas:
            print("   Ya estaba sincronizado, sin cambios.")
        raise SystemExit(0)

    if args.check_ci:
        if not ejemplo_en_orden:
            print("❌ .env.example DESINCRONIZADO con config.py.")
            if nuevas:
                print("   Faltan variables:", ", ".join(nuevas))
            if eliminadas:
                print("   Sobran variables:", ", ".join(eliminadas))
            print("   Ejecuta: python sync_env.py --update-example")
            raise SystemExit(1)
        print("✅ .env.example está sincronizado con config.py.")
        raise SystemExit(0)

    reportar_check(vars_config, vars_example, vars_local, ejemplo_en_orden)
    raise SystemExit(0)


if __name__ == "__main__":
    main()
