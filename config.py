import os
from dotenv import load_dotenv

load_dotenv()


def get_env(name: str) -> str:
    value = os.getenv(name)

    if not value:
        raise RuntimeError(f"Variable de entorno no configurada: {name}")

    return value


def get_database_settings() -> dict[str, str]:
    return {
        "server": get_env("DB_SERVER"),
        "database": get_env("DB_NAME"),
        "uid": get_env("DB_USER"),
        "pwd": get_env("DB_PASSWORD")
    }


MIN_FACE_SIMILARITY = 0.55


def get_face_similarity_threshold() -> float:
    try:
        threshold = float(os.getenv("FACE_SIMILARITY_THRESHOLD", str(MIN_FACE_SIMILARITY)))
    except ValueError:
        threshold = 0.0

    if not 0.0 < threshold <= 1.0:
        raise ValueError("FACE_SIMILARITY_THRESHOLD debe ser mayor que 0 y menor o igual a 1.")

    return max(threshold, MIN_FACE_SIMILARITY)


AZURE_FACE_ENDPOINT = get_env("AZURE_FACE_ENDPOINT")
AZURE_FACE_KEY = get_env("AZURE_FACE_KEY")

CAMERA_INDEX = 0

APP_TITLE = "Control de acceso"
APP_WIDTH = 1180
APP_HEIGHT = 760
