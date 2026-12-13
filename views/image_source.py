from pathlib import Path
import tkinter as tk
from tkinter import filedialog

import cv2
from PIL import Image, ImageOps, ImageTk

from services.camera_service import CameraService
from services.image_service import ImageService
from views.theme import BORDER, ERROR, FONT, INSET, MUTED, button, colors, icon_image, label


class ImagePreview(tk.Frame):
    def __init__(self, parent, placeholder, *, height=135, icon="image", enlarge=False):
        super().__init__(parent, height=height, highlightthickness=1)
        colors(self, bg=INSET, highlightbackground=BORDER)
        self.placeholder = placeholder
        self.enlarge = enlarge
        self.empty_icon = icon_image(self, icon, MUTED, size=32)
        self.image = None
        self.pack_propagate(False)
        self.label = label(
            self, bg=INSET, fg=MUTED, image=self.empty_icon, text=f"\n{placeholder}",
            compound="top", font=FONT, bd=0
        )
        self.label.pack(fill="both", expand=True)
        self.bind("<Configure>", self.render)

    def show(self, image):
        self.image = image
        self.render()

    def render(self, _event=None):
        if self.image is None:
            return
        width, height = self.winfo_width() - 4, self.winfo_height() - 4
        if min(width, height) < 1:
            return

        if self.enlarge:
            preview = ImageOps.contain(self.image, (width, height))
        else:
            preview = self.image.copy()
            preview.thumbnail((width, height))
        photo = ImageTk.PhotoImage(preview, master=self)
        self.label.configure(image=photo, text="")
        self.label.photo = photo

    def clear(self):
        self.image = None
        self.label.configure(image=self.empty_icon, text=f"\n{self.placeholder}")
        self.label.photo = None


class ImageSource:
    def __init__(self, parent, preview, on_change, set_status):
        self.parent = parent
        self.preview = preview
        self.on_change = on_change
        self.set_status = set_status
        self.camera = CameraService()
        self.camera_job = None
        self.image = None
        self._camera_preview = False
        self.photo_directory = Path.home()

        self.camera_button = button(parent, "Usar cámara", self.toggle_camera, icon="camera")
        self.camera_button.pack(side="left", padx=(0, 8))
        self.load_button = button(parent, "Cargar fotografía", self.load_photo, icon="image")
        self.load_button.pack(side="left")

    @property
    def camera_active(self):
        return self.camera_job is not None

    @property
    def can_capture(self):
        return self.camera_active or (self.image is not None and not self._camera_preview)

    def toggle_camera(self):
        if self.camera_active:
            self.stop_camera()
            self.on_change()
            self.set_status("Cámara desactivada.")
            return

        try:
            self.camera.start()
            image = self.read_frame()
        except (RuntimeError, cv2.error):
            self.clear()
            self.set_status("Cámara no disponible. Puedes cargar una fotografía.", ERROR)
            return

        self.camera_button.configure(text="Detener cámara")
        self.camera_job = self.parent.after(30, self.update_camera)
        self.set_image(image, camera_preview=True)
        self.set_status("Cámara activa. La imagen se fijará al continuar.")

    def read_frame(self):
        return ImageService.from_bgr(self.camera.get_frame())

    def update_camera(self):
        self.camera_job = None
        try:
            self.image = self.read_frame()
        except (RuntimeError, cv2.error):
            self.clear()
            self.set_status("Se interrumpió la cámara. Puedes cargar una fotografía.", ERROR)
            return

        self.preview.show(self.image)
        self.camera_job = self.parent.after(30, self.update_camera)

    def stop_camera(self):
        if self.camera_job is not None:
            self.parent.after_cancel(self.camera_job)
            self.camera_job = None

        self.camera.stop()
        self.camera_button.configure(text="Usar cámara")

    def load_photo(self):
        self.clear()
        self.set_status("Selecciona una fotografía para continuar.")
        initial_directory = self.photo_directory if self.photo_directory.is_dir() else Path.home()
        selection = filedialog.askopenfilename(
            parent=self.parent.winfo_toplevel(), title="Cargar fotografía", initialdir=str(initial_directory),
            filetypes=[("Fotografías", ("*.jpg", "*.jpeg", "*.png", "*.bmp"))]
        )
        if not selection:
            self.set_status("No se seleccionó ninguna fotografía.")
            return

        path = Path(selection)
        self.photo_directory = path.parent
        try:
            image = ImageService.load(path)
        except (OSError, ValueError, Image.DecompressionBombError):
            self.set_status("No se pudo abrir la fotografía seleccionada.", ERROR)
            return

        self.set_image(image)
        self.set_status("Fotografía cargada.")

    def set_image(self, image, *, camera_preview=False):
        self.image = image
        self._camera_preview = camera_preview
        self.preview.show(image)
        self.on_change()

    def clear(self):
        self.stop_camera()
        self.image = None
        self._camera_preview = False
        self.preview.clear()
        self.on_change()

    def take_image(self):
        if not self.can_capture:
            return None

        image = self.image
        if self.camera_active:
            try:
                image = ImageService.from_bgr(self.camera.capture_frame())
            except (RuntimeError, cv2.error):
                self.clear()
                self.set_status("No se pudo capturar una imagen nueva. Activa la cámara o carga una fotografía.", ERROR)
                return None

        self.stop_camera()
        self.image = None
        self._camera_preview = False
        self.preview.show(image)
        return image

    def set_enabled(self, enabled):
        state = "normal" if enabled else "disabled"
        self.camera_button.configure(state=state)
        self.load_button.configure(state=state)
