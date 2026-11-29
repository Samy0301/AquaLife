import json
from datetime import datetime
import pandas as pd
import streamlit as st

from db import cargar_modulo_repo, get_mongo
from ui import aplicar_estilos, render_footer, render_hero, render_sidebar

st.set_page_config(
    page_title="AquaLife · Explorador de Documentos",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded",
)

aplicar_estilos()
render_hero(
    titulo="📚 Explorador de Documentos de Especies",
    subtitulo=(
        "Consulta de forma organizada y jerárquica la Ficha de Especie y toda su "
        "documentación secundaria asociada (certificados sanitarios, guías de "
        "alimentación, manuales de enfermedades, historial de crecimiento y análisis de agua)."
    ),
    badge="REPOSITORIO DOCUMENTAL · MONGODB (TAREA 5)",
)
render_sidebar()


def fmt_fecha(valor) -> str:
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y")
    return str(valor) if valor is not None else "—"


tarea5 = cargar_modulo_repo("nosql_mongo_tarea5", "nosql", "mongo", "tarea5.py")
if tarea5 is None:
    st.error("No se encontró el archivo `nosql/mongo/tarea5.py` en el repositorio.")
    st.stop()

mongo_default = get_mongo()
if mongo_default is None:
    st.error("No hay conexión disponible con MongoDB.")
    st.stop()

db_docs = mongo_default.client[tarea5.BASE_DATOS]
if db_docs[tarea5.COLECCION_FICHAS].count_documents({}, limit=1) == 0:
    if mongo_default[tarea5.COLECCION_FICHAS].count_documents({}, limit=1) > 0:
        db_docs = mongo_default

fichas_col = db_docs[tarea5.COLECCION_FICHAS]
secundarios_col = db_docs[tarea5.COLECCION_SECUNDARIOS]

if fichas_col.count_documents({}, limit=1) == 0:
    with st.spinner("Generando fichas y documentos secundarios en MongoDB..."):
        try:
            tarea5.insertar(fichas_col, secundarios_col)
            if fichas_col.count_documents({}, limit=1) == 0:
                st.error("No se insertaron fichas. Revisa la conexión con las fuentes de datos.")
                st.stop()
            st.success("Fichas y documentos generados correctamente. Recargando...")
            st.rerun()
        except Exception as e:
            st.error(f"Error al ejecutar insertar() de nosql/mongo/tarea5.py: {e}")
            st.stop()

lista_fichas = list(
    fichas_col.find(
        {},
        {
            "_id": 0,
            "IDProd": 1,
            "nombreComun": 1,
            "nombreCientifico": 1,
            "categoria": 1,
            "tipoAgua": 1,
        },
    ).sort("IDProd", 1)
)

f_col1, f_col2, f_col3 = st.columns([1, 1, 2])
categorias = ["Todas"] + sorted({d.get("categoria", "Sin categoría") for d in lista_fichas})
tipos_agua = ["Todos"] + sorted({d.get("tipoAgua", "Sin definir") for d in lista_fichas})

cat_sel = f_col1.selectbox("Filtrar por categoría", categorias)
agua_sel = f_col2.selectbox("Filtrar por tipo de agua", tipos_agua)

filtradas = [
    d
    for d in lista_fichas
    if (cat_sel == "Todas" or d.get("categoria") == cat_sel)
    and (agua_sel == "Todos" or d.get("tipoAgua") == agua_sel)
]

if not filtradas:
    st.info("No hay especies que coincidan con los filtros seleccionados.")
    st.stop()

opciones = {
    d["IDProd"]: f"#{d['IDProd']} · {d.get('nombreComun', 'Sin nombre')} ({d.get('nombreCientifico', '')})"
    for d in filtradas
}
especie_id = f_col3.selectbox(
    "Selecciona una especie",
    options=list(opciones.keys()),
    format_func=lambda eid: opciones[eid],
)

ficha_completa = tarea5.obtener_documentos_especie(db_docs, int(especie_id))

if ficha_completa is None:
    st.warning(f"No se encontró ninguna ficha en MongoDB para `IDProd = {especie_id}`.")
    st.stop()

st.divider()

# Nivel 1: Ficha principal
st.subheader("📄 Nivel 1 · Ficha Principal de la Especie")

