"""Tests del staging en Parquet y de la preparación de la carga."""

import pandas as pd

from costos_pyme import carga


def test_sql_reemplazo_borra_la_ventana_e_inserta_las_columnas():
    borrar, insertar = carga.sql_reemplazo('"esq".raw_x', ["fecha", "valor"])
    assert borrar == 'DELETE FROM "esq".raw_x WHERE fecha BETWEEN %s AND %s'
    assert insertar == 'INSERT INTO "esq".raw_x (fecha, valor) VALUES (%s, %s)'


def test_filas_para_insertar_convierte_vacios_en_none():
    df = pd.DataFrame({"fecha": ["2026-10-01"], "valor": [float("nan")]})
    assert carga.filas_para_insertar(df, ["fecha", "valor"]) == [("2026-10-01", None)]


def test_guardar_parquet_dos_veces_no_duplica(tmp_path, monkeypatch):
    monkeypatch.setattr(carga, "DIRECTORIO_DATOS", tmp_path)
    df = pd.DataFrame({"fecha": ["2026-12-11"], "valor": [1593.0]})

    carga.guardar_parquet(df, "cotizaciones", "2026-12-11")
    ruta = carga.guardar_parquet(df, "cotizaciones", "2026-12-11")

    assert len(list(ruta.parent.glob("*.parquet"))) == 1
    assert len(pd.read_parquet(ruta)) == 1