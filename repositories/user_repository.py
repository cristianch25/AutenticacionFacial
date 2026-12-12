from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone

import numpy as np

from database.connection import open_connection
from services.recognition_service import EMBEDDING_SIZE


EMBEDDING_DTYPE = np.dtype("<f4")
USER_SELECT = """
    SELECT UserId, UserCode, FullName, FaceEmbedding, ModelVersion, AccessAllowed, RegisteredAt
    FROM dbo.Users
"""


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


class UserRepository:
    def list_users(self, search: str = "") -> list[UserSummary]:
        term = search.strip()
        with open_connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                """SELECT UserId, UserCode, FullName, AccessAllowed, RegisteredAt
                   FROM dbo.Users
                   WHERE ? = N'' OR CHARINDEX(?, UserCode) > 0 OR CHARINDEX(?, FullName) > 0
                   ORDER BY FullName, UserCode""",
                term, term, term
            )
            return [
                UserSummary(row[0], row[1], row[2], bool(row[3]), row[4].replace(tzinfo=timezone.utc))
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
        row = self._execute_returning_one(
            """INSERT INTO dbo.Users (UserCode, FullName, FaceEmbedding, ModelVersion, AccessAllowed)
               OUTPUT INSERTED.UserId
               VALUES (?, ?, ?, ?, ?)""",
            (
                code.strip(), full_name.strip(), self._encode_embedding(embedding),
                model_version.strip(), access_allowed
            )
        )
        return row[0]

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
        row = self._execute_returning_one(
            """UPDATE dbo.Users SET FaceEmbedding = ?, ModelVersion = ?
               OUTPUT INSERTED.UserId WHERE UserId = ?""",
            (self._encode_embedding(embedding), model_version.strip(), user_id)
        )
        return row is not None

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
    def _encode_embedding(embedding: Sequence[float] | np.ndarray) -> bytes:
        vector = np.asarray(embedding, dtype=EMBEDDING_DTYPE)
        if vector.shape != (EMBEDDING_SIZE,) or not np.isfinite(vector).all() or not vector.any():
            raise ValueError("Se requiere un vector biométrico válido y distinto de cero")

        return vector.tobytes()

    @staticmethod
    def _to_user(row) -> User:
        return User(
            user_id=row[0],
            code=row[1],
            full_name=row[2],
            embedding=np.frombuffer(row[3], dtype=EMBEDDING_DTYPE).copy(),
            model_version=row[4],
            access_allowed=bool(row[5]),
            registered_at=row[6].replace(tzinfo=timezone.utc)
        )
