import html

import pandas as pd
import streamlit as st

from db import ensure_db_objects, ejecutar_archivo_sql, execute, get_neo4j, importar_modulo, run_query
from ui import aplicar_estilos, render_footer, render_hero, render_sidebar, IG_CSS

st.set_page_config(
    page_title="AquaLife · Comentarios",
    page_icon="💬",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Estado de la página: a quién se responde, qué hilos están abiertos
st.session_state.setdefault("reply_to_id", None)
st.session_state.setdefault("hilos_abiertos", set())
st.session_state.setdefault("auto_abiertos", set())


# ============================================================ preparación BD
def preparar_tabla_comentar():
    """Se asegura de que Comentar permita hilos y de que haya datos de prueba."""
    columnas = {c["Field"] for c in run_query("SHOW COLUMNS FROM Comentar")}
    if not columnas:
        return
    if not {"IDC", "IDC_Padre"}.issubset(columnas):
        ejecutar_archivo_sql("sql/migrations/4a_modificacion_tabla_Comentar.sql")

    hay_respuestas = run_query("SELECT 1 FROM Comentar WHERE IDC_Padre IS NOT NULL LIMIT 1")
    hay_prueba = run_query("SELECT 1 FROM Comentar WHERE comentario LIKE 'Mis barbos tigre%' LIMIT 1")
    if not hay_respuestas and not hay_prueba:
        try:
            ejecutar_archivo_sql("sql/migrations/4a_insertar_datos_prueba.sql")
        except Exception as e:
            st.warning(f"No se pudieron insertar los datos de prueba automáticamente: {e}")


# ================================================================== Neo4j
def guardar_en_neo4j(filas):
    """Guarda comentarios (dicts de MySQL) como nodos y relaciones en Neo4j."""
    driver = get_neo4j()
    if not filas or driver is None:
        return
    with driver.session() as s:
        s.run(
            """
            UNWIND $filas AS r
            MERGE (c:Comentario {IDC: r.IDC})
            SET c.comentario = coalesce(r.comentario, '')
            MERGE (u:Usuario {IDU: r.IDU})
            MERGE (p:Publicacion {IDPub: r.IDPub})
            MERGE (u)-[:ESCRIBIO]->(c)
            MERGE (c)-[:EN]->(p)
            """,
            filas=filas,
        )
        s.run(
            """
            UNWIND $filas AS r
            WITH r WHERE r.IDC_Padre IS NOT NULL
            MATCH (c:Comentario {IDC: r.IDC})
            MATCH (padre:Comentario {IDC: r.IDC_Padre})
            MATCH (c)-[:EN]->(p:Publicacion)<-[:EN]-(padre)
            MERGE (c)-[:RESPONDE_A]->(padre)
            """,
            filas=filas,
        )


def sincronizar_hilo(idc_raiz):
    """Copia a Neo4j un comentario y todas sus respuestas (consulta recursiva en MySQL)."""
    filas = run_query(
        """
        WITH RECURSIVE Conversacion AS (
            SELECT IDC, IDC_Padre, IDU, IDPub, comentario
            FROM Comentar
            WHERE IDC = %s
            UNION ALL
            SELECT c.IDC, c.IDC_Padre, c.IDU, c.IDPub, c.comentario
            FROM Comentar c
            INNER JOIN Conversacion conv ON c.IDC_Padre = conv.IDC
        )
        SELECT IDC, IDC_Padre, IDU, IDPub, comentario FROM Conversacion
        """,
        (idc_raiz,),
    )
    guardar_en_neo4j(filas)


def asegurar_hilos_en_neo4j():
    """Si Neo4j aún no tiene respuestas, carga los 5 hilos con más actividad."""
    with get_neo4j().session() as s:
        total = s.run("MATCH ()-[r:RESPONDE_A]->() RETURN count(r) AS n").single()["n"]
    if total == 0:
        hilos = run_query(
            """
            SELECT c.IDC
            FROM Comentar c
            WHERE c.IDC_Padre IS NULL
              AND EXISTS (SELECT 1 FROM Comentar h WHERE h.IDC_Padre = c.IDC)
            ORDER BY c.IDC DESC
            LIMIT 5
            """
        )
        for hilo in hilos:
            sincronizar_hilo(hilo["IDC"])


# ============================================================== utilidades
def iniciales(nombre):
    return "".join(p[0].upper() for p in (nombre or "U").split()[:2]) or "U"


def ordenar_como_arbol(mensajes, raiz):
    """Respuestas de un hilo en orden de lectura (cada respuesta bajo su padre)."""
    hijos = {}
    for m in mensajes:
        hijos.setdefault(m["IDC_Padre"], []).append(m)

    orden = []

    def visitar(idc):
        for hijo in sorted(hijos.get(idc, []), key=lambda m: m["IDC"]):
            orden.append(hijo)
            visitar(hijo["IDC"])

    visitar(raiz)
    return orden


def insertar_comentario(idu, idpub, idc_padre, texto):
    filas = execute(
        "INSERT INTO Comentar (IDC_Padre, IDU, IDPub, comentario) VALUES (%s, %s, %s, %s)",
        (idc_padre, idu, idpub, texto),
    )
    if filas <= 0:
        return False
    nuevo = run_query(
        "SELECT IDC, IDC_Padre, IDU, IDPub, comentario FROM Comentar "
        "WHERE IDU = %s AND IDPub = %s ORDER BY IDC DESC LIMIT 1",
        (idu, idpub),
    )
    try:
        guardar_en_neo4j(nuevo)
    except Exception as e:
        st.warning(f"Comentario guardado en MySQL, pero falló Neo4j: {e}")
    return True


# ============================================================ piezas de UI
def alternar_respuesta(idc):
    actual = st.session_state.reply_to_id
    st.session_state.reply_to_id = None if actual == idc else idc


def alternar_hilo(idc):
    abiertos = st.session_state.hilos_abiertos
    if idc in abiertos:
        abiertos.remove(idc)
    else:
        abiertos.add(idc)


def mostrar_comentario(autor, texto, sangria=0, menciona=None):
    """Dibuja un comentario. Con sangria > 0 se dibuja como respuesta."""
    avatar = "ig-avatar-sm" if sangria else "ig-avatar"
    mencion = f'<span class="ig-mention">@{html.escape(menciona)}</span> ' if menciona else ""
    if sangria:
        abre = f'<div class="ig-reply-wrap" style="margin-left: {sangria}px;">'
    else:
        abre = "<div>"
    st.markdown(
        f"""
        {abre}
            <div class="ig-comment">
                <div class="{avatar}">{html.escape(iniciales(autor))}</div>
                <div>
                    <p class="ig-text"><strong>{html.escape(autor)}</strong> {mencion}{html.escape(texto)}</p>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def boton_responder(columna, idc):
    activo = st.session_state.reply_to_id == idc
    columna.button(
        "Cerrar" if activo else "Responder",
        key=f"reply_{idc}",
        on_click=alternar_respuesta,
        args=(idc,),
    )


def caja_respuesta(idc, autor, raiz, idu, idpub):
    """Formulario para responder al comentario idc (solo si se pulsó 'Responder')."""
    if st.session_state.reply_to_id != idc:
        return

    with st.form(key=f"form_reply_{idc}", clear_on_submit=True):
        c_texto, c_pub, c_cancel = st.columns([6, 1.3, 1.3])
        texto = c_texto.text_input(
            f"Responder a {autor}",
            placeholder=f"Escribe una respuesta para @{autor}...",
            label_visibility="collapsed",
        )
        publicar = c_pub.form_submit_button("Publicar", type="primary")
        cancelar = c_cancel.form_submit_button("Cancelar")

    if cancelar:
        st.session_state.reply_to_id = None
        st.rerun()

    if publicar:
        texto = texto.strip()
        if not texto:
            st.warning("Escribe una respuesta antes de publicar.")
        elif insertar_comentario(idu, idpub, idc, texto):
            st.session_state.hilos_abiertos.add(raiz)
            st.session_state.reply_to_id = None
            st.rerun()


def mostrar_respuestas(raiz, idu, idpub, nombres):
    """Lee el hilo desde Neo4j y dibuja sus respuestas. Devuelve el hilo."""
    try:
        hilo = tarea4b.obtener_hilo(raiz)
        if not hilo:
            sincronizar_hilo(raiz)
            hilo = tarea4b.obtener_hilo(raiz)
    except Exception as e:
        st.error(f"Error al cargar respuestas desde Neo4j: {e}")
        return []

    for m in hilo:
        m["autor"] = nombres.get(m["IDU"], f"Usuario #{m['IDU']}")
    por_id = {m["IDC"]: m for m in hilo}

    for resp in ordenar_como_arbol(hilo, raiz):
        nivel = int(resp["Nivel"])
        sangria = 38 + min(nivel - 1, 3) * 24
        padre = por_id.get(resp["IDC_Padre"])

        mostrar_comentario(
            resp["autor"],
            resp["comentario"] or "",
            sangria=sangria,
            menciona=padre["autor"] if padre else None,
        )
        _, col_boton, _ = st.columns([0.5 + min(nivel, 3) * 0.35, 1.2, 7])
        boton_responder(col_boton, resp["IDC"])
        caja_respuesta(resp["IDC"], resp["autor"], raiz, idu, idpub)
    return hilo


# ================================================================== página
ensure_db_objects()
aplicar_estilos(IG_CSS)
render_hero(
    titulo="💬 Comentarios de la Comunidad",
    subtitulo="Explora las publicaciones de AquaLife, inicia comentarios y responde directamente debajo de cada acuarista.",
    badge="COMUNIDAD AQUALIFE · HILOS EN GRAFO (NEO4J)",
)
render_sidebar()

tarea4b = importar_modulo("nosql.neo4j.tarea4b")
if tarea4b is None:
    st.error("No se encontró `nosql/neo4j/tarea4b.py` en el repositorio.")
    st.stop()

if get_neo4j() is None:
    st.error("No hay conexión disponible con Neo4j.")
    st.stop()

try:
    preparar_tabla_comentar()
    asegurar_hilos_en_neo4j()
except Exception as e:
    st.error(f"Error al preparar conversaciones: {e}")
    st.stop()

usuarios = run_query("SELECT IDU, Nombre FROM Usuario ORDER BY IDU")
if not usuarios:
    st.warning("No hay usuarios registrados en la base de datos.")
    st.stop()
nombres = {u["IDU"]: u["Nombre"] or f"Usuario #{u['IDU']}" for u in usuarios}

# Publicaciones con comentarios (las más activas primero)
publicaciones = run_query(
    """
    SELECT c.IDPub,
           u.Nombre AS autor_pub,
           COUNT(*) AS total_comentarios,
           SUM(c.IDC_Padre IS NOT NULL) AS total_respuestas
    FROM Comentar c
    JOIN Publicacion p ON c.IDPub = p.IDPub
    JOIN Usuario u ON p.IDU = u.IDU
    GROUP BY c.IDPub, u.Nombre
    ORDER BY total_respuestas DESC, total_comentarios DESC, c.IDPub DESC
    LIMIT 100
    """
)

col_usuario, col_pub = st.columns([1, 2])
idu_actual = col_usuario.selectbox("👤 Comentar como", options=list(nombres), format_func=nombres.get)

if publicaciones:
    etiquetas = {}
    for p in publicaciones:
        texto = f"Publicación #{p['IDPub']} · {p['autor_pub']} ({p['total_comentarios']} comentarios"
        if int(p["total_respuestas"]) > 0:
            texto += f", {int(p['total_respuestas'])} respuestas"
        etiquetas[p["IDPub"]] = texto + ")"

    # Como el orden de la lista cambia al comentar, recordamos la publicación elegida
    ids = list(etiquetas)
    recordada = st.session_state.get("pub_actual")
    pub_sel = col_pub.selectbox(
        "📸 Publicación",
        options=ids,
        index=ids.index(recordada) if recordada in ids else 0,
        format_func=etiquetas.get,
    )
    autor_pub = next(p["autor_pub"] for p in publicaciones if p["IDPub"] == pub_sel)
else:
    pub_sel = int(col_pub.number_input("📸 Publicación (IDPub)", min_value=1, step=1, value=59))
    autor_pub = "Acuarista AquaLife"

if pub_sel != st.session_state.get("pub_actual"):
    st.session_state.reply_to_id = None  # cambió de publicación: cerramos cajas de respuesta
st.session_state.pub_actual = pub_sel

st.markdown(
    f"""
    <div class="ig-post-header">
        <div class="ig-avatar">{html.escape(iniciales(autor_pub))}</div>
        <div>
            <div style="font-weight:700; font-size:1rem;">{html.escape(autor_pub)}</div>
            <div style="font-size:0.84rem; opacity:0.78;">Publicación #{pub_sel} · Comunidad AquaLife</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---- nuevo comentario
with st.form("form_nuevo_comentario_inicio", clear_on_submit=True):
    c_texto, c_enviar = st.columns([6, 1.4])
    texto_nuevo = c_texto.text_input(
        "Nuevo comentario",
        placeholder="Agrega un nuevo comentario a esta publicación...",
        label_visibility="collapsed",
    )
    publicar = c_enviar.form_submit_button("Publicar", type="primary")

if publicar:
    if not texto_nuevo.strip():
        st.warning("Escribe un mensaje antes de publicar.")
    elif insertar_comentario(idu_actual, pub_sel, None, texto_nuevo.strip()):
        st.session_state.reply_to_id = None
        st.rerun()

st.markdown("<hr style='margin: 0.6rem 0 0.8rem 0; opacity: 0.18;'>", unsafe_allow_html=True)

# ---- comentarios principales y sus respuestas
raices = run_query(
    """
    SELECT c.IDC, c.IDU, u.Nombre AS autor, c.comentario,
           (SELECT COUNT(*) FROM Comentar h WHERE h.IDC_Padre = c.IDC) AS respuestas_directas
    FROM Comentar c
    JOIN Usuario u ON c.IDU = u.IDU
    WHERE c.IDPub = %s AND c.IDC_Padre IS NULL
    ORDER BY respuestas_directas DESC, c.IDC DESC
    LIMIT 30
    """,
    (pub_sel,),
)

if not raices:
    st.info("Aún no hay comentarios en esta publicación. ¡Sé el primero en comentar arriba!")

hilos_vistos = []
for r in raices:
    raiz = r["IDC"]
    autor = r["autor"] or f"Usuario #{r['IDU']}"
    tiene_respuestas = r["respuestas_directas"] > 0

    # Con pocos comentarios, abrimos una vez los hilos que tienen respuestas
    if tiene_respuestas and len(raices) <= 5 and raiz not in st.session_state.auto_abiertos:
        st.session_state.auto_abiertos.add(raiz)
        st.session_state.hilos_abiertos.add(raiz)
    abierto = raiz in st.session_state.hilos_abiertos

    mostrar_comentario(autor, r["comentario"] or "")

    col_responder, col_ver, _ = st.columns([1.2, 2.2, 6])
    boton_responder(col_responder, raiz)
    if tiene_respuestas:
        col_ver.button(
            "── Ocultar respuestas" if abierto else "── Ver respuestas",
            key=f"toggle_{raiz}",
            on_click=alternar_hilo,
            args=(raiz,),
        )

    caja_respuesta(raiz, autor, raiz, idu_actual, pub_sel)

    if tiene_respuestas and abierto:
        hilos_vistos.extend(mostrar_respuestas(raiz, idu_actual, pub_sel, nombres))

    st.markdown("<hr style='margin: 0.45rem 0; opacity: 0.15;'>", unsafe_allow_html=True)

if hilos_vistos:
    with st.expander("🛠️ Ver datos técnicos del grafo (Neo4j)"):
        columnas = ["Nivel", "IDC", "IDC_Padre", "IDU", "autor", "comentario"]
        st.dataframe(pd.DataFrame(hilos_vistos)[columnas], hide_index=True)

render_footer()