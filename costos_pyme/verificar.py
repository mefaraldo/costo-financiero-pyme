"""Muestra un resumen de lo cargado en Redshift (para verificar el pipeline)."""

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
    finally:
        conexion.close()