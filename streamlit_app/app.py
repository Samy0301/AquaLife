import streamlit as st
from db import ensure_db_objects, get_mysql, get_mongo, get_neo4j
from ui import aplicar_estilos, render_footer, render_hero, render_sidebar

st.set_page_config(
    page_title="AquaLife · Panel de Control",
    page_icon="🐠",
    layout="wide",
    initial_sidebar_state="expanded",
)

aplicar_estilos()
render_hero(
    titulo="🐠 AquaLife — Centro de Analítica y Gestión",
    subtitulo=(
        "Plataforma integral de monitoreo para la comunidad global de acuarismo. "
        "Supervisa la actividad de usuarios, el rendimiento de vendedores, la trazabilidad "
        "de precios, las conversaciones técnicas y la documentación especializada de especies."
    ),
    badge="AQUASOLUTIONS · PANEL DIRECTIVO Y OPERATIVO",
)
render_sidebar()

# estado de los motores de datos
st.subheader("🔌 Estado de la infraestructura de datos")

mysql_ok = get_mysql() is not None
mongo_ok = get_mongo() is not None
neo4j_ok = get_neo4j() is not None

if mysql_ok:
    ensure_db_objects()

c1, c2, c3 = st.columns(3)

with c1:
    if mysql_ok:
        st.success("✅ **MySQL** · Conectado")
    else:
        st.error("❌ **MySQL** · Sin conexión")
    st.caption("Núcleo transaccional, analítica SQL, `sp_analisis_usuario` y auditoría de precios.")

with c2:
    if mongo_ok:
        st.success("✅ **MongoDB** · Conectado")
    else:
        st.error("❌ **MongoDB** · Sin conexión")
    st.caption("Repositorio documental jerárquico de especies (fichas, certificados y guías).")

with c3:
    if neo4j_ok:
        st.success("✅ **Neo4j** · Conectado")
    else:
        st.error("❌ **Neo4j** · Sin conexión")
    st.caption("Modelo de grafos para hilos de conversación y respuestas anidadas.")

st.divider()

# módulos disponibles en el panel
st.subheader("🧭 Módulos del Panel de Control")
st.markdown("Selecciona una herramienta en el **menú lateral** para comenzar:")

r1_c1, r1_c2, r1_c3 = st.columns(3)

with r1_c1:
    st.markdown(
        """
        <div class="module-card">
            <h4>📊 Selector de Consultas Analíticas</h4>
            <p>
                Explora métricas clave de la comunidad: termómetro de reacciones,
                perfil demográfico, tendencias por tipo de agua, ranking de vendedores,
                análisis de <em>influencers</em> y detección de anomalías.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

with r1_c2:
    st.markdown(
        """
        <div class="module-card">
            <h4>👤 Análisis de Actividad de Usuario</h4>
            <p>
                Consulta el perfil detallado de cualquier acuarista por rango de fechas
                mediante el procedimiento almacenado <code>sp_analisis_usuario</code>:
                publicaciones, reacciones, compras y especies favoritas.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

with r1_c3:
    st.markdown(
        """
        <div class="module-card">
            <h4>💬 Gestión de Conversaciones</h4>
            <p>
                Navega por hilos de diagnóstico y dudas técnicas de la comunidad y publica
                nuevas respuestas manteniendo la trazabilidad jerárquica entre comentarios.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.write("")

r2_c1, r2_c2 = st.columns(2)

with r2_c1:
    st.markdown(
        """
        <div class="module-card">
            <h4>📚 Explorador de Documentos de Especies</h4>
            <p>
                Consulta la Ficha de Especie y toda su documentación secundaria asociada
                (certificados sanitarios, guías de alimentación, tratamientos, historial
                de crecimiento y parámetros de agua).
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

with r2_c2:
    st.markdown(
        """
        <div class="module-card">
            <h4>💲 Gestor y Auditoría de Precios</h4>
            <p>
                Administra los precios de especies y equipos del catálogo y verifica
                en tiempo real el registro automático generado por el <em>trigger</em>
                en la tabla <code>Historial_Precios</code>.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

render_footer()