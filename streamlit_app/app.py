import streamlit as st
from db import ensure_db_objects, get_mongo, get_mysql, get_neo4j
from ui import aplicar_estilos, render_footer, render_hero, render_sidebar, tarjeta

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

if get_mysql() is not None:
    ensure_db_objects()

servicios = [
    ("MySQL", get_mysql, "Núcleo transaccional, analítica SQL, `sp_analisis_usuario` y auditoría de precios."),
    ("MongoDB", get_mongo, "Repositorio documental jerárquico de especies (fichas, certificados y guías)."),
    ("Neo4j", get_neo4j, "Modelo de grafos para hilos de conversación y respuestas anidadas."),
]

for columna, (nombre, conectar, descripcion) in zip(st.columns(3), servicios):
    with columna:
        if conectar() is not None:
            st.success(f"✅ **{nombre}** · Conectado")
        else:
            st.error(f"❌ **{nombre}** · Sin conexión")
        st.caption(descripcion)

st.divider()

# módulos disponibles en el panel
st.subheader("🧭 Módulos del Panel de Control")
st.markdown("Selecciona una herramienta en el **menú lateral** para comenzar:")

modulos = [
    (
        "📊 Selector de Consultas Analíticas",
        "Explora métricas clave de la comunidad: termómetro de reacciones, perfil demográfico, "
        "tendencias por tipo de agua, ranking de vendedores, análisis de <em>influencers</em> "
        "y detección de anomalías.",
    ),
    (
        "👤 Análisis de Actividad de Usuario",
        "Consulta el perfil detallado de cualquier acuarista por rango de fechas mediante el "
        "procedimiento almacenado <code>sp_analisis_usuario</code>: publicaciones, reacciones, "
        "compras y especies favoritas.",
    ),
    (
        "💬 Gestión de Conversaciones",
        "Navega por hilos de diagnóstico y dudas técnicas de la comunidad y publica nuevas "
        "respuestas manteniendo la trazabilidad jerárquica entre comentarios.",
    ),
    (
        "📚 Explorador de Documentos de Especies",
        "Consulta la Ficha de Especie y toda su documentación secundaria asociada (certificados "
        "sanitarios, guías de alimentación, tratamientos, historial de crecimiento y parámetros de agua).",
    ),
    (
        "💲 Gestor y Auditoría de Precios",
        "Administra los precios de especies y equipos del catálogo y verifica en tiempo real el "
        "registro automático generado por el <em>trigger</em> en la tabla <code>Historial_Precios</code>.",
    ),
]

# Primera fila: 3 tarjetas, Segunda fila: 2 tarjetas.
for fila in (modulos[:3], modulos[3:]):
    for columna, (titulo, texto) in zip(st.columns(len(fila)), fila):
        with columna:
            tarjeta(titulo, f"<p>{texto}</p>")
    st.write("")

render_footer()
