from dataclasses import dataclass, replace

import mssql_python
from azure.core.exceptions import AzureError
from PIL import Image

from config import get_face_similarity_threshold
from diagnostics import log_failure
from repositories.user_repository import User, UserRepository
from services.image_service import ImageService
from services.recognition_service import RecognitionError, RecognitionService


@dataclass(frozen=True)
class AuthenticationResult:
    code: str
    full_name: str | None = None
    processed_image: Image.Image | None = None
    allowed: bool = False
    reason: str = ""


class AuthenticationService:
    def __init__(self):
        self.repository = UserRepository()
        self.recognition = RecognitionService()

    def authenticate(self, code: str, image: Image.Image) -> AuthenticationResult:
        code = code.strip()
        result = AuthenticationResult(code)
        if not code:
            return replace(result, reason="Ingresa el código del usuario.")

        try:
            threshold = get_face_similarity_threshold()
        except ValueError as error:
            log_failure("Autenticar usuario", "configuración", error)
            return replace(result, reason="La verificación no está disponible en este momento.")

        try:
            user = self.repository.get_by_code(code)
            if user is None:
                return replace(result, reason="El código no corresponde a un usuario registrado.")

            result = replace(result, code=user.code, full_name=user.full_name)
            issue = self._record_issue(user)
            if issue:
                return replace(result, reason=issue)

            faces, embedding = self.recognition.analyze(image)
            result = replace(result, processed_image=ImageService.mark_faces(image, faces))
            if not faces:
                return replace(result, reason="No se detectó ningún rostro en la imagen.")
            if len(faces) > 1:
                return replace(result, reason="Se detectaron varios rostros. Usa una imagen con un solo rostro.")
            if embedding is None:
                return replace(result, reason="No se pudo leer el rostro. Prueba con otra imagen.")

            # La referencia y el permiso pueden cambiar mientras Azure analiza la imagen.
            current_user = self.repository.get_by_code(code)
            if current_user is None or current_user.user_id != user.user_id:
                return replace(result, reason="El registro cambió durante la verificación. Vuelve a intentarlo.")

            result = replace(result, code=current_user.code, full_name=current_user.full_name)
            issue = self._record_issue(current_user)
            if issue:
                return replace(result, reason=issue)

            try:
                similarity = self.recognition.cosine_similarity(embedding, current_user.embedding)
            except ValueError:
                return replace(result, reason="La referencia facial registrada no es válida.")

            if similarity >= threshold:
                return replace(result, allowed=True, reason="Rostro verificado y permiso de acceso vigente.")

            return replace(result, reason="El rostro no coincide con la referencia del usuario.")
        except AzureError as error:
            log_failure("Autenticar usuario", "consulta facial", error)
            return replace(result, reason="No se pudo verificar el rostro. Intenta de nuevo.")
        except RecognitionError as error:
            return replace(result, reason=str(error))
        except (mssql_python.Error, RuntimeError) as error:
            log_failure("Autenticar usuario", "consulta de usuarios", error)
            return replace(result, reason="No se pudo consultar el registro de usuarios. Intenta de nuevo.")

    def _record_issue(self, user: User) -> str | None:
        if not user.access_allowed:
            return "El usuario no tiene un permiso de acceso vigente."
        if user.model_version != self.recognition.model_version:
            return "La referencia facial requiere actualización."

        return None
