from collections.abc import Sequence
from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime, timezone

import numpy as np

from database.connection import open_connection
from diagnostics import log_reference_status
from services.recognition_service import (
    EMBEDDING_SIZE, FACE_REFERENCE_VERSION, InvalidEmbeddingError, RecognitionService
)


EMBEDDING_DTYPE = np.dtype("<f4")
USER_SELECT = """
    SELECT UserId, UserCode, FullName, FaceEmbedding, ModelVersion, AccessAllowed, RegisteredAt
    FROM dbo.Users
"""
REFERENCE_SELECT = "SELECT FaceEmbedding, ModelVersion FROM dbo.Users WHERE UserId = ?"


class ReferencePersistenceError(RuntimeError):
    pass


@dataclass(frozen=True, eq=False)
class User:
    user_id: int
    code: str
    full_name: str
    embedding: np.ndarray = field(repr=False)
    model_version: str
    access_allowed: bool
    registered_at: datetime


@dataclass(frozen=True)
class UserSummary:
    user_id: int
    code: str
    full_name: str
    access_allowed: bool
    registered_at: datetime
    model_version: str


class UserRepository:
    def list_users(self, search: str = "") -> list[UserSummary]:
        term = search.strip()
        with open_connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                """SELECT UserId, UserCode, FullName, AccessAllowed, RegisteredAt, ModelVersion
                   FROM dbo.Users
                   WHERE ? = N'' OR CHARINDEX(?, UserCode) > 0 OR CHARINDEX(?, FullName) > 0
                   ORDER BY FullName, UserCode""",
                term, term, term
            )
            return [
                UserSummary(row[0], row[1], row[2], bool(row[3]), row[4].replace(tzinfo=timezone.utc), row[5])
                for row in cursor.fetchall()
            ]

    def register(
        self,
        code: str,
        full_name: str,
        embedding: Sequence[float] | np.ndarray,
        model_version: str,
        *,
        access_allowed: bool = False
    ) -> int:
        reference = self._reference_values(embedding, model_version)
        user_id = self._write_reference(
            """INSERT INTO dbo.Users (UserCode, FullName, FaceEmbedding, ModelVersion, AccessAllowed)
               OUTPUT INSERTED.UserId
               VALUES (?, ?, ?, ?, ?)""",
            (code.strip(), full_name.strip(), *reference, access_allowed),
            reference
        )
        if user_id is None:
            raise ReferencePersistenceError("No se pudo confirmar el registro del usuario.")

        return user_id

    def get_by_id(self, user_id: int) -> User | None:
        row = self._execute_returning_one(USER_SELECT + "WHERE UserId = ?", (user_id,))
        return self._to_user(row) if row is not None else None

    def get_by_code(self, code: str) -> User | None:
        row = self._execute_returning_one(USER_SELECT + "WHERE UserCode = ?", (code.strip(),))
        return self._to_user(row) if row is not None else None

    def update(self, user_id: int, code: str, full_name: str) -> bool:
        row = self._execute_returning_one(
            """UPDATE dbo.Users SET UserCode = ?, FullName = ?
               OUTPUT INSERTED.UserId WHERE UserId = ?""",
            (code.strip(), full_name.strip(), user_id)
        )
        return row is not None

    def update_embedding(
        self, user_id: int, embedding: Sequence[float] | np.ndarray, model_version: str
    ) -> bool:
        reference = self._reference_values(embedding, model_version)
        user_id = self._write_reference(
            """UPDATE dbo.Users SET FaceEmbedding = ?, ModelVersion = ?
               OUTPUT INSERTED.UserId WHERE UserId = ?""",
            (*reference, user_id),
            reference
        )
        return user_id is not None

    def _write_reference(self, statement, parameters, reference) -> int | None:
        with closing(open_connection()) as connection:
            with connection.cursor() as cursor:
                cursor.execute(statement, *parameters)
                row = cursor.fetchone()
            if row is None:
                return None
            connection.commit()

        user_id = row[0]
        stored = self._execute_returning_one(REFERENCE_SELECT, (user_id,))
        if stored is None or (stored[0], stored[1]) != reference:
            log_reference_status("Guardar referencia", FACE_REFERENCE_VERSION, "lectura de confirmación distinta")
            raise ReferencePersistenceError("No se pudo confirmar que la referencia facial quedó actualizada.")

        log_reference_status("Guardar referencia", FACE_REFERENCE_VERSION, "escritura confirmada")
        return user_id

    def set_access(self, user_id: int, access_allowed: bool) -> bool:
        row = self._execute_returning_one(
            """UPDATE dbo.Users SET AccessAllowed = ?
               OUTPUT INSERTED.UserId WHERE UserId = ?""",
            (access_allowed, user_id)
        )
        return row is not None

    def delete(self, user_id: int) -> bool:
        row = self._execute_returning_one(
            "DELETE FROM dbo.Users OUTPUT DELETED.UserId WHERE UserId = ?", (user_id,)
        )
        return row is not None

    @staticmethod
    def _execute_returning_one(sql, parameters):
        with open_connection() as connection, connection.cursor() as cursor:
            cursor.execute(sql, *parameters)
            return cursor.fetchone()

    @staticmethod
    def _reference_values(embedding: Sequence[float] | np.ndarray, model_version: str) -> tuple[bytes, str]:
        if model_version != FACE_REFERENCE_VERSION:
            raise ReferencePersistenceError("Vuelve a generar la referencia con la versión actual de la aplicación.")

        encoded = RecognitionService.normalize_embedding(embedding).astype(EMBEDDING_DTYPE).tobytes()
        return encoded, FACE_REFERENCE_VERSION

    @staticmethod
    def _to_user(row) -> User:
        stored_embedding = row[3]
        if (not isinstance(stored_embedding, (bytes, bytearray, memoryview))
                or memoryview(stored_embedding).nbytes != EMBEDDING_SIZE * EMBEDDING_DTYPE.itemsize):
            raise InvalidEmbeddingError("El tamaño del vector almacenado no es válido")
        embedding = np.frombuffer(stored_embedding, dtype=EMBEDDING_DTYPE)

        return User(
            user_id=row[0],
            code=row[1],
            full_name=row[2],
            embedding=RecognitionService.normalize_embedding(embedding).astype(np.float32),
            model_version=row[4],
            access_allowed=bool(row[5]),
            registered_at=row[6].replace(tzinfo=timezone.utc)
        )
