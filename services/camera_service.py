import cv2

from config import CAMERA_INDEX


class CameraService:

    def __init__(self):
        self.camera = None

    def start(self):
        if self.camera is not None:
            return

        self.camera = cv2.VideoCapture(
            CAMERA_INDEX,
            cv2.CAP_DSHOW
        )

        if not self.camera.isOpened():
            self.stop()
            raise RuntimeError("No se pudo acceder a la cámara.")

    def get_frame(self):
        if self.camera is None:
            raise RuntimeError("La cámara no está iniciada.")

        success, frame = self.camera.read()

        if not success:
            raise RuntimeError("No se pudo obtener la imagen.")

        return frame

    def stop(self):
        if self.camera is not None:
            self.camera.release()
            self.camera = None
