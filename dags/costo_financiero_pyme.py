"""DAG diario del monitor de costo financiero pyme.

Cada corrida procesa un solo día (su data_interval):
extrae el dólar del BCRA, lo guarda en Parquet (staging) y lo carga en Redshift.
"""

from datetime import timedelta

import pandas as pd
import pendulum
from airflow.sdk import dag, task
from airflow.timetables.interval import CronDataIntervalTimetable

from costos_pyme.carga import cargar_ventana, guardar_parquet
from costos_pyme.extraccion import extraer_cotizaciones, transformar_cotizaciones

ZONA = "America/Argentina/Buenos_Aires"


def fecha_local(momento) -> str:
    """Convierte un momento de Airflow (en UTC) a la fecha de Argentina, AAAA-MM-DD."""
    return momento.in_timezone(ZONA).to_date_string()


@dag(
    dag_id="costo_financiero_pyme",
    schedule=CronDataIntervalTimetable("0 0 * * *", timezone=ZONA),
    start_date=pendulum.datetime(2026, 10, 1, tz=ZONA),
    catchup=True,
    max_active_runs=2,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=2)},
    tags=["pyme", "bcra"],
)
def costo_financiero_pyme():

    @task
    def extraer_dolar(data_interval_start=None) -> str:
        """Extrae las cotizaciones del día de la corrida y las guarda en Parquet."""
        fecha = fecha_local(data_interval_start)
        df = transformar_cotizaciones(extraer_cotizaciones(fecha))
        return str(guardar_parquet(df, "cotizaciones", fecha))

    @task
    def cargar_dolar(ruta_parquet: str, data_interval_start=None) -> int:
        """Lee el Parquet del día y reemplaza ese día en Redshift."""
        fecha = fecha_local(data_interval_start)
        df = pd.read_parquet(ruta_parquet)
        return cargar_ventana(df, "raw_cotizaciones", fecha, fecha)

    cargar_dolar(extraer_dolar())


costo_financiero_pyme()