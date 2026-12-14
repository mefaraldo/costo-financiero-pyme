"""Capa de modelo (ELT): construye el esquema estrella y el data mart en Redshift con SQL."""

import os
from pathlib import Path

from costos_pyme.redshift import conectar

CARPETA_SQL = Path(__file__).parent / "sql"


def leer_sentencias(esquema: str) -> list[str]:
    """Lee los archivos .sql en orden, reemplaza {esquema} y separa las sentencias por ';'."""
    sentencias = []
    for archivo in sorted(CARPETA_SQL.glob("*.sql")):
        texto = archivo.read_text(encoding="utf-8").replace("{esquema}", f'"{esquema}"')
        sentencias += [s.strip() for s in texto.split(";") if s.strip()]
    return sentencias


def construir_modelo() -> int:
    """Ejecuta todas las sentencias en una sola transacción y devuelve cuántas ejecutó.

    Cada corrida reconstruye las tablas desde la capa raw, así que es idempotente.
    """
    sentencias = leer_sentencias(os.environ["REDSHIFT_SCHEMA"])
    conexion = conectar()
    try:
        cursor = conexion.cursor()
        for sentencia in sentencias:
            cursor.execute(sentencia)
        conexion.commit()
        return len(sentencias)
    except Exception:
        conexion.rollback()
        raise
    finally:
        conexion.close()


if __name__ == "__main__":
    print("Sentencias ejecutadas:", construir_modelo())