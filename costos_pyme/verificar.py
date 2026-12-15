"""Muestra un resumen de lo cargado en Redshift (para verificar el pipeline)."""

import pandas as pd

from costos_pyme.carga import nombre_completo
from costos_pyme.redshift import conectar

TABLAS = ["raw_cotizaciones", "raw_tasas_pyme", "raw_inflacion"]

if __name__ == "__main__":
    conexion = conectar()
    try:
        cursor = conexion.cursor()
        for tabla in TABLAS:
            try:
                cursor.execute(
                    f"SELECT COUNT(*), MIN(fecha), MAX(fecha) FROM {nombre_completo(tabla)}"
                )
                filas, desde, hasta = cursor.fetchone()
                print(f"{tabla:20} {filas:5} filas   desde {desde}   hasta {hasta}")
            except Exception:
                conexion.rollback()
                print(f"{tabla:20} (todavía no existe)")

        print("\nÚltimas cotizaciones del dólar:")
        cursor.execute(
            f"SELECT fecha, codigo_moneda, tipo_cotizacion "
            f"FROM {nombre_completo('raw_cotizaciones')} ORDER BY fecha DESC, codigo_moneda LIMIT 6"
        )
        for fila in cursor.fetchall():
            print("  ", fila)
        
        print("\nMart de tasa real (últimos 3 meses):")
        cursor.execute(
            f"SELECT periodo, id_serie, tna, tem, inflacion_mensual, "
            f"tasa_real_mensual, devaluacion_mensual, semaforo "
            f"FROM {nombre_completo('mart_tasa_real')} "
            f"ORDER BY periodo DESC, id_serie LIMIT 9"
        )
        columnas = [c[0] for c in cursor.description]
        print(pd.DataFrame(cursor.fetchall(), columns=columnas).to_string(index=False))
        
        print("\nHistoria de las líneas de crédito (SCD2):")
        cursor.execute(
            f"SELECT linea_id, tipo, limite, tna_pactada, vigente_desde, vigente_hasta, es_actual "
            f"FROM {nombre_completo('dim_linea_credito')} ORDER BY linea_id, vigente_desde"
        )
        columnas = [c[0] for c in cursor.description]
        print(pd.DataFrame(cursor.fetchall(), columns=columnas).to_string(index=False))

        print("\nLa pyme vs. el mercado (último mes con datos):")
        cursor.execute(
            f"SELECT periodo, tipo, tna_pactada, tna_mercado, spread_vs_mercado, "
            f"tasa_real_pyme, recomendacion "
            f"FROM {nombre_completo('mart_lineas_pyme')} "
            f"WHERE periodo = (SELECT MAX(periodo) FROM {nombre_completo('mart_lineas_pyme')}) "
            f"ORDER BY linea_id"
        )
        columnas = [c[0] for c in cursor.description]
        print(pd.DataFrame(cursor.fetchall(), columns=columnas).to_string(index=False))
    finally:
        conexion.close()