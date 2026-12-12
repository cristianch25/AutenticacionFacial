from functools import partial
import tkinter as tk
from tkinter import ttk

from services.authentication_service import AuthenticationResult, AuthenticationService
from views.background_task import BackgroundTask
from views.image_source import BACKGROUND, ERROR, PANEL, SUCCESS, TEXT, ImagePreview, ImageSource


PANEL_SIZE = (420, 280)


class AuthenticationView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=BACKGROUND)
        self.authentication = AuthenticationService()
        self.task = BackgroundTask(self)

        panels = tk.Frame(self, bg=BACKGROUND)
        panels.pack(pady=(10, 8))
        self.processed_preview = self.create_panel(panels, "Imagen procesada")
        original_preview = self.create_panel(panels, "Imagen original")

        form = tk.Frame(self, bg=BACKGROUND)
        form.pack()
        tk.Label(form, text="Código de usuario", bg=BACKGROUND, fg=TEXT).pack(side="left", padx=8)
        self.user_code = tk.StringVar(self)
        self.code_field = ttk.Entry(form, width=24, textvariable=self.user_code)
        self.code_field.pack(side="left")
        self.code_field.bind("<Return>", lambda event: self.authenticate())

        buttons = tk.Frame(self, bg=BACKGROUND)
        buttons.pack(pady=10)
        self.source = ImageSource(buttons, original_preview, self.source_changed, self.set_status)
        self.authenticate_button = ttk.Button(
            buttons, text="Autenticar", command=self.authenticate, state="disabled"
        )
        self.authenticate_button.pack(side="left", padx=5)

        result_panel = tk.Frame(self, bg=PANEL, pady=7)
        result_panel.pack(fill="x", padx=30, pady=(0, 12))
        self.result_title = tk.Label(result_panel, bg=PANEL, font=("Segoe UI", 13, "bold"))
        self.result_title.pack()
        self.status = tk.Label(
            result_panel, bg=PANEL, fg=TEXT, font=("Segoe UI", 11), wraplength=850,
            text="Ingresa tu código y selecciona una fotografía o una captura."
        )
        self.status.pack(fill="x", padx=8)
        self.user_code.trace_add("write", self.code_changed)

    def create_panel(self, parent, title):
        panel = tk.Frame(parent, bg=PANEL)
        panel.pack(side="left", padx=12)
        tk.Label(panel, text=title, bg=PANEL, fg="white", font=("Segoe UI", 11, "bold")).pack(pady=7)
        preview = ImagePreview(panel, PANEL_SIZE)
        preview.pack(padx=10, pady=(0, 10))
        return preview

    def set_status(self, message, color=TEXT):
        self.result_title.configure(text="")
        self.status.configure(text=message, fg=color)

    def code_changed(self, *_args):
        self.clear_result("El código cambió. Pulsa Autenticar para verificar el acceso.")

    def clear_result(self, message):
        if self.result_title.cget("text"):
            self.processed_preview.clear()
            self.set_status(message)

    def source_changed(self):
        self.processed_preview.clear()
        self.update_controls()

    def update_controls(self):
        available = not self.task.busy
        self.source.set_enabled(available)
        self.code_field.configure(state="normal" if available else "disabled")
        can_authenticate = available and self.source.image is not None
        self.authenticate_button.configure(state="normal" if can_authenticate else "disabled")

    def authenticate(self):
        if self.task.busy:
            return

        code = self.user_code.get().strip()
        image = self.source.image
        if not code:
            self.set_status("Ingresa el código del usuario.", ERROR)
            self.code_field.focus_set()
            return
        if image is None:
            self.set_status("Selecciona una fotografía o activa la cámara.", ERROR)
            return

        self.source.stop_camera()
        self.processed_preview.clear()
        self.task.start(
            partial(self.authentication.authenticate, code, image), self.show_result, self.show_error
        )
        self.set_status("Verificando identidad y permiso de acceso…")
        self.update_controls()

    def show_result(self, result: AuthenticationResult):
        self.update_controls()
        if result.processed_image is not None:
            self.processed_preview.show(result.processed_image)

        self.result_title.configure(
            text="ACCESO PERMITIDO" if result.allowed else "ACCESO NO PERMITIDO",
            fg=SUCCESS if result.allowed else ERROR
        )
        identity = f"Código {result.code}"
        if result.full_name:
            identity = f"{result.full_name} · {identity}"

        self.status.configure(text=f"{identity}\n{result.reason}", fg=TEXT)

    def show_error(self, _error):
        self.show_result(AuthenticationResult(
            code=self.user_code.get().strip(), reason="No se pudo completar la autenticación."
        ))

    def close(self):
        self.source.stop_camera()
        self.task.close()
