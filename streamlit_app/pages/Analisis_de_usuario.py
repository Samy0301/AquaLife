from datetime import date
import altair as alt
import pandas as pd
import streamlit as st

from db import call_procedure, ensure_db_objects, run_query
from ui import aplicar_estilos, render_footer, render_hero, render_sidebar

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

usuarios = run_query("SELECT IDU, Nombre FROM Usuario ORDER BY IDU")

modo = "Ingresar ID manualmente"
if usuarios:
    modo = st.radio(
        "Selección del acuarista",
        options=["Elegir de la lista", "Buscar por nombre", "Ingresar ID manualmente"],
        horizontal=True,
    )

usuarios_filtrados = usuarios
if modo == "Buscar por nombre":
    busqueda_nombre = st.text_input(
        "Buscar acuarista por nombre",
        placeholder="Escribe un nombre o apellido (ej. Teresa Ramírez)...",
    )
    usuarios_filtrados = run_query(
        """
        SELECT IDU, Nombre
        FROM Usuario
        WHERE Nombre LIKE CONCAT('%', %s, '%')
        ORDER BY Nombre, IDU
        LIMIT 100
        """,
        (busqueda_nombre.strip(),),
    )
    if not usuarios_filtrados:
        st.warning("No se encontraron acuaristas con ese nombre.")
        st.stop()
    st.caption(f"Coincidencias encontradas: {len(usuarios_filtrados)}")

with st.form("form_analisis_usuario"):
    c1, c2, c3 = st.columns([2, 1, 1])

    if modo in ("Elegir de la lista", "Buscar por nombre") and usuarios_filtrados:
        opciones = {u["IDU"]: f"#{u['IDU']} · {u['Nombre']}" for u in usuarios_filtrados}
        user_id = c1.selectbox(
            "Usuario",
            options=list(opciones.keys()),
            format_func=lambda uid: opciones[uid],
        )
    else:
        user_id = c1.number_input("ID de usuario (IDU)", min_value=1, step=1, value=1)

    f_ini = c2.date_input("Fecha inicial", value=date(2020, 1, 1))
    f_fin = c3.date_input("Fecha final", value=date.today())
    enviar = st.form_submit_button("🔍 Analizar actividad", type="primary")

