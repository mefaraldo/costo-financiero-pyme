"""Simula la historia de renegociaciones de la pyme para poblar la SCD2.

Aplica los cambios en la base de la pyme uno por uno y, después de cada uno,
sincroniza Redshift y reconstruye el modelo, como si el DAG hubiera corrido ese día.
"""

from costos_pyme.carga import reemplazar_tabla
from costos_pyme.modelo import construir_modelo
from costos_pyme.pyme import conectar_pyme, extraer_lineas_credito

CAMBIOS = [
    ("La pyme renegocia el adelanto con el Banco A", 1, "tna_pactada", 44.00, "2026-08-01"),
    ("El Banco A mejora el descuento de cheques", 2, "tna_pactada", 29.50, "2026-09-01"),
    ("El Banco B amplía el límite del documento a sola firma", 3, "limite", 25000000, "2026-10-01"),
]


def sincronizar() -> None:
    """Copia la foto actual de la libreta a Redshift y actualiza la SCD2 y los marts."""
    reemplazar_tabla(extraer_lineas_credito(), "raw_lineas_credito")
    construir_modelo()


def aplicar_cambio(linea_id: int, columna: str, valor, fecha: str) -> None:
    """Hace en la libreta de la pyme lo que haría el contador: pisa el valor viejo."""
    conexion = conectar_pyme()
    try:
        cursor = conexion.cursor()
        cursor.execute(
            f"UPDATE lineas_credito SET {columna} = %s, actualizado = %s WHERE linea_id = %s",
            (valor, fecha, linea_id),
        )
        conexion.commit()
    finally:
        conexion.close()


if __name__ == "__main__":
    print("2026-03-01: estado inicial")
    sincronizar()
    for descripcion, linea_id, columna, valor, fecha in CAMBIOS:
        print(f"{fecha}: {descripcion}")
        aplicar_cambio(linea_id, columna, valor, fecha)
        sincronizar()
    print("Listo: la historia quedó guardada en dim_linea_credito")