"""Conexión a Redshift."""

import os

import redshift_connector


def conectar():
    """Abre una conexión a Redshift con las credenciales del entorno (.env)."""
    return redshift_connector.connect(
        host=os.environ["REDSHIFT_HOST"],
        port=int(os.environ.get("REDSHIFT_PORT", "5439")),
        database=os.environ["REDSHIFT_DB"],
        user=os.environ["REDSHIFT_USER"],
        password=os.environ["REDSHIFT_PASSWORD"],
    )


if __name__ == "__main__":
    conexion = conectar()
    try:
        cursor = conexion.cursor()
        cursor.execute("SELECT current_user, current_database()")
        print("Conectada como:", cursor.fetchone())

        esquema = os.environ.get("REDSHIFT_SCHEMA", "")
        cursor.execute(
            "SELECT COUNT(*) FROM pg_namespace WHERE nspname = %s", (esquema,)
        )
        print(f"¿Existe el esquema '{esquema}'?:", cursor.fetchone()[0] == 1)
    finally:
        conexion.close()