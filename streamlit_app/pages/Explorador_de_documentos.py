import json
from datetime import datetime

import pandas as pd
import streamlit as st

from db import get_mongo, importar_modulo
from ui import aplicar_estilos, render_footer, render_hero, render_sidebar, tarjeta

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

ICONOS = {
    "Certificado Sanitario": "🩺",
    "Guía de Alimentación Estacional": "🍽️",
    "Manual de Tratamiento de Enfermedades": "💊",
    "Historial de Crecimiento": "📈",
    "Análisis de Agua": "🧪",
}


def fmt_fecha(valor):
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y")
    return str(valor) if valor is not None else "—"


# ---- conexión y carga inicial de datos
tarea5 = importar_modulo("nosql.mongo.tarea5")
if tarea5 is None:
    st.error("No se encontró el archivo `nosql/mongo/tarea5.py` en el repositorio.")
    st.stop()

mongo = get_mongo()
if mongo is None:
    st.error("No hay conexión disponible con MongoDB.")
    st.stop()

db_docs = mongo.client[tarea5.BASE_DATOS]
fichas_col = db_docs[tarea5.COLECCION_FICHAS]
secundarios_col = db_docs[tarea5.COLECCION_SECUNDARIOS]

if fichas_col.count_documents({}, limit=1) == 0:
    with st.spinner("Generando fichas y documentos secundarios en MongoDB..."):
        try:
            tarea5.insertar(fichas_col, secundarios_col)
        except Exception as e:
            st.error(f"Error al ejecutar insertar() de nosql/mongo/tarea5.py: {e}")
            st.stop()
    if fichas_col.count_documents({}, limit=1) == 0:
        st.error("No se insertaron fichas. Revisa la conexión con las fuentes de datos.")
        st.stop()
    st.rerun()

# ---- filtros y selección de especie
lista = list(
    fichas_col.find(
        {},
        {"_id": 0, "IDProd": 1, "nombreComun": 1, "nombreCientifico": 1, "categoria": 1, "tipoAgua": 1},
    ).sort("IDProd", 1)
)

col_cat, col_agua, col_especie = st.columns([1, 1, 2])
categorias = ["Todas"] + sorted({d.get("categoria", "Sin categoría") for d in lista})
tipos_agua = ["Todos"] + sorted({d.get("tipoAgua", "Sin definir") for d in lista})
cat_sel = col_cat.selectbox("Filtrar por categoría", categorias)
agua_sel = col_agua.selectbox("Filtrar por tipo de agua", tipos_agua)

filtradas = [
    d
    for d in lista
    if cat_sel in ("Todas", d.get("categoria")) and agua_sel in ("Todos", d.get("tipoAgua"))
]
if not filtradas:
    st.info("No hay especies que coincidan con los filtros seleccionados.")
    st.stop()

opciones = {
    d["IDProd"]: f"#{d['IDProd']} · {d.get('nombreComun', 'Sin nombre')} ({d.get('nombreCientifico', '')})"
    for d in filtradas
}
especie_id = col_especie.selectbox("Selecciona una especie", options=list(opciones), format_func=opciones.get)

ficha = tarea5.obtener_documentos_especie(db_docs, int(especie_id))
if ficha is None:
    st.warning(f"No se encontró ninguna ficha en MongoDB para `IDProd = {especie_id}`.")
    st.stop()


def f(campo):
    """Campo de la ficha, o '—' si no existe."""
    return ficha.get(campo, "—")


st.divider()

# ---- Nivel 1: ficha principal
st.subheader("📄 Nivel 1 · Ficha Principal de la Especie")

