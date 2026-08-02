"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 05_recolector_nativo.py
ORDEN DE EJECUCIÓN: Primero (Flujo de Producción)

DESCRIPCIÓN:
    Inicia Microsoft Edge utilizando un perfil persistente ('session_tiktok')
    para simular un comportamiento humano y mantener sesiones activas.
    Actúa como un "Radar de Red" interceptando en tiempo real el tráfico de TikTok.
    Cuando detecta llamadas de API que contienen datos estructurados de videos,
    los guarda automáticamente dentro de la carpeta 'capturas/'.
=============================================================================
"""

import json
import os
import random
import subprocess
import sys
import threading
import time

from playwright.sync_api import sync_playwright

import config
import overlay
import utils

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Configuración de rutas
# Aseguramos la creación de carpetas utilizando las rutas centralizadas
os.makedirs(config.DIR_CAPTURAS, exist_ok=True)
os.makedirs(config.DIR_SESSION, exist_ok=True)


# CONJUNTO GLOBAL PARA EVITAR DUPLICADOS EN LA SESIÓN ACTUAL
VIDEOS_CAPTURA_MEMORIA = set()


# =============================================================================
# COSECHADOR VISUAL DOM (Atrapa videos directamente de la pantalla)
# =============================================================================
def cosechar_dom_en_pantalla(pagina):
    """
    Escanea las etiquetas <a> visibles en el DOM. Si encuentra videos que no
    llegaron por la red, los estructura como JSON y los guarda en 'capturas/'.
    """
    try:
        enlaces = pagina.query_selector_all("a[href*='/video/']")
        paquete_dom = {
            "__meta__": {"fuente_origen": config.fuente_descubrimiento()},
            "data": [],
        }
        ids_encontrados = set()

        for e in enlaces:
            href = e.get_attribute("href")
            if href and "/video/" in href:
                import re

                match_id = re.search(r"/video/(\d+)", href)
                match_user = re.search(r"@[^/]+", href)

                if match_id:
                    v_id = match_id.group(1)
                    user = (
                        match_user.group(0).replace("@", "")
                        if match_user
                        else "usuario"
                    )

                    if v_id not in VIDEOS_CAPTURA_MEMORIA:
                        ids_encontrados.add(v_id)
                        paquete_dom["data"].append(
                            {"id": v_id, "author": {"uniqueId": user}}
                        )

        if ids_encontrados:
            VIDEOS_CAPTURA_MEMORIA.update(ids_encontrados)
            nombre_archivo = (
                f"{config.PREFIX_ARCHIVOS_CAPTURA}dom_{int(time.time() * 1000)}.json"
            )
            ruta_completa = os.path.join(config.DIR_CAPTURAS, nombre_archivo)

            with open(ruta_completa, "w", encoding="utf-8") as f:
                json.dump(paquete_dom, f, indent=4, ensure_ascii=False)

            print(
                f"👁️ [COSECHA DOM] ¡Se atraparon {len(ids_encontrados)} videos en pantalla! Guardado en {nombre_archivo}"
            )
            return len(ids_encontrados)
    except Exception:
        pass
    return 0


def extraer_ids_de_lote(nodo):
    # Busca de forma recursiva todos los IDs de videos dentro del JSON interceptado.
    ids = set()
    if isinstance(nodo, dict):
        for k, v in nodo.items():
            if k in config.LLAVES_LISTAS_TIKTOK and isinstance(v, list):
                for item in v:
                    if isinstance(item, dict):
                        # Para cuando sea search buscamos 'item'
                        if "item" in item and isinstance(item["item"], dict):
                            item = item["item"]
                        video_id = next(
                            (
                                item.get(key)
                                for key in config.LLAVES_ID_VIDEO
                                if item.get(key)
                            ),
                            None,
                        )
                        if video_id:
                            ids.add(str(video_id))
            else:
                ids.update(extraer_ids_de_lote(v))
    elif isinstance(nodo, list):
        for elemento in nodo:
            ids.update(extraer_ids_de_lote(elemento))
    return ids


def analizar_trafico_red(response):
    try:
        url = response.url
        if "tiktok.com" in url:
            # Filtro de endpoints de datos
            if any(keyword in url for keyword in config.KEYWORDS_TRAFICO_API):
                try:
                    datos = response.json()

                    # 🆕 Extraemos los IDs de este paquete específico
                    ids_en_respuesta = extraer_ids_de_lote(datos)

                    if ids_en_respuesta:
                        # Calculamos la diferencia: ¿Qué IDs de aquí NO hemos visto antes?
                        nuevos_ids = ids_en_respuesta - VIDEOS_CAPTURA_MEMORIA

                        if nuevos_ids:
                            # Botín nuevo detectado, Actualizamos el registro global
                            VIDEOS_CAPTURA_MEMORIA.update(nuevos_ids)

                            # Procedemos a guardar el archivo JSON
                            nombre_archivo = f"{config.PREFIX_ARCHIVOS_CAPTURA}{int(time.time() * 1000)}.json"
                            ruta_completa = os.path.join(
                                config.DIR_CAPTURAS, nombre_archivo
                            )

                            with open(ruta_completa, "w", encoding="utf-8") as f:
                                json.dump(
                                    {
                                        "__meta__": {
                                            "fuente_origen": config.fuente_descubrimiento()
                                        },
                                        "data": datos,
                                    },
                                    f,
                                    indent=4,
                                    ensure_ascii=False,
                                )

                            print(
                                f"\r{' ' * 110}\r🌟 [¡NUEVO LOTE!] Guardado en: {config.DIR_CAPTURAS}/{nombre_archivo} (Aporta {len(nuevos_ids)} videos nuevos)"
                            )
                        else:
                            # Si todos los IDs ya existían, el scroll repitió datos. Lo ignoramos en silencio.
                            pass

                except Exception:
                    pass
    except Exception:
        pass


def navegar_modo_tag_search(pagina):
    # ===================================================================
    # ESTRATEGIA DE CALENTAMIENTO (WARM-UP NAVIGATION)
    # Evita que el firewall (Slardar) detecte un salto frío a la API de búsqueda
    # ===================================================================
    tiempo_observacion = round(
        random.uniform(
            config.PAGE_ON_RELOAD_VIDEO_LIST_WAIT_TIME_MIN,
            config.PAGE_ON_RELOAD_VIDEO_LIST_WAIT_TIME_MAX,
        ),
        1,
    )

    pagina.goto(config.URL_PRINCIPAL_TIKTOK, timeout=60000)
    overlay.mostrar_toast(
        pagina,
        "🌡️ Calentando sesión",
        f"Portada de TikTok... observando por {tiempo_observacion}s para inicializar cookies.",
        tipo="alerta",
        duracion=max(5, int(tiempo_observacion) + 1),
    )
    utils.espera_dinamica(
        pagina,
        tiempo_observacion,
        f"🌐 Realizando salto de calentamiento a la portada para inicializar cookies, observando por {tiempo_observacion} segundos...",
    )
    # Vamos al objetivo (sea Tag o Search) PRIMERO
    print(f"🚀 Navegando a la URL objetivo: {config.URL_OBJETIVO}...")

    pagina.goto(config.URL_OBJETIVO, timeout=60000)

    if config.SCRAPPING_MODE == config.ScrappingMode.SEARCH:

        # Esperamos a que cargue la página general de resultados
        pagina.wait_for_load_state("networkidle", timeout=20000)
        pagina.wait_for_timeout(3000)

        try:
            # Hacemos clic en la pestaña "Vídeos" para limpiar los resultados
            print("📑 Cambiando a la pestaña exclusiva de 'Vídeos'...")
            tab_selector = "//div[@role='tablist']//a[contains(., 'Vídeos') or contains(., 'Videos')]"
            pagina.locator(tab_selector).first.click(
                timeout=5000
            )  # Le damos tiempo para buscar el botón; si ya estamos en video, seguirá de largo
            # Esperamos a que la cuadrícula de videos se renderice
            pagina.wait_for_timeout(4000)
            print("✅ ¡Página de búsqueda cargada y firmada exitosamente!")

        except Exception:
            # Si da error es porque la pestaña ya estaba seleccionada o cargada, lo ignoramos en silencio
            pass
    else:
        # --- MODO TAG: NAVEGACIÓN DIRECTA ESTÁNDAR ---
        print(f"🏷️ [Modo Tag] Navegando directamente a: {config.URL_OBJETIVO}...")

    # La navegación al objetivo (arriba) DESTRUYE cualquier toast del
    # calentamiento, porque recrea la página completa. Lo re-mostramos aquí
    # para que el operador siempre vea confirmación de que el radar quedó
    # activo en la página final.
    overlay.mostrar_toast(
        pagina,
        "🛰️ Radar activo en el objetivo",
        "Sesión calentada. Observando el feed...",
        tipo="ok",
        duracion=config.OVERLAY_DURACION_TOAST,
    )


def cerrar_pestanas_abiertas(contexto):
    """Cierra TODAS las pestañas abiertas del contexto (best-effort).

    Se usa al detener el script para que el perfil persistente no guarde
    pestañas abiertas que Edge restauraría al re-lanzar. Nunca lanza errores
    (el navegador puede ya estar muerto si se cerró con el botón X).
    """
    if contexto is None:
        return 0
    try:
        paginas = list(contexto.pages)
        for p in paginas:
            try:
                p.close()
            except Exception:
                pass
        return len(paginas)
    except Exception:
        return 0


def matar_msedge_de_nuestra_sesion():
    """Best-effort: mata procesos msedge cuyo perfil coincida con DIR_SESSION.

    Solo toca procesos cuyo command-line referencia nuestra carpeta de sesión,
    así que NO cierra otras ventanas de Edge que el usuario tenga abiertas.
    Se usa al apagar para liberar el candado del perfil y evitar huérfanos
    cuando el Ctrl+C dejó la conexión de Playwright en estado intermedio.
    """
    perfil = config.DIR_SESSION.replace("\\", "\\\\")
    consulta = (
        "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
        f"Where-Object {{ $_.CommandLine -match '{perfil}' }} | "
        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
    )
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", consulta],
            capture_output=True,
            text=True,
            timeout=8,
        )
    except Exception:
        pass


def correr_radar_en_hilo():
    """Ejecuta todo el radar (Playwright) en un hilo dedicado.

    Playwright en modo sync RETRASA el KeyboardInterrupt durante sus llamadas
    (goto, wait_for_timeout, evaluate...), por lo que un Ctrl+C podía dejar el
    proceso colgado hasta que la llamada en curso terminara. Al correr todo el
    motor en un hilo, el hilo principal se queda en un simple time.sleep donde
    el Ctrl+C se dispara al instante y termina el proceso sin esperar a nadie.
    """
    with sync_playwright() as p:
        try:
            print(
                f"Cargando Microsoft Edge con datos guardados en: {config.DIR_SESSION}"
            )

            contexto = p.chromium.launch_persistent_context(
                user_data_dir=config.DIR_SESSION,
                headless=False,
                channel="msedge",
                args=config.EDGE_ARGS_ADICIONALES
                + [
                    # LÍMITES DE ALMACENAMIENTO:
                    f"--disk-cache-size={config.CACHE_DISCO_MAX_BYTES}",  # Limita la caché general a máximo 100 MB
                    f"--media-cache-size={config.CACHE_MEDIA_MAX_BYTES}",  # Limita la caché de videos/audio a máximo 50 MB
                ],
                ignore_default_args=["--enable-automation", "--no-sandbox"],
                viewport=None,
                locale=config.EDGE_LOCALE,
                user_agent=config.USER_AGENT_COMUN,
                service_workers="block",
            )

            contexto.add_init_script("delete Navigator.prototype.webdriver;")
            overlay.instalar_overlay(contexto)
            contexto.on("response", analizar_trafico_red)

            # 🧹 Limpieza de pestañas heredadas: si la sesión anterior se cerró
            # con el botón X de Edge, el perfil persistente restaura sus pestañas.
            # Cerramos TODAS las heredadas y abrimos una única pestaña limpia.
            paginas_heredadas = list(contexto.pages)
            for p in paginas_heredadas:
                try:
                    p.close()
                except Exception:
                    pass
            if paginas_heredadas:
                print(
                    f"🧹 Cerradas {len(paginas_heredadas)} pestaña(s) de la sesión anterior."
                )
            pagina = contexto.new_page()

            # =================================================================
            # -----------------------------------------------------------------
            # 🛑 EL ESCUDO TÉRMICO: Bloquear imágenes y videos para no usar CPU
            # -----------------------------------------------------------------

            if config.BLOCK_MULTIMEDIA:

                def bloquear_multimedia(route):
                    # Ignoramos todo lo que sea un video, audio o imagen
                    if route.request.resource_type in config.RESOURCE_TYPES_A_BLOQUEAR:
                        route.abort()
                    else:
                        route.continue_()

                # Activamos el escudo en la página actual
                pagina.route("**/*", bloquear_multimedia)
            # ===================================================================

            print("\n" + "=" * 60)
            print(" ¡RADAR DE RED ACTIVO EN TIEMPO REAL!")
            print(
                f" Los archivos ahora se guardan ordenadamente en la carpeta '{config.DIR_CAPTURAS}'."
            )
            print(" Presiona CTRL + C aquí en la terminal para detener el proceso.")
            print("=" * 60 + "\n")

            if config.SCROLL_MODE == config.ScrollMode.MANUAL:
                tiempo_observacion = round(
                    random.uniform(
                        config.PAGE_ON_RELOAD_VIDEO_LIST_WAIT_TIME_MIN,
                        config.PAGE_ON_RELOAD_VIDEO_LIST_WAIT_TIME_MAX,
                    ),
                    1,
                )
                pagina.goto(config.URL_PRINCIPAL_TIKTOK, timeout=60000)
                overlay.mostrar_toast(
                    pagina,
                    "🌡️ Calentando sesión",
                    f"Portada de TikTok... observando por {tiempo_observacion}s.",
                    tipo="alerta",
                    duracion=max(5, int(tiempo_observacion) + 1),
                )
                utils.espera_dinamica(
                    pagina,
                    tiempo_observacion,
                    f"🌐 Realizando salto de calentamiento a la portada para inicializar cookies, observando por {tiempo_observacion} segundos...",
                )

                while True:
                    # Escaneamos la pantalla en tiempo real mientras se navega
                    cosechar_dom_en_pantalla(pagina)

                    # Esperamos 2 segundos entre escaneos para no saturar el procesador (CPU)
                    pagina.wait_for_timeout(2000)

            elif config.SCROLL_MODE == config.ScrollMode.AUTO_VIDEO_LIST:
                navegar_modo_tag_search(pagina)

                # --- LOOP DE SCROLL AUTOMÁTICO CON PERRO GUARDIÁN (WATCHDOG) ---
                print(
                    "[AUTO] Iniciando scroll automático con protección anti-estancamiento..."
                )

                # Contadores de estado para el Watchdog
                scrolls_sin_novedad = 0
                total_videos_anterior = len(VIDEOS_CAPTURA_MEMORIA)

                limite_dom_search = random.randint(
                    config.DOM_LIMIT_SEARCH_MIN, config.DOM_LIMIT_SEARCH_MAX
                )

                # Límite: Si hacemos por ejemplo 8 scrolls (aprox. 40 segs) sin recibir ni un video nuevo, recargamos.
                MAX_SCROLLS_ESTANCADO = config.MAX_SCROLLS_ESTANCADO

                while True:
                    # Ejecutamos el scroll humanizado (con una pequeña variación aleatoria de tiempo)
                    desplazamiento_humanizado = random.randint(
                        config.SCROLL_DESPLAZAMIENTO_MIN,
                        config.SCROLL_DESPLAZAMIENTO_MAX,
                    )
                    # Movemos el cursor al centro de la pantalla para hacer foco en la cuadrícula
                    pagina.mouse.move(500, 500)
                    # Giramos la rueda del ratón físicamente (Funciona en Tags, Búsquedas y Perfiles)
                    pagina.mouse.wheel(0, desplazamiento_humanizado)

                    cosechar_dom_en_pantalla(pagina)

                    # LIMPIEZA DE DOM PARA MODO SEARC: Evita que la acumulación masiva de videos congele la PC del usuario
                    if config.SCRAPPING_MODE == config.ScrappingMode.SEARCH:
                        # Contamos cuántas tarjetas de video están dibujadas actualmente en la pantalla
                        nodos_dom_actuales = pagina.evaluate(
                            "document.querySelectorAll('a[href*=\"/video/\"]').length"
                        )

                        if nodos_dom_actuales >= limite_dom_search:
                            print(
                                f"\n🧹 [LIMPIEZA DE DOM - SEARCH] Se acumularon {nodos_dom_actuales} videos en la pantalla."
                            )
                            print(
                                "🔄 Recargando la pestaña para vaciar la memoria RAM y mantener la fluidez visual..."
                            )
                            overlay.mostrar_toast(
                                pagina,
                                "🧹 Limpiando memoria RAM",
                                f"{nodos_dom_actuales} videos acumulados. Recargando pestaña...",
                                tipo="ok",
                            )

                            try:
                                # Reutilizamos tu método limpio: va a portada, asienta cookies y vuelve a la pestaña Vídeos
                                navegar_modo_tag_search(pagina)
                            except Exception as e_clean:
                                print(
                                    f"  ⚠️ Aviso durante la limpieza del DOM: {e_clean}"
                                )
                                pagina.goto(config.URL_OBJETIVO, timeout=60000)

                            # Reset completo de contadores para empezar el nuevo ciclo frescos
                            scrolls_sin_novedad = 0
                            total_videos_anterior = len(VIDEOS_CAPTURA_MEMORIA)
                            limite_dom_search = random.randint(
                                config.DOM_LIMIT_SEARCH_MIN,
                                config.DOM_LIMIT_SEARCH_MAX,
                            )
                            print(
                                f"✅ Pantalla ligera y libre de lag. Próxima limpieza en ~{limite_dom_search} videos.\n"
                            )
                            continue  # Saltamos al inicio del while para seguir bajando en la pantalla limpia

                    tiempo_espera_scroll = round(
                        random.uniform(
                            config.SCROLL_PAUSA_MIN, config.SCROLL_PAUSA_MAX
                        ),
                        1,
                    )
                    tiempo_espera_scroll_milis = int(tiempo_espera_scroll * 1000)
                    overlay.contador_badge(
                        pagina, "📜 Explorando el feed", tiempo_espera_scroll
                    )
                    pagina.wait_for_timeout(tiempo_espera_scroll_milis)

                    # Verificamos el radar de red: ¿Creció nuestro botín?
                    total_videos_actual = len(VIDEOS_CAPTURA_MEMORIA)

                    if total_videos_actual > total_videos_anterior:
                        # ¡Éxito! Llegaron videos nuevos. Reiniciamos la alarma.
                        scrolls_sin_novedad = 0
                        total_videos_anterior = total_videos_actual
                    else:
                        # No llegó nada nuevo en este intento
                        scrolls_sin_novedad += 1
                        print(
                            f"  ⚠️ [Watchdog] Scroll {scrolls_sin_novedad}/{MAX_SCROLLS_ESTANCADO} sin recibir datos nuevos de la API..."
                        )

                    # ¿Alcanzamos el límite de estancamiento?
                    if scrolls_sin_novedad >= MAX_SCROLLS_ESTANCADO:
                        print(
                            "\n🛑 [FEED ESTANCADO DETECTADO] TikTok dejó de enviar videos o el DOM se saturó."
                        )

                        # Pausa humanizada de cortesía (Simulando a un usuario que nota la página trabada)
                        tiempo_pausa_reload = round(
                            random.uniform(
                                config.SCROLLING_END_PAUSA_MIN,
                                config.SCROLLING_END_PAUSA_MAX,
                            ),
                            1,
                        )
                        overlay.mostrar_toast(
                            pagina,
                            "☕ Reanudando el feed",
                            f"Pausa de lectura antes de refrescar ({tiempo_pausa_reload}s)...",
                            tipo="alerta",
                            duracion=max(5, int(tiempo_pausa_reload) + 1),
                        )
                        utils.espera_dinamica(
                            pagina,
                            tiempo_pausa_reload,
                            f"☕ Simulando distracción humana antes de refrescar ({tiempo_pausa_reload}s)...",
                        )

                        print(
                            "🔄 Recargando la página para limpiar memoria y solicitar un feed fresco..."
                        )
                        try:
                            # Recargamos y esperamos a que la red se estabilice de nuevo
                            pagina.reload(timeout=60000)
                            pagina.wait_for_load_state("networkidle", timeout=20000)

                            # Simula al humano mirando fijamente el contenido nuevo en pantalla
                            tiempo_observacion = round(
                                random.uniform(
                                    config.PAGE_ON_RELOAD_VIDEO_LIST_WAIT_TIME_MIN,
                                    config.PAGE_ON_RELOAD_VIDEO_LIST_WAIT_TIME_MAX,
                                ),
                                1,
                            )
                            overlay.mostrar_toast(
                                pagina,
                                "✅ Contenido fresco cargado",
                                f"Observando el nuevo feed por {tiempo_observacion}s...",
                                tipo="ok",
                                duracion=max(5, int(tiempo_observacion) + 1),
                            )
                            utils.espera_dinamica(
                                pagina,
                                tiempo_observacion,
                                f"👀 Usuario observando nuevo contenido por {tiempo_observacion} segundos...",
                            )

                        except Exception as e_reload:
                            print(
                                f"  ⚠️ Aviso durante la recarga (la red puede ser lenta): {e_reload}"
                            )
                            # Si falla el reload suave, forzamos un goto directo a la URL
                            pagina.goto(config.URL_OBJETIVO, timeout=60000)

                        # Reset completo de los contadores del Watchdog
                        scrolls_sin_novedad = 0
                        total_videos_anterior = len(VIDEOS_CAPTURA_MEMORIA)
                        print(
                            "✅ Página recargada exitosamente. Reanudando el radar de red...\n"
                        )

            elif config.SCROLL_MODE == config.ScrollMode.AUTO_VIDEO_INDIVIDUAL:
                tiempo_observacion = round(
                    random.uniform(
                        config.PAGE_ON_RELOAD_VIDEO_LIST_WAIT_TIME_MIN,
                        config.PAGE_ON_RELOAD_VIDEO_LIST_WAIT_TIME_MAX,
                    ),
                    1,
                )
                pagina.goto(config.URL_PRINCIPAL_TIKTOK, timeout=60000)

                overlay.mostrar_toast(
                    pagina,
                    "🌡️ Calentando sesión",
                    f"Portada de TikTok... observando por {tiempo_observacion}s.",
                    tipo="alerta",
                    duracion=max(5, int(tiempo_observacion) + 1),
                )
                utils.espera_dinamica(
                    pagina,
                    tiempo_observacion,
                    f"🌐 Realizando salto de calentamiento a la portada para inicializar cookies, observando por {tiempo_observacion} segundos...",
                )

                # --- LOOP DE SCROLL AUTOMÁTICO HUMANIZADO PARA VIDEOS INDIVIDUALES ---
                print(
                    "[AUTO] Iniciando consumo humanizado de videos con protección de RAM..."
                )

                # Contadores para el control de sesión y limpieza de DOM
                videos_vistos_sesion = 0
                # Recargar tras ver entre 'x'cantidad de videos
                limite_para_recargar = random.randint(
                    config.PAGE_VIDEO_LIMIT_TO_RELOAD_MIN,
                    config.PAGE_VIDEO_LIMIT_TO_RELOAD_MAX,
                )

                while True:
                    # Simula presionar "Flecha Abajo" para pasar al siguiente video
                    pagina.keyboard.press("ArrowDown")
                    videos_vistos_sesion += 1

                    cosechar_dom_en_pantalla(pagina)

                    # Curva de Retención Humana (Simulando cuánto tiempo te quedas viendo el clip)
                    probabilidad = (
                        random.random()
                    )  # Genera un número decimal entre 0.0 y 1.0

                    if probabilidad < 0.25:
                        # 25% de las veces: Video aburrido, lo saltas rápido
                        tiempo_espera = round(
                            random.uniform(
                                config.RETENCION_BAJA_MIN, config.RETENCION_BAJA_MAX
                            ),
                            1,
                        )
                        tipo_vista = "⏭️ [Skip rápido]   "
                    elif probabilidad < 0.80:
                        # 55% de las veces: Consumo normal del feed
                        tiempo_espera = round(
                            random.uniform(
                                config.RETENCION_NORMAL_MIN, config.RETENCION_NORMAL_MAX
                            ),
                            1,
                        )
                        tipo_vista = "👀 [Consumo normal]"
                    else:
                        # 20% de las veces: Video interesante, te quedas más tiempo
                        tiempo_espera = round(
                            random.uniform(
                                config.RETENCION_ALTA_MIN, config.RETENCION_ALTA_MAX
                            ),
                            1,
                        )
                        tipo_vista = "⭐ [Alta retención]"

                    overlay.contador_badge(
                        pagina,
                        f"📺 Video {videos_vistos_sesion}/{limite_para_recargar} · {tipo_vista.strip()}",
                        tiempo_espera,
                    )
                    utils.espera_dinamica(
                        pagina,
                        tiempo_espera,
                        f"  📺 Video #{videos_vistos_sesion:02d}/{limite_para_recargar} | {tipo_vista} -> Esperando {tiempo_espera}s...",
                    )
                    # ¿Alcanzamos el límite higiénico para liberar memoria RAM?
                    if videos_vistos_sesion >= limite_para_recargar:
                        print(
                            f"\n🧹 [LIMPIEZA DE DOM] Se vieron {videos_vistos_sesion} videos continuos. La memoria RAM empieza a saturarse."
                        )

                        # Pausa previa a la recarga (Simulando distracción humana o lectura de comentarios)
                        pausa_recarga = round(
                            random.uniform(
                                config.PAGE_TIME_TO_RELOAD_MIN,
                                config.PAGE_TIME_TO_RELOAD_MAX,
                            ),
                            1,
                        )
                        overlay.mostrar_toast(
                            pagina,
                            "🧹 Liberando memoria",
                            f"Refrescando pestaña para destruir reproductores acumulados ({pausa_recarga}s)...",
                            tipo="alerta",
                            duracion=max(5, int(pausa_recarga) + 1),
                        )
                        utils.espera_dinamica(
                            pagina,
                            pausa_recarga,
                            f"☕ Simulando distracción antes de refrescar el feed ({pausa_recarga} segundos)...",
                        )
                        print(
                            "🔄 Refrescando pestaña para destruir reproductores de video acumulados en RAM..."
                        )
                        try:
                            pagina.reload(timeout=60000)
                            pagina.wait_for_load_state("networkidle", timeout=20000)

                            # Simula al humano mirando fijamente el contenido nuevo en pantalla
                            tiempo_observacion = round(
                                random.uniform(
                                    config.PAGE_ON_RELOAD_VIDEO_INDIVIDUAL_WAIT_TIME_MIN,
                                    config.PAGE_ON_RELOAD_VIDEO_INDIVIDUAL_WAIT_TIME_MAX,
                                ),
                                1,
                            )
                            overlay.mostrar_toast(
                                pagina,
                                "✅ Contenido fresco cargado",
                                f"Observando el nuevo feed por {tiempo_observacion}s...",
                                tipo="ok",
                                duracion=max(5, int(tiempo_observacion) + 1),
                            )
                            utils.espera_dinamica(
                                pagina,
                                tiempo_observacion,
                                f"👀 Usuario observando nuevo contenido por {tiempo_observacion} segundos...",
                            )
                        except Exception as e_reload:
                            print(f"  ⚠️ Aviso en reload (red lenta): {e_reload}")
                            # Si falla el reload, forzamos navegación directa a la URL objetivo
                            pagina.goto(config.URL_OBJETIVO, timeout=60000)

                        # Reinicio completo del ciclo
                        videos_vistos_sesion = 0
                        limite_para_recargar = random.randint(
                            config.PAGE_VIDEO_LIMIT_TO_RELOAD_MIN,
                            config.PAGE_VIDEO_LIMIT_TO_RELOAD_MAX,
                        )
                        print(
                            f"✅ Memoria liberada. Próxima recarga programada en {limite_para_recargar} videos.\n"
                        )

        except Exception as e:
            print(f"\n[ERROR] Ocurrió un fallo general: {e}")
        finally:
            if "contexto" in locals():
                print("Limpiando procesos y cerrando navegador...")
                # Watchdog: si el navegador se cerró con la X (o murió), los
                # calls de Playwright pueden bloquearse para siempre. Este hilo
                # fuerza la salida a los pocos segundos (evita colgado y CPU).
                def _salida_forzada():
                    time.sleep(6)
                    os._exit(0)

                threading.Thread(target=_salida_forzada, daemon=True).start()
                # 1ª seguridad: cerramos explícitamente todas las pestañas para
                # que el perfil no guarde estado que Edge restauraría después.
                cerradas = cerrar_pestanas_abiertas(contexto)
                if cerradas:
                    print(f"  🧹 Cerradas {cerradas} pestaña(s) antes de apagar.")
                try:
                    # Le damos 2 segundos al sistema para estabilizar la red antes de cortar
                    time.sleep(2)
                    contexto.close()
                except Exception:
                    # Si el navegador ya se cerró a la fuerza por el Ctrl+C, ignoramos el error
                    pass


def iniciar_recoleccion_persistente():
    print("Iniciando navegador con Perfil Persistente... 🥷")

    hilo_radar = threading.Thread(target=correr_radar_en_hilo, daemon=True)
    hilo_radar.start()

    try:
        # El hilo principal solo espera. Mientras tanto un Ctrl+C cae en este
        # time.sleep y se dispara al INSTANTE (a diferencia de dentro de
        # Playwright, que retrasaba la interrupción).
        while hilo_radar.is_alive():
            time.sleep(0.5)
    except KeyboardInterrupt:
        print(
            "\nDeteniendo el radar de forma segura por el usuario...",
            flush=True,
        )
        print(
            "Apagando el motor sin esperar a Playwright para evitar bloqueos de CPU...",
            flush=True,
        )
        # Matamos cualquier msedge de nuestra sesión para liberar el candado del
        # perfil y evitar huérfanos; luego terminamos el proceso al instante.
        # NO se toca Playwright desde aquí: el hilo muere con el proceso.
        matar_msedge_de_nuestra_sesion()
        os._exit(0)


if __name__ == "__main__":
    iniciar_recoleccion_persistente()
