"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: app_bi.py
ORDEN DE EJECUCIÓN: Interfaz Gráfica (Impulsado por Qwen 2.5)

DESCRIPCIÓN:
    BI Conversacional Generativo. Utiliza Qwen 2.5 Coder y Plotly Express
    para generar consultas SQL dinámicas y renderizar gráficos a medida.
=============================================================================
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import f14_cerebro_llm as cerebro

st.set_page_config(page_title="TikTok BI Conversacional", page_icon="🧠", layout="wide")

if "historial_mensajes" not in st.session_state:
    st.session_state.historial_mensajes = [
        {
            "rol": "ia",
            "explicacion": "¡Hola! Soy tu cerebro analítico impulsado por **Qwen 2.5 Coder**. Ahora puedo redactar SQL en tiempo real y diseñar el gráfico que me pidas.\n\n* 🥧 *'Hazme un gráfico de pastel con los 5 videos que tienen más likes'*\n* 📈 *'Grafica en una línea cómo han variado las vistas según la fecha de publicación'*\n* 🧠 *'¿En qué videos hablo de motherboards? Dame solo 3'*",
            "data": None,
            "grafico": "ninguno",
        }
    ]

with st.sidebar:
    st.title("⚙️ Panel de Control")
    st.caption(f"Cerebro: {cerebro.config.MODELO_LLM}")
    st.divider()
    if st.button("🗑️ Limpiar Historial", use_container_width=True):
        st.session_state.historial_mensajes = []
        st.rerun()

st.title("📊 Cerebro Gráfico: TikTok Analytics BI")
st.markdown("---")


# =============================================================================
# MOTOR DE RENDERIZADO VISUAL (Dibuja tablas y gráficos según la decisión de la IA)
# CON ALERTA DE TABLAS VACÍAS
# =============================================================================
def renderizar_respuesta_ia(explicacion, df, tipo_grafico):
    st.markdown(explicacion)

    if df is not None:
        # Si la tabla está vacía, avisamos al usuario al instante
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

            try:
                if tipo_grafico == "barras":
                    fig = px.bar(
                        df,
                        x=col_etiqueta,
                        y=col_valor,
                        color=col_valor,
                        color_continuous_scale="cyan",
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
                        color_discrete_sequence=px.colors.sequential.Cyan,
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
            except Exception:
                st.caption(
                    f"⚠️ No se pudo renderizar el gráfico en formato"
                    f" '{tipo_grafico}' con las columnas extraídas."
                )


# RENDERIZAR HISTORIAL DESDE MEMORIA RAM
for mensaje in st.session_state.historial_mensajes:
    avatar = "🧑‍💻" if mensaje["rol"] == "usuario" else "🤖"
    with st.chat_message(mensaje["rol"], avatar=avatar):
        if mensaje["rol"] == "usuario":
            st.markdown(mensaje["contenido"])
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
        {"rol": "usuario", "contenido": pregunta}
    )

    with st.chat_message("ia", avatar="🤖"):
        with st.spinner("🧠 Qwen 2.5 escribiendo SQL y diseñando gráfico..."):

            # Llamamos al cerebro generativo local
            resultado = cerebro.razonar_y_ejecutar(pregunta)

            # Renderizamos la respuesta en vivo
            renderizar_respuesta_ia(
                resultado["explicacion"], resultado["data"], resultado["tipo_grafico"]
            )

            # Guardamos el objeto intacto en la memoria de sesión
            st.session_state.historial_mensajes.append(
                {
                    "rol": "ia",
                    "explicacion": resultado["explicacion"],
                    "data": resultado["data"],
                    "grafico": resultado["tipo_grafico"],
                }
            )
