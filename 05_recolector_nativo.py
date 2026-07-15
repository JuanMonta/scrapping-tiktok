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

import os
import json
import time
import random
from playwright.sync_api import sync_playwright
import config

# Configuración de rutas
# Aseguramos la creación de carpetas utilizando las rutas centralizadas
os.makedirs(config.DIR_CAPTURAS, exist_ok=True)
os.makedirs(config.DIR_SESSION, exist_ok=True)


# CONJUNTO GLOBAL PARA EVITAR DUPLICADOS EN LA SESIÓN ACTUAL
VIDEOS_CAPTURA_MEMORIA = set()


def extraer_ids_de_lote(nodo):
    # Busca de forma recursiva todos los IDs de videos dentro del JSON interceptado.
    ids = set()
    if isinstance(nodo, dict):
        for k, v in nodo.items():
            if k in config.LLAVES_LISTAS_TIKTOK and isinstance(v, list):
                for item in v:
                    if isinstance(item, dict):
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
                            # ¡Botín nuevo detectado! Actualizamos el registro global
                            VIDEOS_CAPTURA_MEMORIA.update(nuevos_ids)

                            # Procedemos a guardar el archivo JSON
                            nombre_archivo = f"{config.PREFIX_ARCHIVOS_CAPTURA}{int(time.time() * 1000)}.json"
                            ruta_completa = os.path.join(
                                config.DIR_CAPTURAS, nombre_archivo
                            )

                            with open(ruta_completa, "w", encoding="utf-8") as f:
                                json.dump(datos, f, indent=4, ensure_ascii=False)

                            print(
                                f"🌟 [¡NUEVO LOTE!] Guardado en: {config.DIR_CAPTURAS}/{nombre_archivo} (Aporta {len(nuevos_ids)} videos nuevos)"
                            )
                        else:
                            # Si todos los IDs ya existían, el scroll repitió datos. Lo ignoramos en silencio.
                            pass

                except Exception:
                    pass
    except Exception:
        pass


