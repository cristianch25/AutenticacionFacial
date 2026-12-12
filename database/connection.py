import mssql_python

from config import get_database_settings


def open_connection() -> mssql_python.Connection:
    connection = mssql_python.connect(
        **get_database_settings(),
        encrypt="yes",
        trust_server_certificate="no",
        autocommit=False,
        timeout=15
    )
    connection.timeout = 30
    return connection
