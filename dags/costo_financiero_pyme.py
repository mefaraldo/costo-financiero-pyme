"""DAG diario del monitor de costo financiero pyme.

Cada corrida:
- Dólar (diario): extrae solo el día de su data_interval.
- Tasas PyME e inflación (mensuales): extraen una ventana móvil, para capturar
  el dato del mes apenas se publica, aunque salga con atraso.
- Líneas de crédito de la pyme (PostgreSQL): copia la foto actual completa.

Todo pasa por Parquet (staging) y se carga en Redshift. Después, una tarea final
reconstruye con SQL el esquema estrella, la SCD2 y los data marts.
Re-ejecutar una corrida no duplica datos.
"""

from datetime import timedelta

import pandas as pd
import pendulum
from airflow.sdk import dag, task
from airflow.timetables.interval import CronDataIntervalTimetable

from costos_pyme.carga import cargar_ventana, guardar_parquet, rango_a_reemplazar, reemplazar_tabla
from costos_pyme.extraccion import extraer_cotizaciones, transformar_cotizaciones
from costos_pyme.inflacion import extraer_inflacion, transformar_inflacion
from costos_pyme.modelo import construir_modelo
from costos_pyme.pyme import extraer_lineas_credito
from costos_pyme.tasas import SERIES_PYME, extraer_tasa, transformar_tasa

ZONA = "America/Argentina/Buenos_Aires"
DIAS_VENTANA_TASAS = 365
DIAS_VENTANA_INFLACION = 400


def fecha_local(momento) -> str:
    """Convierte un momento de Airflow (en UTC) a la fecha de Argentina, AAAA-MM-DD."""
    return momento.in_timezone(ZONA).to_date_string()


def ventana(momento, dias: int) -> tuple[str, str]:
    """Devuelve (desde, hasta): los 'dias' anteriores al día de la corrida."""
    hasta = momento.in_timezone(ZONA)
    return hasta.subtract(days=dias).to_date_string(), hasta.to_date_string()


@dag(
    dag_id="costo_financiero_pyme",
    schedule=CronDataIntervalTimetable("0 0 * * *", timezone=ZONA),
    start_date=pendulum.datetime(2026, 10, 1, tz=ZONA),
    catchup=True,
    max_active_runs=2,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=2)},
    tags=["pyme", "bcra", "indec"],
)
def costo_financiero_pyme():

    # --- Dólar (diario) ---------------------------------------------------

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

    # --- Tasas PyME (mensual, ventana móvil) -------------------------------

    @task
    def extraer_tasas(data_interval_start=None) -> str:
        """Extrae las tres series de tasas PyME de la ventana y las guarda en Parquet."""
        desde, hasta = ventana(data_interval_start, DIAS_VENTANA_TASAS)
        tablas = [
            transformar_tasa(extraer_tasa(id_variable, desde, hasta), id_variable)
            for id_variable in SERIES_PYME
        ]
        df = pd.concat(tablas, ignore_index=True)
        return str(guardar_parquet(df, "tasas_pyme", hasta))

    @task
    def cargar_tasas(ruta_parquet: str, data_interval_start=None) -> int:
        """Reemplaza en Redshift el rango de tasas que trajo la API."""
        df = pd.read_parquet(ruta_parquet)
        desde, hasta = rango_a_reemplazar(df, fecha_local(data_interval_start))
        return cargar_ventana(df, "raw_tasas_pyme", desde, hasta)

    # --- Inflación (mensual, ventana móvil) --------------------------------

    @task
    def extraer_inflacion_mensual(data_interval_start=None) -> str:
        """Extrae la inflación mensual de la ventana y la guarda en Parquet."""
        desde, hasta = ventana(data_interval_start, DIAS_VENTANA_INFLACION)
        df = transformar_inflacion(extraer_inflacion(desde, hasta))
        return str(guardar_parquet(df, "inflacion", hasta))

    @task
    def cargar_inflacion(ruta_parquet: str, data_interval_start=None) -> int:
        """Reemplaza en Redshift el rango de inflación que trajo la API."""
        df = pd.read_parquet(ruta_parquet)
        desde, hasta = rango_a_reemplazar(df, fecha_local(data_interval_start))
        return cargar_ventana(df, "raw_inflacion", desde, hasta)

    # --- Líneas de crédito de la pyme (PostgreSQL, foto completa) -----------

    @task
    def extraer_lineas_pyme(data_interval_start=None) -> str:
        """Lee las líneas de crédito actuales de la pyme y las guarda en Parquet."""
        fecha = fecha_local(data_interval_start)
        return str(guardar_parquet(extraer_lineas_credito(), "lineas_credito", fecha))

    @task
    def cargar_lineas_pyme(ruta_parquet: str) -> int:
        """Reemplaza en Redshift la foto actual de las líneas de crédito."""
        return reemplazar_tabla(pd.read_parquet(ruta_parquet), "raw_lineas_credito")

    # --- Modelo (ELT en Redshift) -------------------------------------------

    @task
    def construir_modelo_y_mart() -> int:
        """Reconstruye con SQL en Redshift el esquema estrella y los data marts."""
        return construir_modelo()

    cargas = [
        cargar_dolar(extraer_dolar()),
        cargar_tasas(extraer_tasas()),
        cargar_inflacion(extraer_inflacion_mensual()),
        cargar_lineas_pyme(extraer_lineas_pyme()),
    ]
    cargas >> construir_modelo_y_mart()


costo_financiero_pyme()