def iniciar_recoleccion_persistente():
    print("Iniciando navegador con Perfil Persistente... 🥷")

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
            contexto.on("response", analizar_trafico_red)

            pagina = contexto.pages[0] if contexto.pages else contexto.new_page()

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

            url_objetivo = config.URL_OBJETIVO_TAG
            print(f"Navegando a: {url_objetivo}...")
            pagina.goto(url_objetivo, timeout=60000)

            print("\n" + "=" * 60)
            print(" ¡RADAR DE RED ACTIVO EN TIEMPO REAL!")
            print(
                f" Los archivos ahora se guardan ordenadamente en la carpeta '{config.DIR_CAPTURAS}'."
            )
            print(" Presiona CTRL + C aquí en la terminal para detener el proceso.")
            print("=" * 60 + "\n")

            if config.SCROLL_MODE == config.ScrollMode.MANUAL:
                # Mantener para usar scroll manual en la ventana de edge
                while True:
                    pagina.wait_for_timeout(500)

            elif config.SCROLL_MODE == config.ScrollMode.AUTO_VIDEO_LIST:
                # --- LOOP DE SCROLL AUTOMÁTICO CON PERRO GUARDIÁN (WATCHDOG) ---
                print(
                    "[AUTO] Iniciando scroll automático con protección anti-estancamiento..."
                )

                # Contadores de estado para el Watchdog
                scrolls_sin_novedad = 0
                total_videos_anterior = len(VIDEOS_CAPTURA_MEMORIA)

                # Límite: Si hacemos 8 scrolls (aprox. 40 segs) sin recibir ni un video nuevo, recargamos.
                MAX_SCROLLS_ESTANCADO = config.MAX_SCROLLS_ESTANCADO

                while True:
                    # Ejecutamos el scroll humanizado (con una pequeña variación aleatoria de tiempo)
                    desplazamiento_humanizado = random.randint(
                        config.SCROLL_DESPLAZAMIENTO_MIN,
                        config.SCROLL_DESPLAZAMIENTO_MAX,
                    )
                    # pagina.mouse.wheel(0, desplazamiento_humanizado)
                    pagina.evaluate(f"window.scrollBy(0, {desplazamiento_humanizado});")
                    tiempo_espera_scroll = round(
                        random.uniform(
                            config.SCROLL_PAUSA_MIN, config.SCROLL_PAUSA_MAX
                        ),
                        1,
                    )
                    tiempo_espera_scroll_milis = int(tiempo_espera_scroll * 1000)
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
                        print(
                            f"☕ Simulando distracción humana antes de refrescar ({tiempo_pausa_reload}s)..."
                        )
                        pagina.wait_for_timeout(int(tiempo_pausa_reload * 1000))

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
                            tiempo_observacion_milis = int(tiempo_observacion * 1000)
                            print(
                                f"👀 Usuario observando nuevo contenido por {tiempo_observacion} segundos..."
                            )
                            pagina.wait_for_timeout(tiempo_observacion_milis)

                        except Exception as e_reload:
                            print(
                                f"  ⚠️ Aviso durante la recarga (la red puede ser lenta): {e_reload}"
                            )
                            # Si falla el reload suave, forzamos un goto directo a la URL
                            pagina.goto(config.URL_OBJETIVO_TAG, timeout=60000)

                        # Reset completo de los contadores del Watchdog
                        scrolls_sin_novedad = 0
                        total_videos_anterior = len(VIDEOS_CAPTURA_MEMORIA)
                        print(
                            "✅ Página recargada exitosamente. Reanudando el radar de red...\n"
                        )

            elif config.SCROLL_MODE == config.ScrollMode.AUTO_VIDEO_INDIVIDUAL:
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

                    print(
                        f"  📺 Video #{videos_vistos_sesion:02d}/{limite_para_recargar} | {tipo_vista} -> Esperando {tiempo_espera}s..."
                    )

                    # Convertimos a milisegundos para Playwright
                    pagina.wait_for_timeout(int(tiempo_espera * 1000))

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
                        print(
                            f"☕ Simulando distracción antes de refrescar el feed ({pausa_recarga} segundos)..."
                        )
                        pagina.wait_for_timeout(int(pausa_recarga * 1000))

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
                            tiempo_observacion_milis = int(tiempo_observacion * 1000)
                            print(
                                f"👀 Usuario observando nuevo contenido por {tiempo_observacion} segundos..."
                            )
                            pagina.wait_for_timeout(tiempo_observacion_milis)

                        except Exception as e_reload:
                            print(f"  ⚠️ Aviso en reload (red lenta): {e_reload}")
                            # Si falla el reload, forzamos navegación directa a la URL objetivo
                            pagina.goto(config.URL_OBJETIVO_TAG, timeout=60000)

                        # Reinicio completo del ciclo
                        videos_vistos_sesion = 0
                        limite_para_recargar = random.randint(
                            config.PAGE_VIDEO_LIMIT_TO_RELOAD_MIN,
                            config.PAGE_VIDEO_LIMIT_TO_RELOAD_MAX,
                        )
                        print(
                            f"✅ Memoria liberada. Próxima recarga programada en {limite_para_recargar} videos.\n"
                        )

        except KeyboardInterrupt:
            print("\nDeteniendo el radar de forma segura por el usuario...")
            print(
                "Apagando el motor sin esperar a Playwright para evitar bloqueos de CPU..."
            )
            # Usamos os._exit(0) para matar el proceso de Python instantáneamente.
            # Esto evita el bucle infinito y mantiene tu procesador a 48 grados.
            os._exit(0)
        except Exception as e:
            print(f"\n[ERROR] Ocurrió un fallo general: {e}")
        finally:
            if "contexto" in locals():
                print("Limpiando procesos y cerrando navegador...")
                try:
                    # Le damos 2 segundos al sistema para estabilizar la red antes de cortar
                    time.sleep(2)
                    contexto.close()
                except Exception:
                    # Si el navegador ya se cerró a la fuerza por el Ctrl+C, ignoramos el error
                    pass


if __name__ == "__main__":
    iniciar_recoleccion_persistente()