if enviar:
    if f_ini > f_fin:
        st.error("La fecha inicial no puede ser posterior a la fecha final.")
    else:
        resultados = call_procedure("sp_analisis_usuario", (int(user_id), f_ini, f_fin))

        if not resultados:
            st.warning(
                "No se obtuvieron datos del procedimiento almacenado. "
                "Verifica la conexión a MySQL y que `sp_analisis_usuario` esté creado."
            )
        else:
            row = resultados[0]
            nombre = row.get("nombre")

            if nombre is None:
                st.warning(f"No existe ningún usuario registrado con el ID **{int(user_id)}**.")
            else:
                publicaciones = int(row.get("publicaciones") or 0)
                reacciones_dadas = int(row.get("reacciones_dadas") or 0)
                reacciones_recibidas = int(row.get("reacciones_recibidas") or 0)
                comentarios = int(row.get("comentarios") or 0)
                compras = int(row.get("compras") or 0)
                monto_gastado = float(row.get("monto_gastado") or 0.0)
                contribuciones = int(row.get("contribuciones") or 0)
                esp_comprada = row.get("especie_mas_comprada")
                esp_contribuida = row.get("especie_mas_contribuida")

                st.divider()

                st.markdown(
                    f"""
                    <div class="module-card">
                        <h4>🪪 Perfil analizado: {nombre} (ID #{int(user_id)})</h4>
                        <p>Período consultado: del <strong>{f_ini.strftime('%d/%m/%Y')}</strong>
                        al <strong>{f_fin.strftime('%d/%m/%Y')}</strong></p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                st.write("")

                st.subheader("💬 Actividad en la comunidad")
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("📝 Publicaciones", f"{publicaciones:,}")
                m2.metric("👍 Reacciones dadas", f"{reacciones_dadas:,}")
                ratio_reacc = (
                    f"{reacciones_recibidas / publicaciones:.1f} / pub."
                    if publicaciones > 0
                    else "Sin publicaciones"
                )
                m3.metric(
                    "❤️ Reacciones recibidas",
                    f"{reacciones_recibidas:,}",
                    delta=ratio_reacc,
                    delta_color="off",
                )
                m4.metric("💭 Comentarios", f"{comentarios:,}")

                st.write("")

                st.subheader("🛒 Contribuciones y actividad comercial")
                k1, k2, k3 = st.columns(3)
                k1.metric("📘 Contribuciones (bitácoras)", f"{contribuciones:,}")
                k2.metric("🛍️ Compras realizadas", f"{compras:,}")
                ticket_prom = (
                    f"Prom. ${monto_gastado / compras:,.2f} / compra"
                    if compras > 0
                    else "Sin compras"
                )
                k3.metric(
                    "💲 Monto gastado",
                    f"${monto_gastado:,.2f}",
                    delta=ticket_prom,
                    delta_color="off",
                )

                st.write("")

                e1, e2 = st.columns(2)
                with e1:
                    st.markdown(
                        f"""
                        <div class="module-card">
                            <h4>🐠 Especie más comprada</h4>
                            <div class="highlight-value">
                                {esp_comprada if esp_comprada else "Sin compras en el período"}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                with e2:
                    st.markdown(
                        f"""
                        <div class="module-card">
                            <h4>🌿 Especie más contribuida</h4>
                            <div class="highlight-value">
                                {esp_contribuida if esp_contribuida else "Sin contribuciones en el período"}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                st.divider()

                st.subheader("📊 Distribución de actividad")

                actividad_df = pd.DataFrame(
                    [
                        {"Indicador": "Publicaciones", "Cantidad": publicaciones, "Área": "Comunidad"},
                        {"Indicador": "Comentarios", "Cantidad": comentarios, "Área": "Comunidad"},
                        {"Indicador": "Reacciones dadas", "Cantidad": reacciones_dadas, "Área": "Comunidad"},
                        {"Indicador": "Reacciones recibidas", "Cantidad": reacciones_recibidas, "Área": "Comunidad"},
                        {"Indicador": "Contribuciones", "Cantidad": contribuciones, "Área": "Aportes y tienda"},
                        {"Indicador": "Compras", "Cantidad": compras, "Área": "Aportes y tienda"},
                    ]
                )

                base = alt.Chart(actividad_df).encode(
                    y=alt.Y(
                        "Indicador:N",
                        sort="-x",
                        title=None,
                        axis=alt.Axis(labelLimit=220, labelFontSize=13),
                    ),
                    x=alt.X(
                        "Cantidad:Q",
                        title="Cantidad",
                        scale=alt.Scale(domainMin=0),
                        axis=alt.Axis(tickMinStep=1, labelFontSize=12, titleFontSize=13),
                    ),
                    tooltip=["Indicador", "Área", "Cantidad"],
                )

                barras = base.mark_bar(
                    cornerRadiusTopRight=6,
                    cornerRadiusBottomRight=6,
                    size=32,
                ).encode(
                    color=alt.Color(
                        "Área:N",
                        scale=alt.Scale(
                            domain=["Comunidad", "Aportes y tienda"],
                            range=["#1481ba", "#17bebb"],
                        ),
                        legend=alt.Legend(orient="top", title=None, labelFontSize=13),
                    )
                )

                etiquetas = base.mark_text(
                    align="left",
                    baseline="middle",
                    dx=8,
                    fontSize=13,
                    fontWeight="bold",
                    color="#1481ba",
                ).encode(text="Cantidad:Q")

                st.altair_chart((barras + etiquetas).properties(width=820, height=380))

render_footer()