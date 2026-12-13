from azure.ai.vision.face import FaceClient
from azure.core.credentials import AzureKeyCredential
from azure.ai.vision.face.models import (
    FaceAttributeTypeRecognition04,
    FaceDetectionModel,
    FaceRecognitionModel
)

from config import AZURE_FACE_ENDPOINT, AZURE_FACE_KEY


class FaceService:

    def __init__(self):
        self.client = FaceClient(
            AZURE_FACE_ENDPOINT,
            AzureKeyCredential(AZURE_FACE_KEY)
        )

    def detect_faces(self, image: bytes):
        return self.client.detect(
            image_content=image,
            detection_model=FaceDetectionModel.DETECTION03,
            recognition_model=FaceRecognitionModel.RECOGNITION04,
            return_face_id=False,
            return_face_landmarks=True,
            return_face_attributes=[FaceAttributeTypeRecognition04.QUALITY_FOR_RECOGNITION],
            connection_timeout=5,
            read_timeout=15,
            retry_total=0
        )

    def close(self):
        self.client.close()
