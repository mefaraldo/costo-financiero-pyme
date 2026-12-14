"""Tests de la lectura de los scripts SQL del modelo."""

from costos_pyme import modelo


def test_reemplaza_el_esquema_en_todas_las_sentencias():
    sentencias = modelo.leer_sentencias("mi_esquema")
    assert sentencias
    assert all("{esquema}" not in s for s in sentencias)
    assert '"mi_esquema".dim_serie' in sentencias[0]


def test_el_mart_se_construye_al_final():
    sentencias = modelo.leer_sentencias("mi_esquema")
    assert "mart_tasa_real" in sentencias[-1]