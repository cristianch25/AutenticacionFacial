from dataclasses import dataclass, replace

import mssql_python
from azure.core.exceptions import AzureError
from PIL import Image

from config import get_face_similarity_threshold
from diagnostics import log_comparison, log_failure, log_reference_status
from repositories.user_repository import User, UserRepository
from services.image_service import ImageService
from services.recognition_service import (
    FACE_REFERENCE_VERSION, InvalidEmbeddingError, RecognitionError, RecognitionService
)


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

            analysis = self.recognition.analyze(image)
            processed_image = analysis.aligned_image
            if processed_image is None:
                processed_image = ImageService.mark_faces(image, analysis.faces)
            result = replace(result, processed_image=processed_image)
            if not analysis.faces:
                return replace(result, reason="No se detectó ningún rostro en la imagen.")
            if len(analysis.faces) > 1:
                return replace(result, reason="Se detectaron varios rostros. Usa una imagen con un solo rostro.")
            if analysis.embedding is None:
                return replace(result, reason="No se pudo leer el rostro. Prueba con otra imagen.")

            # La referencia y el permiso pueden cambiar mientras Azure analiza la imagen.
            current_user = self.repository.get_by_code(code)
            if current_user is None or current_user.user_id != user.user_id:
                return replace(result, reason="El registro cambió durante la verificación. Vuelve a intentarlo.")

            result = replace(result, code=current_user.code, full_name=current_user.full_name)
            issue = self._record_issue(current_user)
            if issue:
                return replace(result, reason=issue)

            similarity = self.recognition.cosine_similarity(analysis.embedding, current_user.embedding)
            allowed = similarity >= threshold
            log_comparison(similarity, threshold, allowed)
            if allowed:
                return replace(result, allowed=True, reason="Rostro verificado y permiso de acceso vigente.")

            return replace(result, reason="El rostro no coincide con la referencia del usuario.")
        except AzureError as error:
            log_failure("Autenticar usuario", "consulta facial", error)
            return replace(result, reason="No se pudo verificar el rostro. Intenta de nuevo.")
        except InvalidEmbeddingError as error:
            log_failure("Autenticar usuario", "lectura de la referencia", error)
            return replace(result, reason="La referencia facial registrada no es válida. Solicita su actualización.")
        except RecognitionError as error:
            log_failure("Autenticar usuario", "calidad y alineación", error)
            return replace(result, reason=str(error))
        except (mssql_python.Error, RuntimeError) as error:
            log_failure("Autenticar usuario", "consulta de usuarios", error)
            return replace(result, reason="No se pudo consultar el registro de usuarios. Intenta de nuevo.")

    @staticmethod
    def _record_issue(user: User) -> str | None:
        if not user.access_allowed:
            return "El usuario no tiene un permiso de acceso vigente."
        if user.model_version != FACE_REFERENCE_VERSION:
            log_reference_status("Recuperar referencia", FACE_REFERENCE_VERSION, "versión almacenada incompatible")
            return "La referencia facial requiere actualización."

        return None
