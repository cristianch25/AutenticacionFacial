from collections.abc import Sequence
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

import cv2
import numpy as np
from azure.ai.vision.face.models import FaceDetectionResult, QualityForRecognition
from PIL import Image

from services.face_service import FaceService
from services.image_service import ImageService


MODEL_PATH = (
    Path(__file__).resolve().parents[1] / "models" / "face_recognition_sface_2021dec.onnx"
)
FACE_REFERENCE_VERSION = f"{MODEL_PATH.stem}:azure03-alignment-v2"
EMBEDDING_SIZE = 128
SFACE_LANDMARKS = np.array([
    (38.2946, 51.6963), (73.5318, 51.5014), (56.0252, 71.7366),
    (41.5493, 92.3655), (70.7299, 92.2041)
], dtype=np.float32)
MIN_FACE_SIZE = 96
MIN_EYE_DISTANCE = 32
MAX_ALIGNMENT_ERROR = 8.0
UNCLEAR_FACE = "No se distinguen bien los rasgos del rostro. Prueba con otra imagen."


class RecognitionError(RuntimeError):
    pass


class InvalidEmbeddingError(ValueError):
    pass


@dataclass(frozen=True)
class FaceAnalysis:
    faces: list[FaceDetectionResult]
    embedding: np.ndarray | None = field(default=None, repr=False)
    aligned_image: Image.Image | None = field(default=None, repr=False)
    model_version: str | None = None


class RecognitionService:
    @cached_property
    def _recognizer(self):
        try:
            return cv2.FaceRecognizerSF.create(str(MODEL_PATH), "")
        except cv2.error as error:
            raise RecognitionError("La verificación facial no está disponible en este momento.") from error

    def analyze(
        self, image: Image.Image, *, enrollment: bool = False
    ) -> FaceAnalysis:
        encoded_image = ImageService.encode(image)
        face_service = FaceService()
        try:
            faces = face_service.detect_faces(encoded_image)
        finally:
            face_service.close()

        if len(faces) != 1:
            return FaceAnalysis(faces)

        face = faces[0]
        attributes = face.face_attributes
        quality = attributes.quality_for_recognition if attributes is not None else None
        acceptable = (QualityForRecognition.HIGH,) if enrollment else (
            QualityForRecognition.HIGH, QualityForRecognition.MEDIUM
        )
        if quality not in acceptable:
            raise RecognitionError("Usa una imagen frontal, nítida y bien iluminada.")

        try:
            aligned_face = self._align_face(image, face)
            feature = self._recognizer.feature(aligned_face)
            embedding = self.normalize_embedding(feature.ravel()).astype(np.float32)
            return FaceAnalysis(faces, embedding, ImageService.from_bgr(aligned_face), FACE_REFERENCE_VERSION)
        except (cv2.error, InvalidEmbeddingError) as error:
            raise RecognitionError("No se pudo leer el rostro. Prueba con otra imagen.") from error

    @staticmethod
    def _align_face(image: Image.Image, face: FaceDetectionResult) -> np.ndarray:
        box = face.face_rectangle
        width, height = image.size
        if box is None or (
            min(box.width, box.height) < MIN_FACE_SIZE
            or box.left < 0 or box.top < 0
            or box.left + box.width > width or box.top + box.height > height
        ):
            raise RecognitionError("Acerca el rostro y asegúrate de que aparezca completo en la imagen.")

        landmarks = face.face_landmarks
        if landmarks is None:
            raise RecognitionError(UNCLEAR_FACE)

        # Azure y la plantilla de SFace ordenan estos puntos de izquierda a derecha en la imagen.
        points = (
            landmarks.pupil_left,
            landmarks.pupil_right,
            landmarks.nose_tip,
            landmarks.mouth_left,
            landmarks.mouth_right
        )
        if any(point is None for point in points):
            raise RecognitionError(UNCLEAR_FACE)

        coordinates = np.array([(point.x, point.y) for point in points], dtype=np.float32)
        box_start = (box.left, box.top)
        box_end = (box.left + box.width, box.top + box.height)
        if (not np.isfinite(coordinates).all() or (coordinates < box_start).any()
                or (coordinates >= box_end).any()):
            raise RecognitionError(UNCLEAR_FACE)

        left_eye, right_eye, nose, left_mouth, right_mouth = coordinates
        eye_axis = right_eye - left_eye
        eye_distance = np.linalg.norm(eye_axis)
        if eye_distance < MIN_EYE_DISTANCE or eye_axis[0] < 0.82 * eye_distance:
            raise RecognitionError("Mira de frente y acerca el rostro a la cámara o usa otra imagen.")

        down = np.array((-eye_axis[1], eye_axis[0]))
        eye_center = (left_eye + right_eye) / 2
        mouth_center = (left_mouth + right_mouth) / 2
        if (np.dot(right_mouth - left_mouth, eye_axis) <= 0
                or not 0 < np.dot(nose - eye_center, down) < np.dot(mouth_center - eye_center, down)):
            raise RecognitionError(UNCLEAR_FACE)

        transform, _ = cv2.estimateAffinePartial2D(coordinates, SFACE_LANDMARKS, method=cv2.LMEDS)
        if transform is None or not np.isfinite(transform).all():
            raise RecognitionError(UNCLEAR_FACE)

        projected = cv2.transform(coordinates[None, :, :], transform)[0]
        if (np.linalg.norm(projected - SFACE_LANDMARKS, axis=1) > MAX_ALIGNMENT_ERROR).any():
            raise RecognitionError("El rostro está inclinado, cubierto o fuera de posición. Prueba con otra imagen.")

        return cv2.warpAffine(ImageService.to_bgr(image), transform, (112, 112), flags=cv2.INTER_LINEAR)

    @classmethod
    def cosine_similarity(
        cls, embedding: Sequence[float] | np.ndarray, reference: Sequence[float] | np.ndarray
    ) -> float:
        vector = cls.normalize_embedding(embedding)
        reference_vector = cls.normalize_embedding(reference)
        return float(np.clip(np.dot(vector, reference_vector), -1.0, 1.0))

    @staticmethod
    def normalize_embedding(values: Sequence[float] | np.ndarray) -> np.ndarray:
        try:
            vector = np.asarray(values, dtype=np.float64)
        except (TypeError, ValueError, OverflowError) as error:
            raise InvalidEmbeddingError("El vector biométrico contiene valores inválidos") from error
        if vector.shape != (EMBEDDING_SIZE,) or not np.isfinite(vector).all():
            raise InvalidEmbeddingError("El vector biométrico debe contener 128 valores finitos")

        norm = np.linalg.norm(vector)
        if not np.isfinite(norm) or norm <= np.finfo(np.float32).eps:
            raise InvalidEmbeddingError("El vector biométrico debe tener una norma válida")

        return vector / norm
