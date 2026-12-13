import logging
from pathlib import Path
import traceback

import mssql_python
from azure.core.exceptions import AzureError


logger = logging.getLogger("autenticacion")
PROJECT_ROOT = Path(__file__).resolve().parent

SQL_HINTS = {
    40615: "El firewall de Azure SQL rechazó la IP de origen.",
    40613: "La base de datos puede estar reanudándose o temporalmente fuera de servicio.",
    18456: "Azure SQL rechazó el inicio de sesión.",
    208: "El objeto solicitado no existe en la base de datos activa.",
    258: "Se agotó el tiempo de espera de conexión.",
    2601: "El valor ya existe en un índice único.",
    2627: "Se incumplió una restricción de unicidad."
}


def configure_terminal_diagnostics() -> None:
    if not logger.handlers:
        logger.addHandler(logging.StreamHandler())
    logger.setLevel(logging.INFO)
    logger.propagate = False


def log_comparison(similarity: float, threshold: float, allowed: bool) -> None:
    logger.info(
        "[Verificación facial] similitud=%.6f | umbral=%.6f | resultado=%s",
        similarity, threshold, "ACCESO PERMITIDO" if allowed else "ACCESO NO PERMITIDO"
    )


def log_reference_status(operation: str, version: str, status: str) -> None:
    logger.info("[%s] versión de referencia esperada=%s | estado=%s", operation, version, status)


def log_failure(operation: str, phase: str, error: Exception) -> None:
    details = [type(error).__name__]
    if isinstance(error, mssql_python.Error):
        sqlstate = error.sqlstate
        if isinstance(sqlstate, str) and len(sqlstate) == 5 and sqlstate.isalnum():
            details.append(f"SQLSTATE={sqlstate}")
        if isinstance(error.native_error, int):
            details.append(f"código SQL={error.native_error}")
            hint = SQL_HINTS.get(error.native_error)
            if hint:
                details.append(hint)
        if sqlstate == "08001" and "encryption not supported on the client" in str(error).casefold():
            details.append("El controlador informó que el cifrado no está disponible en el cliente.")
    elif isinstance(error, AzureError):
        status = getattr(error, "status_code", None)
        if isinstance(status, int):
            details.append(f"HTTP={status}")

    locations = []
    for frame in traceback.extract_tb(error.__traceback__):
        path = Path(frame.filename)
        if path.is_relative_to(PROJECT_ROOT) and ".venv" not in path.parts:
            locations.append(f"{path.relative_to(PROJECT_ROOT).as_posix()}:{frame.lineno} ({frame.name})")

    if locations:
        details.append(" → ".join(locations))

    logger.error("[%s / %s] %s", operation, phase, " | ".join(details))
