import tkinter as tk
from tkinter import filedialog, ttk

import cv2
from PIL import Image, ImageTk

from services.camera_service import CameraService
from services.image_service import ImageService


BACKGROUND = "#111827"
PANEL = "#1e293b"
TEXT = "#cbd5e1"
ERROR = "#ef4444"
SUCCESS = "#22c55e"


class ImagePreview(tk.Frame):
    def __init__(self, parent, size):
        super().__init__(parent, width=size[0], height=size[1], bg="#0f172a")
        self.size = size
        self.pack_propagate(False)
        self.label = tk.Label(self, bg="#0f172a", fg="#94a3b8", text="Sin imagen")
        self.label.pack(fill="both", expand=True)

    def show(self, image):
        preview = image.copy()
        preview.thumbnail(self.size)
        self.label.image = ImageTk.PhotoImage(preview, master=self)
        self.label.configure(image=self.label.image, text="")

    def clear(self):
        self.label.configure(image="", text="Sin imagen")
        self.label.image = None


class ImageSource:
    def __init__(self, parent, preview, on_change, set_status):
        self.parent = parent
        self.preview = preview
        self.on_change = on_change
        self.set_status = set_status
        self.camera = CameraService()
        self.camera_job = None
        self.image = None

        self.camera_button = ttk.Button(parent, text="Activar cámara", command=self.toggle_camera)
        self.camera_button.pack(side="left", padx=5)
        self.load_button = ttk.Button(parent, text="Cargar fotografía", command=self.load_photo)
        self.load_button.pack(side="left", padx=5)

    def toggle_camera(self):
        if self.camera_job is not None:
            self.stop_camera()
            self.set_status("Cámara desactivada. La última imagen sigue disponible.")
            return

        try:
            self.camera.start()
            image = self.read_frame()
        except (RuntimeError, cv2.error):
            self.stop_camera()
            self.set_status("Cámara no disponible. Puedes cargar una fotografía.", ERROR)
            return

        self.set_image(image)
        self.camera_button.configure(text="Desactivar cámara")
        self.camera_job = self.parent.after(30, self.update_camera)
        self.set_status("Cámara activa. Se usará la imagen que se muestra al ejecutar la acción.")

    def read_frame(self):
        return ImageService.from_camera(self.camera.get_frame())

    def update_camera(self):
        self.camera_job = None
        try:
            self.image = self.read_frame()
        except (RuntimeError, cv2.error):
            self.stop_camera()
            self.set_status("Se interrumpió la cámara. Puedes cargar una fotografía.", ERROR)
            return

        self.preview.show(self.image)
        self.camera_job = self.parent.after(30, self.update_camera)

    def stop_camera(self):
        if self.camera_job is not None:
            self.parent.after_cancel(self.camera_job)
            self.camera_job = None

        self.camera.stop()
        self.camera_button.configure(text="Activar cámara")

    def load_photo(self):
        path = filedialog.askopenfilename(
            parent=self.parent,
            title="Seleccionar fotografía",
            filetypes=[("Fotografías", ("*.jpg", "*.jpeg", "*.png", "*.bmp"))]
        )
        if not path:
            return

        try:
            image = ImageService.load(path)
        except (OSError, ValueError, Image.DecompressionBombError):
            self.set_status("No se pudo abrir la fotografía seleccionada.", ERROR)
            return

        self.stop_camera()
        self.set_image(image)
        self.set_status("Fotografía cargada.")

    def set_image(self, image):
        self.image = image
        self.preview.show(image)
        self.on_change()

    def clear(self):
        self.stop_camera()
        self.image = None
        self.preview.clear()
        self.on_change()

    def set_enabled(self, enabled):
        state = "normal" if enabled else "disabled"
        self.camera_button.configure(state=state)
        self.load_button.configure(state=state)
