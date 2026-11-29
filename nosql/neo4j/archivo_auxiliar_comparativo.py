import time
import statistics
import mysql.connector
from tarea4b import obtener_hilo, get_driver
from streamlit_app.db import MYSQL_CONFIG
from neo4j import READ_ACCESS

IDC_RAIZ = 1101434     
N = 30         # repeticiones medidas

SQL_HILO = """
WITH RECURSIVE Conversacion AS (
    SELECT *, 0 AS Nivel FROM Comentar WHERE IDC = %s
    UNION ALL
    SELECT c.*, conv.Nivel + 1
    FROM Comentar c
    INNER JOIN Conversacion conv ON c.IDC_Padre = conv.IDC
)
SELECT * FROM Conversacion ORDER BY Nivel, IDC
"""

if not obtener_hilo(IDC_RAIZ):
    raise SystemExit(
        f"Neo4j no tiene el hilo IDC={IDC_RAIZ}. Ejecuta antes tarea4b.cargar().")


def medir(func, *args):
    tiempos = []
    for _ in range(3):
        func(*args)
    for _ in range(N):
        t0 = time.perf_counter()
        func(*args)
        tiempos.append((time.perf_counter() - t0) * 1000)
    return tiempos

neo_session = get_driver().session(default_access_mode=READ_ACCESS)
conn = mysql.connector.connect(**MYSQL_CONFIG)
cur = conn.cursor(dictionary=True)


def hilo_neo4j(idc):
    return obtener_hilo(idc, session=neo_session)

def hilo_mysql(idc):
    cur.execute(SQL_HILO, (idc,))
    return cur.fetchall()


for nombre, f in [("MySQL", hilo_mysql), ("Neo4j", hilo_neo4j)]:
    t = medir(f, IDC_RAIZ)
    print(f"{nombre}: media={statistics.mean(t):.2f} ms  "
            f"mediana={statistics.median(t):.2f} ms  "
            f"min={min(t):.2f}  max={max(t):.2f}  "
            f"desv={statistics.stdev(t):.2f}")


# Comprobación de que ambos devuelven lo mismo
a = [(r["IDC"], r["IDC_Padre"], r["Nivel"]) for r in hilo_mysql(IDC_RAIZ)]
b = [(r["IDC"], r["IDC_Padre"], r["Nivel"]) for r in hilo_neo4j(IDC_RAIZ)]
print("Resultados iguales:", a == b)


cur.close()
conn.close()
neo_session.close()