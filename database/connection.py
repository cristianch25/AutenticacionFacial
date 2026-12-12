from math import ceil
from time import monotonic, sleep

import mssql_python

from config import get_database_settings


LOGIN_TIMEOUT = 60
RETRY_WINDOW = 80
RETRY_DELAYS = (10, 20, 35)
TRANSIENT_CODES = {64, 121, 258, 10053, 10054, 10060, 40197, 40501, 40613, 49918, 49919, 49920}
TRANSIENT_STATES = {"HYT00", "HYT01", "08S01"}


def _is_transient(error: mssql_python.Error) -> bool:
    return error.native_error in TRANSIENT_CODES or (
        error.native_error in (None, 0) and error.sqlstate in TRANSIENT_STATES
    )


def open_connection() -> mssql_python.Connection:
    settings = get_database_settings()
    deadline = monotonic() + RETRY_WINDOW
    for delay in (*RETRY_DELAYS, None):
        timeout = min(LOGIN_TIMEOUT, max(1, ceil(deadline - monotonic())))
        try:
            connection = mssql_python.connect(
                **settings,
                encrypt="yes",
                trust_server_certificate="no",
                autocommit=False,
                timeout=timeout
            )
        except mssql_python.Error as error:
            if delay is None or not _is_transient(error) or monotonic() + delay >= deadline:
                raise

            sleep(delay)
            if monotonic() >= deadline:
                raise
        else:
            break

    connection.timeout = 30
    return connection
