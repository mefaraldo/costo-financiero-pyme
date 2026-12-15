"""Extracción de la base simulada de la pyme (PostgreSQL)."""

import os

import pandas as pd

COLUMNAS = ["linea_id", "banco", "tipo", "id_serie_bcra", "limite", "tna_pactada", "actualizado"]


def conectar_pyme():
    """Abre una conexión a la base de la pyme con los datos del entorno (.env)."""
    import psycopg2  # viene instalado en la imagen de Airflow

    return psycopg2.connect(
        host=os.environ["PYME_DB_HOST"],
        dbname=os.environ["PYME_DB_NAME"],
        user=os.environ["PYME_DB_USER"],
        password=os.environ["PYME_DB_PASSWORD"],
    )


def extraer_lineas_credito() -> pd.DataFrame:
    """Devuelve el estado actual de las líneas de crédito de la pyme."""
    conexion = conectar_pyme()
    try:
        cursor = conexion.cursor()
        cursor.execute(f"SELECT {', '.join(COLUMNAS)} FROM lineas_credito ORDER BY linea_id")
        return pd.DataFrame(cursor.fetchall(), columns=COLUMNAS)
    finally:
        conexion.close()


if __name__ == "__main__":
    print(extraer_lineas_credito())