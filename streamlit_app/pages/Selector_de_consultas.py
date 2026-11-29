import pandas as pd
import streamlit as st
from db import _get_live_connection, dividir_sentencias_sql, repo_root
from ui import aplicar_estilos, render_footer, render_hero, render_sidebar

st.set_page_config(
    page_title="Selector de Consultas · AquaLife",
    page_icon="📊",
    layout="wide",
)

aplicar_estilos()
render_hero(
    titulo="📊 Selector de Consultas SQL",
    subtitulo="Explora y ejecuta las consultas analíticas de AquaLife directamente sobre MySQL.",
    badge="ANALÍTICA SQL · TAREA 3",
)
render_sidebar()

dir_queri = repo_root / "sql" / "queries"
archivos_sql = sorted(dir_queri.glob("*.sql"))

if not archivos_sql:
    st.warning(f"No hay archivos `.sql` dentro de `{dir_queri}`.")
    st.stop()

archivo = st.selectbox(
    "Selecciona una consulta",
    archivos_sql,
    format_func=lambda p: p.stem.replace("_", " ").capitalize(),
)

sql_texto = archivo.read_text(encoding="utf-8-sig").strip()

if not sql_texto:
    st.warning(f"El archivo `{archivo.name}` está vacío.")
    st.stop()

tab_tabla, tab_sql = st.tabs(["📋 Resultados", "💻 Ver SQL"])

with tab_sql:
    st.code(sql_texto, language="sql")


def ejecutar_script_sql(sql_texto: str) -> list[list[dict]]:
    conn = _get_live_connection()
    if conn is None:
        return []

    conn.commit()
    resultados = []
    cur = conn.cursor(dictionary=True)
    try:
        for stmt in dividir_sentencias_sql(sql_texto):
            cur.execute(stmt)
            if cur.description is not None:
                resultados.append(cur.fetchall())
    finally:
        cur.close()
    return resultados


tablas_resultado = []
try:
    with st.spinner(f"Ejecutando `{archivo.name}`..."):
        tablas_resultado = ejecutar_script_sql(sql_texto)
except Exception as e:
    st.error(f"Error al ejecutar `{archivo.name}`: {e}")
    st.stop()

with tab_tabla:
    if not tablas_resultado:
        st.info("La consulta se ejecutó correctamente, pero no devolvió registros.")
    else:
        for idx, filas in enumerate(tablas_resultado, start=1):
            if len(tablas_resultado) > 1:
                st.subheader(f"Resultado #{idx}")

            df = pd.DataFrame(filas)
            csv = df.to_csv(index=False).encode("utf-8-sig")
            st.download_button(
                label=f"⬇️ Descargar CSV{f' (#{idx})' if len(tablas_resultado) > 1 else ''}",
                data=csv,
                file_name=f"{archivo.stem}{f'_{idx}' if len(tablas_resultado) > 1 else ''}.csv",
                mime="text/csv",
                key=f"dl_{archivo.stem}_{idx}",
            )
            st.dataframe(df, hide_index=True)

render_footer()