import sys
from pathlib import Path
import mysql.connector
from neo4j import GraphDatabase,READ_ACCESS

RAIZ = Path(__file__).resolve().parents[2]   
sys.path.insert(0, str(RAIZ))

from streamlit_app.db import NEO4J_URI, NEO4J_USER ,NEO4J_PASSWORD , MYSQL_CONFIG


TABLA ="Comentar"
LOTE = 3000

#Guardar driver en una variable (Se usa posteriormente en obtener_hilo)

_driver = None
def get_driver():
    global _driver
    if _driver is None:
        _driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    return _driver

def cargar():
    # Copia los comentarios de MySQL a Neo4j conservando los mismos IDC.
    conn = mysql.connector.connect(**MYSQL_CONFIG)
    cur = conn.cursor(dictionary=True)
    cur.execute(f"SELECT IDC, IDC_Padre, IDU, IDPub, comentario FROM {TABLA} ORDER BY IDC")
    rows = cur.fetchall()
    cur.close()
    conn.close()

    total = len(rows)
    

    with GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD)) as driver, driver.session() as s:
        s.run("CREATE CONSTRAINT comentario_idc IF NOT EXISTS FOR (c:Comentario) REQUIRE c.IDC IS UNIQUE")
        s.run("CREATE CONSTRAINT usuario_idu IF NOT EXISTS FOR (u:Usuario) REQUIRE u.IDU IS UNIQUE")
        s.run("CREATE CONSTRAINT publicacion_id IF NOT EXISTS FOR (p:Publicacion) REQUIRE p.IDPub IS UNIQUE")

        # Pasada 1: nodos y relaciones con usuario y publicación (por lotes)
        for i in range(0, total, LOTE):
            lote = rows[i:i + LOTE]
            s.run("""
                UNWIND $rows AS r
                MERGE (c:Comentario {IDC: r.IDC})
                SET c.comentario = r.comentario
                MERGE (u:Usuario {IDU: r.IDU})
                MERGE (p:Publicacion {IDPub: r.IDPub})
                MERGE (u)-[:ESCRIBIO]->(c)
                MERGE (c)-[:EN]->(p)
            """, rows=lote).consume()
            

        # Pasada 2: relaciones de respuesta (ya existen todos los nodos)
        con_padre = [r for r in rows if r["IDC_Padre"] is not None]
        for i in range(0, len(con_padre), LOTE):
            lote = con_padre[i:i + LOTE]
            s.run("""
                UNWIND $rows AS r
                MATCH (c:Comentario {IDC: r.IDC})
                MATCH (padre:Comentario {IDC: r.IDC_Padre})
                MATCH (c)-[:EN]->(p:Publicacion)<-[:EN]-(padre)
                MERGE (c)-[:RESPONDE_A]->(padre)
            """, rows=lote).consume()
           
    


def obtener_hilo(idc,session=None):

    # Obtener un hilo interno mediante un IDC (Lista de dicts)
    
    query = """
        MATCH path = (c:Comentario)-[:RESPONDE_A*0..]->(raiz:Comentario {IDC: $idc})
        OPTIONAL MATCH (c)-[:RESPONDE_A]->(padre:Comentario)
        MATCH (u:Usuario)-[:ESCRIBIO]->(c)
        RETURN c.IDC AS IDC, padre.IDC AS IDC_Padre, u.IDU AS IDU,
            c.comentario AS comentario, length(path) AS Nivel
        ORDER BY Nivel, IDC
    """
    if session is not None:
        return [dict(r) for r in session.run(query, idc=idc)]
    
    with get_driver().session(default_access_mode=READ_ACCESS) as s:
        return [dict(r) for r in s.run(query, idc=idc)]


