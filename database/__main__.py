from pathlib import Path

import mssql_python

from database.connection import open_connection


def initialize_schema() -> None:
    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    with open_connection() as connection, connection.cursor() as cursor:
        cursor.execute(schema, use_prepare=False)


def main() -> None:
    try:
        initialize_schema()
    except mssql_python.Error as error:
        raise SystemExit(
            "No se pudo inicializar la tabla de usuarios. "
            f"SQLSTATE: {error.sqlstate or 'desconocido'}, "
            f"código: {error.native_error if error.native_error is not None else 'desconocido'}."
        ) from None

    print("Esquema de usuarios disponible en Azure SQL.")


if __name__ == "__main__":
    main()
