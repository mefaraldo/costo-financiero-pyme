"""Tests de la transformación de inflación."""

from costos_pyme.inflacion import COLUMNAS, transformar_inflacion

DATOS_DE_PRUEBA = {
    "data": [
        ["2026-10-01", 0.0217],
        ["2026-08-01", 0.0166],
        ["2026-09-01", None],
    ]
}


def test_convierte_fraccion_a_porcentaje():
    df = transformar_inflacion(DATOS_DE_PRUEBA)
    octubre = df[df["fecha"].astype(str) == "2026-10-01"].iloc[0]
    assert octubre["inflacion_mensual"] == 2.17


def test_descarta_meses_sin_dato_y_ordena():
    df = transformar_inflacion(DATOS_DE_PRUEBA)
    assert list(df["fecha"].astype(str)) == ["2026-08-01", "2026-10-01"]


def test_sin_datos_devuelve_tabla_vacia():
    df = transformar_inflacion({"data": []})
    assert df.empty
    assert list(df.columns) == COLUMNAS