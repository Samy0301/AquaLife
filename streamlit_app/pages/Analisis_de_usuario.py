from datetime import date

import altair as alt
import pandas as pd
import streamlit as st

from db import call_procedure, ensure_db_objects, run_query
from ui import aplicar_estilos, render_footer, render_hero, render_sidebar, tarjeta

st.set_page_config(
    page_title="AquaLife · Análisis de Usuario",
    page_icon="👤",
    layout="wide",
    initial_sidebar_state="expanded",
)

ensure_db_objects()
aplicar_estilos()
render_hero(
    titulo="👤 Análisis de Actividad de Usuario",
    subtitulo=(
        "Consulta de un vistazo el perfil de participación y compras de cualquier "
        "acuarista de AquaLife en un rango de fechas determinado."
    ),
    badge="PROCEDIMIENTO ALMACENADO · sp_analisis_usuario",
)
render_sidebar()


def mostrar_resultado(fila, user_id, f_ini, f_fin):
    """Dibuja las métricas y la gráfica con lo que devolvió el procedimiento."""

    def num(campo):
        return int(fila.get(campo) or 0)

    publicaciones = num("publicaciones")
    reacciones_dadas = num("reacciones_dadas")
    reacciones_recibidas = num("reacciones_recibidas")
    comentarios = num("comentarios")
    compras = num("compras")
    contribuciones = num("contribuciones")
    monto = float(fila.get("monto_gastado") or 0.0)

    st.divider()
    tarjeta(
        f"🪪 Perfil analizado: {fila['nombre']} (ID #{user_id})",
        f"<p>Período consultado: del <strong>{f_ini.strftime('%d/%m/%Y')}</strong> "
        f"al <strong>{f_fin.strftime('%d/%m/%Y')}</strong></p>"
    )
    st.write("")

    st.subheader("💬 Actividad en la comunidad")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("📝 Publicaciones", f"{publicaciones:,}")
    m2.metric("👍 Reacciones dadas", f"{reacciones_dadas:,}")
    por_pub = f"{reacciones_recibidas / publicaciones:.1f} / pub." if publicaciones else "Sin publicaciones"
    m3.metric("❤️ Reacciones recibidas", f"{reacciones_recibidas:,}", delta=por_pub, delta_color="off")
    m4.metric("💭 Comentarios", f"{comentarios:,}")
    st.write("")

    st.subheader("🛒 Contribuciones y actividad comercial")
    k1, k2, k3 = st.columns(3)
    k1.metric("📘 Contribuciones (bitácoras)", f"{contribuciones:,}")
    k2.metric("🛍️ Compras realizadas", f"{compras:,}")
    ticket = f"Prom. ${monto / compras:,.2f} / compra" if compras else "Sin compras"
    k3.metric("💲 Monto gastado", f"${monto:,.2f}", delta=ticket, delta_color="off")
    st.write("")

    e1, e2 = st.columns(2)
    comprada = fila.get("especie_mas_comprada") or "Sin compras en el período"
    contribuida = fila.get("especie_mas_contribuida") or "Sin contribuciones en el período"
    with e1:
        tarjeta("🐠 Especie más comprada", f'<div class="highlight-value">{comprada}</div>')
    with e2:
        tarjeta("🌿 Especie más contribuida", f'<div class="highlight-value">{contribuida}</div>')

    st.divider()
    st.subheader("📊 Distribución de actividad")

    df = pd.DataFrame(
        [
            ("Publicaciones", publicaciones, "Comunidad"),
            ("Comentarios", comentarios, "Comunidad"),
            ("Reacciones dadas", reacciones_dadas, "Comunidad"),
            ("Reacciones recibidas", reacciones_recibidas, "Comunidad"),
            ("Contribuciones", contribuciones, "Aportes y tienda"),
            ("Compras", compras, "Aportes y tienda"),
        ],
        columns=["Indicador", "Cantidad", "Área"],
    )

    base = alt.Chart(df).encode(
        y=alt.Y("Indicador:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220, labelFontSize=13)),
        x=alt.X("Cantidad:Q", title="Cantidad", scale=alt.Scale(domainMin=0), axis=alt.Axis(tickMinStep=1)),
        tooltip=["Indicador", "Área", "Cantidad"],
    )
    barras = base.mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, size=32).encode(
        color=alt.Color(
            "Área:N",
            scale=alt.Scale(domain=["Comunidad", "Aportes y tienda"], range=["#1481ba", "#17bebb"]),
            legend=alt.Legend(orient="top", title=None, labelFontSize=13),
        )
    )
    etiquetas = base.mark_text(
        align="left", baseline="middle", dx=8, fontSize=13, fontWeight="bold", color="#1481ba"
    ).encode(text="Cantidad:Q")

    st.altair_chart((barras + etiquetas).properties(width=820, height=380))


# selección del usuario
usuarios = run_query("SELECT IDU, Nombre FROM Usuario ORDER BY IDU")

modo = "Ingresar ID manualmente"
if usuarios:
    modo = st.radio(
        "Selección del acuarista",
        options=["Elegir de la lista", "Buscar por nombre", "Ingresar ID manualmente"],
        horizontal=True,
    )

if modo == "Buscar por nombre":
    busqueda = st.text_input(
        "Buscar acuarista por nombre",
        placeholder="Escribe un nombre o apellido (ej. Teresa Ramírez)..."
    )
    usuarios = run_query(
        """
        SELECT IDU, Nombre
        FROM Usuario
        WHERE Nombre LIKE CONCAT('%', %s, '%')
        ORDER BY Nombre, IDU
        LIMIT 100
        """,
        (busqueda.strip(),)
    )
    if not usuarios:
        st.warning("No se encontraron acuaristas con ese nombre.")
        st.stop()
    st.caption(f"Coincidencias encontradas: {len(usuarios)}")

with st.form("form_analisis_usuario"):
    c1, c2, c3 = st.columns([2, 1, 1])

    if modo == "Ingresar ID manualmente":
        user_id = c1.number_input("ID de usuario (IDU)", min_value=1, step=1, value=1)
    else:
        nombres = {u["IDU"]: f"#{u['IDU']} · {u['Nombre']}" for u in usuarios}
        user_id = c1.selectbox("Usuario", options=list(nombres), format_func=nombres.get)

    f_ini = c2.date_input("Fecha inicial", value=date(2020, 1, 1))
    f_fin = c3.date_input("Fecha final", value=date.today())
    enviar = st.form_submit_button("🔍 Analizar actividad", type="primary")

# ---- resultado
if enviar:
    if f_ini > f_fin:
        st.error("La fecha inicial no puede ser posterior a la fecha final.")
    else:
        filas = call_procedure("sp_analisis_usuario", (int(user_id), f_ini, f_fin))
        if not filas:
            st.warning(
                "No se obtuvieron datos del procedimiento almacenado. "
                "Verifica la conexión a MySQL y que `sp_analisis_usuario` esté creado."
            )
        elif filas[0].get("nombre") is None:
            st.warning(f"No existe ningún usuario registrado con el ID **{int(user_id)}**.")
        else:
            mostrar_resultado(filas[0], int(user_id), f_ini, f_fin)

render_footer()