from io import BytesIO

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageOps


class ImageService:
    @staticmethod
    def load(path):
        with Image.open(path, formats=("JPEG", "PNG", "BMP")) as image:
            return ImageOps.exif_transpose(image).convert("RGB")

    @staticmethod
    def from_camera(frame):
        return Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))

    @staticmethod
    def to_bgr(image):
        return cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)

    @staticmethod
    def encode(image):
        with BytesIO() as buffer:
            image.save(buffer, format="JPEG", quality=95)
            return buffer.getvalue()

    @staticmethod
    def mark_faces(image, faces):
        marked_image = image.copy()
        draw = ImageDraw.Draw(marked_image)

        for face in faces:
            rectangle = face.face_rectangle
            left = rectangle.left
            top = rectangle.top
            right = left + rectangle.width
            bottom = top + rectangle.height

            draw.rectangle((left, top, right, bottom), outline=(0, 200, 0), width=2)

        return marked_image
