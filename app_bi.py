"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: app_bi.py
ORDEN DE EJECUCIÓN: Interfaz Gráfica (Fase 4)

DESCRIPCIÓN:
    Panel de Control y BI Conversacional web construido con Streamlit.
    Implementa el modelo reactivo con memoria de sesión (session_state)
    para mantener el historial del chat y preparar la inyección de SQL e IA.
=============================================================================
"""

import streamlit as st
import time

# 1. CONFIGURACIÓN DE LA PÁGINA (Debe ser siempre la primera línea de Streamlit)
st.set_page_config(
    page_title="TikTok BI Conversacional",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 2. INICIALIZACIÓN DE MEMORIA (El Estado de Sesión)
# Si es la primera vez que se abre la página, creamos una lista vacía para el chat
if "historial_mensajes" not in st.session_state:
    st.session_state.historial_mensajes = [
        {
            "rol": "ia",
            "contenido": "¡Hola! Soy tu cerebro analítico de TikTok. Pídeme tablas, métricas o exploremos conceptos semánticos en tus videos.",
        }
    ]

# 3. INTERFAZ: BARRA LATERAL (Sidebar para controles futuros)
with st.sidebar:
    st.title("⚙️ Panel de Control")
    st.caption("Motor: MariaDB + Whisper + Embeddings")
    st.divider()

    if st.button("🗑️ Limpiar Historial de Chat", use_container_width=True):
        st.session_state.historial_mensajes = []
        st.rerun()  # Fuerza a la página a recargarse limpia

# 4. INTERFAZ: CABECERA PRINCIPAL
st.title("📊 Cerebro Gráfico: TikTok Analytics BI")
st.markdown("---")

# 5. RENDERIZAR EL HISTORIAL DEL CHAT EN PANTALLA
# Recorremos la memoria y dibujamos cada mensaje con su icono correspondiente
for mensaje in st.session_state.historial_mensajes:
    avatar = "🧑‍💻" if mensaje["rol"] == "usuario" else "🤖"
    with st.chat_message(mensaje["rol"], avatar=avatar):
        st.markdown(mensaje["contenido"])

# 6. ENTRADA DE USUARIO (La barra de búsqueda libre que pediste)
pregunta_usuario = st.chat_input(
    "Ej: Dame los videos que tienen menos visualizaciones al séptimo día..."
)

# Si el usuario escribió algo y presionó Enter:
if pregunta_usuario:
    # A) Mostrar la pregunta del usuario en pantalla de inmediato
    with st.chat_message("usuario", avatar="🧑‍💻"):
        st.markdown(pregunta_usuario)

    # B) Guardar la pregunta en la memoria persistente
    st.session_state.historial_mensajes.append(
        {"rol": "usuario", "contenido": pregunta_usuario}
    )

    # C) Simular el tiempo de pensamiento y respuesta de la IA (Temporal para prueba)
    with st.chat_message("ia", avatar="🤖"):
        with st.spinner("🧠 Razonando consulta y analizando MariaDB..."):
            time.sleep(1.5)  # Simulación de espera

            # Aquí conectaremos en la Fase 5 la traducción de Texto a SQL y los Gráficos
            respuesta_simulada = f"**[Simulación de IA]:** He recibido tu petición: *'{pregunta_usuario}'*. En el siguiente paso aquí aparecerán tus tablas de MariaDB y los gráficos dinámicos en tiempo real."
            st.markdown(respuesta_simulada)

            # Ejemplo de cómo se dibuja una tabla nativa en Streamlit con una orden:
            st.info("💡 Así de sencillo se renderizarán tus datos en pantalla:")
            st.json(
                {
                    "Video_ID": "7636257431659564296",
                    "Estado": "ACTIVO",
                    "Similitud_Semántica": "98.4%",
                }
            )

    # D) Guardar la respuesta de la IA en la memoria
    st.session_state.historial_mensajes.append(
        {"rol": "ia", "contenido": respuesta_simulada}
    )
