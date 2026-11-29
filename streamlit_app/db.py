import importlib
import re
import sys
from pathlib import Path

import mysql.connector
import pymongo
import streamlit as st
from mysql.connector import Error
from neo4j import GraphDatabase

# Raíz del repo (streamlit_app/db.py → parents[1])
repo_root = Path(__file__).resolve().parents[1]


PROCEDURE_SQL = "sql/procedures/3g_procedimiento_almacenado_para_análisis_de_actividad_de_usuario.sql"
TRIGGER_SQL = "sql/triggers/3f_auditoria_precios.sql"

MYSQL_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "root",
    "database": "AquaLife",
    "buffered": True,
}

MONGO_URI = "mongodb://admin:password@localhost:27017/?authSource=admin"
MONGO_DATABASE = "AquaLife"

NEO4J_URI = "bolt://localhost:7687"
NEO4J_USER = "neo4j"
NEO4J_PASSWORD = "password"


# conexiones
@st.cache_resource
def get_mysql():
    try:
        return mysql.connector.connect(**MYSQL_CONFIG)
    except Error as e:
        st.error(f"MySQL: {e}")
        return None


@st.cache_resource
def get_mongo():
    """Devuelve la base de datos de Mongo o None (hace un ping)."""
    try:
        client = pymongo.MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
        client.admin.command("ping")
        return client[MONGO_DATABASE]
    except Exception as e:
        st.error(f"MongoDB: {e}")
        return None


@st.cache_resource
def get_neo4j():
    try:
        driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        driver.verify_connectivity()
        return driver
    except Exception as e:
        st.error(f"Neo4j: {e}")
        return None


def get_conexion():
    """Conexión MySQL viva: si se cayó, intenta reconectar."""
    conn = get_mysql()
    if conn is None:
        return None
    try:
        conn.ping(reconnect=True, attempts=3, delay=1)
        return conn
    except Error:
        get_mysql.clear()  # borra la conexión rota de la caché y abre otra
        return get_mysql()


# consultas SQL
def run_query(sql, params=None):
    """SELECT → lista de diccionarios."""
    conn = get_conexion()
    if conn is None:
        return []
    cur = conn.cursor(dictionary=True, buffered=True)
    try:
        cur.execute(sql, params or ())
        filas = cur.fetchall()
        conn.commit()  # cierra la transacción para ver siempre datos frescos
        return filas
    except Error as e:
        st.error(f"Error en consulta: {e}")
        return []
    finally:
        cur.close()


def execute(sql, params=None):
    """INSERT / UPDATE / DELETE → filas afectadas (-1 si falla)."""
    conn = get_conexion()
    if conn is None:
        return -1
    cur = conn.cursor(buffered=True)
    try:
        cur.execute(sql, params or ())
        conn.commit()
        return cur.rowcount
    except Error as e:
        conn.rollback()
        st.error(f"Error en operación: {e}")
        return -1
    finally:
        cur.close()


def call_procedure(nombre, params):
    """Llama a un procedimiento almacenado → lista de diccionarios."""
    conn = get_conexion()
    if conn is None:
        return []
    cur = conn.cursor(dictionary=True, buffered=True)
    try:
        cur.callproc(nombre, params)
        filas = []
        for resultado in cur.stored_results():
            filas.extend(resultado.fetchall())
        conn.commit()
        return filas
    except Error as e:
        st.error(f"Error en {nombre}: {e}")
        return []
    finally:
        cur.close()


def dividir_sentencias_sql(sql):
    """Parte un script en sentencias separadas por ';' (ignora comentarios
    y los ';' que estén dentro de textos entre comillas)."""
    sql = re.sub(r"/\*.*?\*/", "", sql, flags=re.S)  # comentarios /* ... */
    sql = re.sub(r"(?m)^\s*(--|#).*$", "", sql)  # líneas de comentario
    partes = re.findall(r"""(?:'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|[^;'"])+""", sql)
    return [p.strip() for p in partes if p.strip()]


def ejecutar_archivo_sql(ruta_relativa):
    """Ejecuta un .sql del repo sentencia a sentencia (salta los USE)."""
    conn = get_conexion()
    if conn is None:
        raise RuntimeError("No hay conexión disponible con MySQL.")
    sql = (repo_root / ruta_relativa).read_text(encoding="utf-8-sig")
    cur = conn.cursor()
    try:
        for sentencia in dividir_sentencias_sql(sql):
            if not sentencia.upper().startswith("USE "):
                cur.execute(sentencia)
        conn.commit()
    except Error:
        conn.rollback()
        raise
    finally:
        cur.close()


# ------------------------------------- procedure, tabla de auditoría y trigger
# Esos .sql usan DELIMITER, así que sacamos solo el CREATE que necesitamos.
PATRON_PROCEDURE = r"CREATE\s+PROCEDURE.*?\bEND\b(?=\s*(?://|\$\$|;))"
PATRON_TRIGGER = r"CREATE\s+TRIGGER.*?\bEND\b(?=\s*(?://|\$\$|;))"
PATRON_TABLA = r"CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+Historial_Precios\b.*?;"


def _extraer(ruta_relativa, patron):
    texto = (repo_root / ruta_relativa).read_text(encoding="utf-8")
    return re.search(patron, texto, re.IGNORECASE | re.DOTALL).group(0)


def ensure_db_objects():
    """Crea, si faltan, el procedure, la tabla de auditoría y el trigger."""
    if get_conexion() is None:
        return False

    procedures = [f["Name"] for f in run_query("SHOW PROCEDURE STATUS WHERE Db = 'AquaLife'")]
    tablas = [list(f.values())[0].lower() for f in run_query("SHOW TABLES")]
    triggers = [f["Trigger"] for f in run_query("SHOW TRIGGERS")]

    try:
        pendientes = []
        if "sp_analisis_usuario" not in procedures:
            pendientes.append(_extraer(PROCEDURE_SQL, PATRON_PROCEDURE))
        if "historial_precios" not in tablas:
            pendientes.append(_extraer(TRIGGER_SQL, PATRON_TABLA))
        if "trg_auditoria_precio" not in triggers:
            pendientes.append(_extraer(TRIGGER_SQL, PATRON_TRIGGER))
    except (AttributeError, OSError) as e:
        st.error(f"No se pudieron leer los objetos de la BD: {e}")
        return False

    for sentencia in pendientes:
        if execute(sentencia) == -1:
            return False
    return True


# ------------------------------------------------- módulos .py del repositorio
def importar_modulo(nombre):
    """Importa p. ej. 'nosql.mongo.tarea5'. Devuelve None si no existe."""
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    try:
        return importlib.import_module(nombre)
    except ModuleNotFoundError as e:
        if e.name and nombre.startswith(e.name):
            return None
        raise