from collections.abc import Sequence
from functools import cached_property
from pathlib import Path

import cv2
import numpy as np
from azure.ai.vision.face.models import FaceDetectionResult
from PIL import Image

from services.face_service import FaceService
from services.image_service import ImageService


MODEL_PATH = (
    Path(__file__).resolve().parents[1] / "models" / "face_recognition_sface_2021dec.onnx"
)
EMBEDDING_SIZE = 128


class RecognitionError(RuntimeError):
    pass


class RecognitionService:
    model_version = MODEL_PATH.stem

    @cached_property
    def _recognizer(self):
        try:
            return cv2.FaceRecognizerSF.create(str(MODEL_PATH), "")
        except cv2.error as error:
            raise RecognitionError("No se pudo cargar el modelo facial SFace") from error

    def analyze(self, image: Image.Image) -> tuple[list[FaceDetectionResult], np.ndarray | None]:
        encoded_image = ImageService.encode(image)
        face_service = FaceService()
        try:
            faces = face_service.detect_faces(encoded_image)
        finally:
            face_service.close()

        if len(faces) != 1:
            return faces, None

        return faces, self.extract_embedding(image, faces[0])

    def extract_embedding(self, image: Image.Image, face: FaceDetectionResult) -> np.ndarray:
        landmarks = face.face_landmarks
        if landmarks is None:
            raise RecognitionError("Azure no devolvió los puntos necesarios para alinear el rostro")

        points = (
            landmarks.pupil_left,
            landmarks.pupil_right,
            landmarks.nose_tip,
            landmarks.mouth_left,
            landmarks.mouth_right
        )
        if any(point is None for point in points):
            raise RecognitionError("Azure devolvió puntos faciales incompletos")

        coordinates = np.array([(point.x, point.y) for point in points], dtype=np.float32)
        if not np.isfinite(coordinates).all() or len(np.unique(coordinates, axis=0)) != 5:
            raise RecognitionError("Los puntos faciales recibidos no permiten alinear el rostro")

        box = face.face_rectangle
        # SFace recibe el rectángulo seguido de los cinco puntos en coordenadas de imagen.
        face_row = np.empty((1, 14), dtype=np.float32)
        face_row[0, :4] = (box.left, box.top, box.width, box.height)
        face_row[0, 4:] = coordinates.ravel()

        try:
            aligned_face = self._recognizer.alignCrop(ImageService.to_bgr(image), face_row)
            feature = self._recognizer.feature(aligned_face)
            return self._unit_vector(feature.ravel()).astype(np.float32)
        except (cv2.error, ValueError) as error:
            raise RecognitionError("No se pudo generar el vector biométrico del rostro") from error

    @classmethod
    def cosine_similarity(
        cls, embedding: Sequence[float] | np.ndarray, reference: Sequence[float] | np.ndarray
    ) -> float:
        vector = cls._unit_vector(embedding)
        reference_vector = cls._unit_vector(reference)
        return float(np.clip(np.dot(vector, reference_vector), -1.0, 1.0))

    @staticmethod
    def _unit_vector(values: Sequence[float] | np.ndarray) -> np.ndarray:
        vector = np.asarray(values, dtype=np.float64)
        if vector.shape != (EMBEDDING_SIZE,) or not np.isfinite(vector).all():
            raise ValueError("El vector biométrico debe contener 128 valores finitos")

        norm = np.linalg.norm(vector)
        if not np.isfinite(norm) or norm == 0:
            raise ValueError("El vector biométrico debe tener una norma finita mayor que cero")

        return vector / norm
