"""Staging en Parquet y carga idempotente en Redshift."""

import os
from pathlib import Path

import pandas as pd

from costos_pyme.redshift import conectar

DIRECTORIO_DATOS = Path(os.environ.get("DATA_DIR", "data"))

# Capa raw: los datos tal como salen de cada fuente, ya limpios.
TABLAS = {
    "raw_cotizaciones": """
        fecha DATE NOT NULL,
        codigo_moneda VARCHAR(5) NOT NULL,
        descripcion VARCHAR(100),
        tipo_pase DOUBLE PRECISION,
        tipo_cotizacion DOUBLE PRECISION
    """,
    "raw_tasas_pyme": """
        fecha DATE NOT NULL,
        id_variable INTEGER NOT NULL,
        serie VARCHAR(50),
        tna DOUBLE PRECISION,
        tem DOUBLE PRECISION
    """,
    "raw_inflacion": """
        fecha DATE NOT NULL,
        inflacion_mensual DOUBLE PRECISION
    """,
        "raw_lineas_credito": """
        linea_id INTEGER NOT NULL,
        banco VARCHAR(50),
        tipo VARCHAR(60),
        id_serie_bcra VARCHAR(10),
        limite DECIMAL(14, 2),
        tna_pactada DECIMAL(6, 2),
        actualizado DATE
    """,
}


def nombre_completo(tabla: str) -> str:
    """Devuelve esquema.tabla. El esquema va entre comillas porque empieza con un número."""
    esquema = os.environ["REDSHIFT_SCHEMA"]
    return f'"{esquema}".{tabla}'


def guardar_parquet(df: pd.DataFrame, nombre: str, fecha: str) -> Path:
    """Guarda el staging en data/raw/<nombre>/<fecha>.parquet, sobrescribiendo si ya existe."""
    carpeta = DIRECTORIO_DATOS / "raw" / nombre
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{fecha}.parquet"
    df.to_parquet(ruta, index=False)
    return ruta


def filas_para_insertar(df: pd.DataFrame, columnas: list[str]) -> list[tuple]:
    """Convierte la tabla en filas para el INSERT, reemplazando los valores vacíos por None."""
    datos = df[columnas].astype(object)
    datos = datos.where(pd.notna(datos), None)
    return [tuple(fila) for fila in datos.itertuples(index=False, name=None)]


def sql_reemplazo(tabla_completa: str, columnas: list[str]) -> tuple[str, str]:
    """Arma el DELETE de la ventana de fechas y el INSERT de las filas nuevas."""
    borrar = f"DELETE FROM {tabla_completa} WHERE fecha BETWEEN %s AND %s"
    marcadores = ", ".join(["%s"] * len(columnas))
    insertar = f"INSERT INTO {tabla_completa} ({', '.join(columnas)}) VALUES ({marcadores})"
    return borrar, insertar


def cargar_ventana(df: pd.DataFrame, tabla: str, desde: str, hasta: str) -> int:
    """Reemplaza en Redshift los datos entre 'desde' y 'hasta': borra y vuelve a insertar.

    Todo ocurre en una sola transacción: si algo falla, no queda nada a medias.
    Correrlo dos veces con la misma ventana deja el mismo resultado (idempotencia).
    """
    tabla_completa = nombre_completo(tabla)
    columnas = list(df.columns)
    borrar, insertar = sql_reemplazo(tabla_completa, columnas)
    filas = filas_para_insertar(df, columnas)

    conexion = conectar()
    try:
        cursor = conexion.cursor()
        cursor.execute(f"CREATE TABLE IF NOT EXISTS {tabla_completa} ({TABLAS[tabla]})")
        cursor.execute(borrar, (desde, hasta))
        if filas:
            cursor.executemany(insertar, filas)
        conexion.commit()
        return len(filas)
    except Exception:
        conexion.rollback()
        raise
    finally:
        conexion.close()

def reemplazar_tabla(df: pd.DataFrame, tabla: str) -> int:
    """Reemplaza todo el contenido de una tabla con la foto actual (por ejemplo, las líneas de crédito)."""
    tabla_completa = nombre_completo(tabla)
    columnas = list(df.columns)
    _, insertar = sql_reemplazo(tabla_completa, columnas)
    filas = filas_para_insertar(df, columnas)

    conexion = conectar()
    try:
        cursor = conexion.cursor()
        cursor.execute(f"CREATE TABLE IF NOT EXISTS {tabla_completa} ({TABLAS[tabla]})")
        cursor.execute(f"DELETE FROM {tabla_completa}")
        if filas:
            cursor.executemany(insertar, filas)
        conexion.commit()
        return len(filas)
    except Exception:
        conexion.rollback()
        raise
    finally:
        conexion.close()

def rango_a_reemplazar(df: pd.DataFrame, hasta: str) -> tuple[str, str]:
    """Devuelve el rango de fechas a reemplazar en Redshift: desde la fecha más vieja
    que trajo la API hasta 'hasta'.

    Así no se borran meses que la API no volvió a enviar (por ejemplo, el primer mes
    de la ventana de inflación, que llega vacío porque le falta el mes anterior).
    """
    if df.empty:
        return hasta, hasta
    return str(df["fecha"].min()), hasta

if __name__ == "__main__":
    from costos_pyme.extraccion import extraer_cotizaciones, transformar_cotizaciones

    fecha = "2026-12-11"
    df = transformar_cotizaciones(extraer_cotizaciones(fecha))
    print("Parquet guardado en:", guardar_parquet(df, "cotizaciones", fecha))
    print("Filas cargadas:", cargar_ventana(df, "raw_cotizaciones", fecha, fecha))

    conexion = conectar()
    try:
        cursor = conexion.cursor()
        cursor.execute(
            f"SELECT COUNT(*) FROM {nombre_completo('raw_cotizaciones')} WHERE fecha = %s",
            (fecha,),
        )
        print(f"Filas en Redshift para {fecha}:", cursor.fetchone()[0])
    finally:
        conexion.close()