st.markdown(
    f"""
    <div class="module-card">
        <span class="doc-badge">IDProd #{ficha_completa.get('IDProd')}</span>
        <span class="doc-badge">{ficha_completa.get('categoria', '—')}</span>
        <span class="doc-badge">{ficha_completa.get('tipoAgua', '—')}</span>
        <span class="doc-badge">Nivel: {ficha_completa.get('nivelCuidado', '—')}</span>
        <h4 style="margin-top:0.6rem; font-size:1.25rem;">
            🐠 {ficha_completa.get('nombreComun', 'Sin nombre común')}
            <em style="font-weight:400; opacity:0.8;">({ficha_completa.get('nombreCientifico', '—')})</em>
        </h4>
        <p>
            <strong>Temporada:</strong> {ficha_completa.get('temporada', '—')} ·
            <strong>Temperamento:</strong> {ficha_completa.get('temperamento', '—')} ·
            <strong>Actualizado:</strong> {fmt_fecha(ficha_completa.get('actualizadoEn'))}
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.write("")

k1, k2, k3, k4 = st.columns(4)
k1.metric("🪣 Litros mínimos", f"{ficha_completa.get('litrosMinimosTanque', '—')} L")
k2.metric("☀️ Horas de luz", f"{ficha_completa.get('horasLuz', '—')} h/día")
k3.metric("📏 Tamaño máximo", f"{ficha_completa.get('tamanoMaximoCm', '—')} cm")
k4.metric("⏳ Esperanza de vida", f"{ficha_completa.get('esperanzaVidaAnios', '—')} años")

st.write("")

p_col, c_col = st.columns(2)
params = ficha_completa.get("parametrosAgua", {})

with p_col:
    salinidad = params.get("salinidadPpt")
    sal_txt = f"{salinidad} ppt" if salinidad is not None else "No aplica (agua dulce)"
    st.markdown(
        f"""
        <div class="module-card">
            <h4>💧 Parámetros de Agua Requeridos</h4>
            <p>
                • <strong>pH:</strong> {params.get('pHMin', '—')} – {params.get('pHMax', '—')}<br>
                • <strong>Temperatura:</strong> {params.get('temperaturaMinC', '—')} °C – {params.get('temperaturaMaxC', '—')} °C<br>
                • <strong>Dureza GH:</strong> {params.get('durezaGH', '—')}<br>
                • <strong>Salinidad:</strong> {sal_txt}
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

with c_col:
    st.markdown(
        f"""
        <div class="module-card">
            <h4>🌱 Cuidados y Biología</h4>
            <p>
                • <strong>Cuidados específicos:</strong> {ficha_completa.get('cuidadosEspecificos', '—')}<br>
                • <strong>Tipo de sustrato:</strong> {ficha_completa.get('tipoSustrato', '—')}<br>
                • <strong>Dieta:</strong> {ficha_completa.get('dieta', '—')}
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.divider()

# Nivel 2: Documentos secundarios
total_sec = ficha_completa.get("totalDocumentosSecundarios", 0)
resumen = ficha_completa.get("resumenSecundarios", {})
docs_sec = ficha_completa.get("documentosSecundarios", [])

st.subheader(f"🗂️ Nivel 2 · Documentos Secundarios Asociados ({total_sec})")

if resumen:
    resumen_df = pd.DataFrame([{"Tipo de documento": k, "Cantidad": v} for k, v in resumen.items()])
    st.dataframe(resumen_df, hide_index=True)

tipos_disponibles = ["Todos"] + list(resumen.keys())
tipo_filtro = st.selectbox("Filtrar documentos secundarios por tipo", tipos_disponibles)

docs_filtrados = [
    d for d in docs_sec if tipo_filtro == "Todos" or d.get("tipo") == tipo_filtro
]

iconos_tipo = {
    "Certificado Sanitario": "🩺",
    "Guía de Alimentación Estacional": "🍽️",
    "Manual de Tratamiento de Enfermedades": "💊",
    "Historial de Crecimiento": "📈",
    "Análisis de Agua": "🧪",
}

for idx, doc in enumerate(docs_filtrados, start=1):
    tipo = doc.get("tipo", "Documento")
    alm = doc.get("almacenamiento", "—")
    icono = iconos_tipo.get(tipo, "📎")
    fecha_doc = doc.get("fecha") or doc.get("fechaEmision")
    titulo_exp = f"{icono} {tipo} · [{alm}]" + (f" · {fmt_fecha(fecha_doc)}" if fecha_doc else "")

    with st.expander(titulo_exp, expanded=(idx <= 3)):
        st.caption(f"Modo de almacenamiento en MongoDB: **{alm}**")

        if tipo == "Certificado Sanitario":
            c1, c2, c3 = st.columns(3)
            c1.write(f"**N.º Certificado:** {doc.get('numeroCertificado', '—')}")
            c2.write(f"**Emitido por:** {doc.get('emitidoPor', '—')}")
            c3.write(f"**Resultado:** `{doc.get('resultado', '—')}`")
            st.write(f"**Vigencia:** {fmt_fecha(doc.get('fechaEmision'))} → {fmt_fecha(doc.get('fechaVencimiento'))}")
            st.write(f"**Observaciones:** {doc.get('observaciones', '—')}")

        elif tipo == "Guía de Alimentación Estacional":
            c1, c2 = st.columns(2)
            c1.write(f"**Temporada:** {doc.get('temporada', '—')}")
            c2.write(f"**Frecuencia diaria:** {doc.get('frecuenciaDiaria', '—')} veces/día")
            alimentos = doc.get("alimentos", [])
            st.write("**Alimentos recomendados:** " + (", ".join(alimentos) if alimentos else "—"))
            st.write(f"**Notas:** {doc.get('notas', '—')}")

        elif tipo == "Manual de Tratamiento de Enfermedades":
            enfermedades = doc.get("enfermedades", [])
            if not enfermedades:
                st.info("No hay enfermedades registradas en este manual.")
            else:
                st.dataframe(pd.DataFrame(enfermedades), hide_index=True)

        else:
            campos_ocultos = {"IDProd", "tipo", "almacenamiento"}
            campos_visibles = {
                k: (fmt_fecha(v) if isinstance(v, datetime) else v)
                for k, v in doc.items()
                if k not in campos_ocultos
            }
            cols = st.columns(max(1, len(campos_visibles)))
            for col, (clave, valor) in zip(cols, campos_visibles.items()):
                col.metric(clave.capitalize(), str(valor))

st.divider()

with st.expander("🌳 Nivel 3 · Ver estructura documental jerárquica completa (JSON)"):
    json_seguro = json.loads(json.dumps(ficha_completa, default=str))
    st.json(json_seguro, expanded=False)

render_footer()