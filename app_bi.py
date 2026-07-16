"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: app_bi.py
ORDEN DE EJECUCIÓN: Interfaz Gráfica
 Modos de operación:
1.-(Semántica matemática con Embeddings)
2.-(Impulsado por IA + Memoria)

DESCRIPCIÓN:
    BI Conversacional Generativo con persistencia de historial en JSON
    y sanitización automática de tipos de datos para gráficos Plotly.
=============================================================================
"""

import json
import os
import streamlit as st
import pandas as pd
import plotly.express as px
import config

if config.USE_IA:
    import f14_cerebro_llm as cerebro  # Gráficos usando conexcion con IA
else:
    import f13_cerebro_bi as cerebro  # Gráficos sin usar IA


# =============================================================================
# GESTIÓN DE MEMORIA EN DISCO (Respaldo en carpeta 'memoria/')
# =============================================================================
CARPETA_MEMORIA = "memoria"
ARCHIVO_HISTORIAL = os.path.join(CARPETA_MEMORIA, "historial_chat.json")
os.makedirs(CARPETA_MEMORIA, exist_ok=True)


def guardar_historial_en_disco(historial):
    """Guarda el historial en un archivo JSON para respaldo persistente"""
    historial_serializable = []
    for msg in historial:
        item = {
            "rol": msg["rol"],
            "explicacion": msg["explicacion"],
            "grafico": msg["grafico"],
        }
        # Si hay un DataFrame, lo guardamos como JSON dentro del respaldo
        if msg.get("data") is not None and not msg["data"].empty:
            item["data_json"] = msg["data"].to_json(orient="records")
        else:
            item["data_json"] = None
        historial_serializable.append(item)

    with open(ARCHIVO_HISTORIAL, "w", encoding="utf-8") as f:
        json.dump(historial_serializable, f, ensure_ascii=False, indent=2)


def cargar_historial_de_disco():
    """Recupera el historial si existe el archivo de respaldo"""
    if not os.path.exists(ARCHIVO_HISTORIAL):
        return None
    try:
        with open(ARCHIVO_HISTORIAL, "r", encoding="utf-8") as f:
            datos = json.load(f)
        historial = []
        for item in datos:
            df = pd.read_json(item["data_json"]) if item["data_json"] else None
            historial.append(
                {
                    "rol": item["rol"],
                    "explicacion": item["explicacion"],
                    "data": df,
                    "grafico": item["grafico"],
                }
            )
        return historial
    except Exception:
        return None


# =============================================================================
# CONFIGURACIÓN DE PÁGINA E INICIALIZACIÓN DE MEMORIA
# =============================================================================
st.set_page_config(page_title="TikTok BI Conversacional", page_icon="🧠", layout="wide")

if "historial_mensajes" not in st.session_state:
    historial_cargado = cargar_historial_de_disco()
    if historial_cargado:
        st.session_state.historial_mensajes = historial_cargado
    else:
        st.session_state.historial_mensajes = [
            {
                "rol": "ia",
                "explicacion": "¡Hola! Soy tu cerebro analítico impulsado por **Qwen 2.5 Coder**. Tengo **memoria persistente en disco** y aprendo de tu estilo. \n\n Puedo redactar SQL en tiempo real y diseñar el gráfico que me pidas.\n\n* 🥧 *'Hazme un gráfico de pastel con los 5 videos que tienen más likes'*\n* 📈 *'Grafica en una línea cómo han variado las vistas según la fecha de publicación'*\n* 🧠 *'¿En qué videos se habló de motherboards? Dame solo 3'*",
                "data": None,
                "grafico": "ninguno",
            }
        ]

with st.sidebar:
    st.title("⚙️ Panel de Control")
    st.caption(f"Cerebro: {cerebro.config.MODELO_LLM}")
    st.divider()

    # Botón para crear/editar tu perfil de estilo para la IA
    st.subheader("🧠 Aprendizaje de la IA")
    archivo_perfil = os.path.join(CARPETA_MEMORIA, "perfil_usuario.txt")
    perfil_actual = ""
    if os.path.exists(archivo_perfil):
        with open(archivo_perfil, "r", encoding="utf-8") as f:
            perfil_actual = f.read()

    nuevo_perfil = st.text_area(
        "¿Cómo quieres que te responda la IA?",
        value=perfil_actual,
        placeholder="Ej: Háblame en español, sé conciso y usa siempre gráficos de barras para vistas.",
        height=120,
    )
    if st.button("💾 Guardar Estilo de IA", use_container_width=True):
        with open(archivo_perfil, "w", encoding="utf-8") as f:
            f.write(nuevo_perfil)
        st.success("¡Perfil guardado! Qwen leerá esto en cada consulta.")

    st.divider()
    if st.button("🗑️ Limpiar Historial", use_container_width=True):
        st.session_state.historial_mensajes = []
        if os.path.exists(ARCHIVO_HISTORIAL):
            os.remove(ARCHIVO_HISTORIAL)
        st.rerun()

st.title("📊 Cerebro Gráfico: TikTok Analytics BI")
st.markdown("---")


# =============================================================================
# MOTOR DE RENDERIZADO VISUAL (Sanitizado para Plotly)
# =============================================================================
def renderizar_respuesta_ia(explicacion, df, tipo_grafico):
    st.markdown(explicacion)

    if df is not None:
        if df.empty:
            st.warning(
                "⚠️ La consulta se completó, pero la base de datos no arrojó ningún"
                " resultado para esos filtros exactos."
            )
        else:
            st.dataframe(df, use_container_width=True, hide_index=True)

            columnas = df.columns.tolist()
            col_etiqueta = columnas[0]
            col_valor = columnas[1] if len(columnas) > 1 else columnas[0]

            # BLINDAJE: Forzamos conversión numérica para la columna de valor
            try:
                df[col_valor] = pd.to_numeric(df[col_valor], errors="coerce")
            except Exception:
                pass

            # Hexadecimales de colores para gráficos de Plotly
            paleta_discreta = [
                "#00F2FE",
                "#4FACFE",
                "#00C6FF",
                "#0072FF",
                "#00E1FD",
                "#26D0CE",
                "#0A4D68",
                "#088395",
            ]
            gradiente_continuo = ["#0A4D68", "#088395", "#00C6FF", "#00F2FE"]

            try:
                if tipo_grafico == "barras":
                    orientacion = (
                        "h"
                        if df[col_etiqueta].astype(str).str.len().max() > 25
                        else "v"
                    )
                    if orientacion == "h":
                        fig = px.bar(
                            df,
                            x=col_valor,
                            y=col_etiqueta,
                            color=col_valor,
                            orientation="h",
                            color_continuous_scale=gradiente_continuo,
                        )
                    else:
                        fig = px.bar(
                            df,
                            x=col_etiqueta,
                            y=col_valor,
                            color=col_valor,
                            color_continuous_scale=gradiente_continuo,
                        )
                    fig.update_layout(
                        template="plotly_dark",
                        margin=dict(l=20, r=20, t=30, b=20),
                    )
                    st.plotly_chart(fig, use_container_width=True)

                elif tipo_grafico == "pastel":
                    fig = px.pie(
                        df,
                        names=col_etiqueta,
                        values=col_valor,
                        hole=0.3,
                        color_discrete_sequence=paleta_discreta,
                    )
                    fig.update_layout(
                        template="plotly_dark",
                        margin=dict(l=20, r=20, t=30, b=20),
                    )
                    st.plotly_chart(fig, use_container_width=True)

                elif tipo_grafico == "linea":
                    fig = px.line(
                        df,
                        x=col_etiqueta,
                        y=col_valor,
                        markers=True,
                        line_shape="spline",
                    )
                    fig.update_traces(line=dict(color="#00F2FE", width=3))
                    fig.update_layout(
                        template="plotly_dark",
                        margin=dict(l=20, r=20, t=30, b=20),
                    )
                    st.plotly_chart(fig, use_container_width=True)

                elif tipo_grafico == "dispersion":
                    fig = px.scatter(
                        df,
                        x=col_etiqueta,
                        y=col_valor,
                        size=col_valor,
                        color=col_valor,
                        color_continuous_scale=gradiente_continuo,
                    )
                    fig.update_layout(
                        template="plotly_dark",
                        margin=dict(l=20, r=20, t=30, b=20),
                    )
                    st.plotly_chart(fig, use_container_width=True)

                elif tipo_grafico == "histograma":

                    fig = px.histogram(
                        df,
                        x=col_etiqueta,
                        y=col_valor,
                        color_discrete_sequence=["#00F2FE"],
                    )
                    fig.update_layout(
                        template="plotly_dark",
                        margin=dict(l=20, r=20, t=30, b=20),
                    )
                    st.plotly_chart(fig, use_container_width=True)

            except Exception as e:
                st.caption(
                    f"⚠️ No se pudo renderizar el gráfico '{tipo_grafico}'"
                    f" (Asegúrate de extraer una columna numérica). Detalle: {e}"
                )


# RENDERIZAR HISTORIAL
for mensaje in st.session_state.historial_mensajes:
    avatar = "🧑‍💻" if mensaje["rol"] == "usuario" else "🤖"
    with st.chat_message(mensaje["rol"], avatar=avatar):
        if mensaje["rol"] == "usuario":
            st.markdown(mensaje.get("explicacion", mensaje.get("contenido", "")))
        else:
            renderizar_respuesta_ia(
                mensaje["explicacion"], mensaje["data"], mensaje["grafico"]
            )

# ENTRADA DEL USUARIO
pregunta = st.chat_input("Escribe tu orden para Qwen 2.5 Coder...")

if pregunta:
    with st.chat_message("usuario", avatar="🧑‍💻"):
        st.markdown(pregunta)
    st.session_state.historial_mensajes.append(
        {"rol": "usuario", "explicacion": pregunta, "data": None, "grafico": "ninguno"}
    )
    guardar_historial_en_disco(
        st.session_state.historial_mensajes
    )  # Guardamos el chat al disco

    with st.chat_message("ia", avatar="🤖"):
        with st.spinner("🧠 Qwen 2.5 razonando con memoria de usuario..."):
            resultado = cerebro.razonar_y_ejecutar(pregunta)
            renderizar_respuesta_ia(
                resultado["explicacion"], resultado["data"], resultado["tipo_grafico"]
            )

            st.session_state.historial_mensajes.append(
                {
                    "rol": "ia",
                    "explicacion": resultado["explicacion"],
                    "data": resultado["data"],
                    "grafico": resultado["tipo_grafico"],
                }
            )
            guardar_historial_en_disco(
                st.session_state.historial_mensajes
            )  # Guardamos respuesta al disco