st.markdown(
    f"""
    <div class="module-card">
        <span class="doc-badge">IDProd #{f('IDProd')}</span>
        <span class="doc-badge">{f('categoria')}</span>
        <span class="doc-badge">{f('tipoAgua')}</span>
        <span class="doc-badge">Nivel: {f('nivelCuidado')}</span>
        <h4 style="margin-top:0.6rem; font-size:1.25rem;">
            🐠 {ficha.get('nombreComun', 'Sin nombre común')}
            <em style="font-weight:400; opacity:0.8;">({f('nombreCientifico')})</em>
        </h4>
        <p>
            <strong>Temporada:</strong> {f('temporada')} ·
            <strong>Temperamento:</strong> {f('temperamento')} ·
            <strong>Actualizado:</strong> {fmt_fecha(ficha.get('actualizadoEn'))}
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)
st.write("")

k1, k2, k3, k4 = st.columns(4)
k1.metric("🪣 Litros mínimos", f"{f('litrosMinimosTanque')} L")
k2.metric("☀️ Horas de luz", f"{f('horasLuz')} h/día")
k3.metric("📏 Tamaño máximo", f"{f('tamanoMaximoCm')} cm")
k4.metric("⏳ Esperanza de vida", f"{f('esperanzaVidaAnios')} años")
st.write("")

params = ficha.get("parametrosAgua", {})
salinidad = params.get("salinidadPpt")
texto_sal = f"{salinidad} ppt" if salinidad is not None else "No aplica (agua dulce)"

col_agua_req, col_cuidados = st.columns(2)
with col_agua_req:
    tarjeta(
        "💧 Parámetros de Agua Requeridos",
        f"""<p>
            • <strong>pH:</strong> {params.get('pHMin', '—')} – {params.get('pHMax', '—')}<br>
            • <strong>Temperatura:</strong> {params.get('temperaturaMinC', '—')} °C – {params.get('temperaturaMaxC', '—')} °C<br>
            • <strong>Dureza GH:</strong> {params.get('durezaGH', '—')}<br>
            • <strong>Salinidad:</strong> {texto_sal}
        </p>""",
    )
with col_cuidados:
    tarjeta(
        "🌱 Cuidados y Biología",
        f"""<p>
            • <strong>Cuidados específicos:</strong> {f('cuidadosEspecificos')}<br>
            • <strong>Tipo de sustrato:</strong> {f('tipoSustrato')}<br>
            • <strong>Dieta:</strong> {f('dieta')}
        </p>""",
    )

st.divider()

# ---- Nivel 2: documentos secundarios
resumen = ficha.get("resumenSecundarios", {})
documentos = ficha.get("documentosSecundarios", [])

st.subheader(f"🗂️ Nivel 2 · Documentos Secundarios Asociados ({ficha.get('totalDocumentosSecundarios', 0)})")

if resumen:
    st.dataframe(pd.DataFrame(list(resumen.items()), columns=["Tipo de documento", "Cantidad"]), hide_index=True)

tipo_filtro = st.selectbox("Filtrar documentos secundarios por tipo", ["Todos"] + list(resumen))

for i, doc in enumerate(documentos, start=1):
    tipo = doc.get("tipo", "Documento")
    if tipo_filtro != "Todos" and tipo != tipo_filtro:
        continue

    almacenamiento = doc.get("almacenamiento", "—")
    fecha = doc.get("fecha") or doc.get("fechaEmision")
    titulo = f"{ICONOS.get(tipo, '📎')} {tipo} · [{almacenamiento}]"
    if fecha:
        titulo += f" · {fmt_fecha(fecha)}"

    with st.expander(titulo, expanded=(i <= 3)):
        st.caption(f"Modo de almacenamiento en MongoDB: **{almacenamiento}**")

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
            if doc.get("enfermedades"):
                st.dataframe(pd.DataFrame(doc["enfermedades"]), hide_index=True)
            else:
                st.info("No hay enfermedades registradas en este manual.")

        else:  # Historial de Crecimiento, Análisis de Agua, etc.
            campos = {k: v for k, v in doc.items() if k not in ("IDProd", "tipo", "almacenamiento")}
            for columna, (clave, valor) in zip(st.columns(max(1, len(campos))), campos.items()):
                columna.metric(clave.capitalize(), fmt_fecha(valor) if isinstance(valor, datetime) else str(valor))

st.divider()

# ---- Nivel 3: JSON completo
with st.expander("🌳 Nivel 3 · Ver estructura documental jerárquica completa (JSON)"):
    st.json(json.loads(json.dumps(ficha, default=str)), expanded=False)

render_footer()