"""Extracción y transformación de la inflación mensual (IPC Nacional, INDEC vía datos.gob.ar)."""

import pandas as pd
import requests

URL_SERIES = "https://apis.datos.gob.ar/series/api/series/"
SERIE_IPC = "148.3_INIVELNAL_DICI_M_26"  # IPC Nivel General Nacional, base dic 2016

COLUMNAS = ["fecha", "inflacion_mensual"]


def extraer_inflacion(desde: str, hasta: str) -> dict:
    """Pide la variación mensual del IPC entre dos fechas (AAAA-MM-DD)."""
    respuesta = requests.get(
        URL_SERIES,
        params={
            "ids": f"{SERIE_IPC}:percent_change",
            "start_date": desde,
            "end_date": hasta,
            "format": "json",
        },
        timeout=30,
    )
    respuesta.raise_for_status()
    return respuesta.json()


def transformar_inflacion(datos: dict) -> pd.DataFrame:
    """Convierte la respuesta en una tabla con la inflación mensual en porcentaje."""
    filas = datos.get("data") or []
    df = pd.DataFrame(filas, columns=["fecha", "variacion"])
    df = df.dropna(subset=["variacion"])

    if df.empty:
        return pd.DataFrame(columns=COLUMNAS)

    df["fecha"] = pd.to_datetime(df["fecha"]).dt.date
    df["inflacion_mensual"] = (df["variacion"] * 100).round(2)

    return df[COLUMNAS].sort_values("fecha").reset_index(drop=True)


if __name__ == "__main__":
    print(transformar_inflacion(extraer_inflacion("2026-06-01", "2026-12-10")))