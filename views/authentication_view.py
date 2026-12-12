from functools import partial
import tkinter as tk
from tkinter import ttk

from services.authentication_service import AuthenticationResult, AuthenticationService
from views.background_task import BackgroundTask, LoadingIndicator
from views.image_source import ImagePreview, ImageSource
from views.theme import (
    ACCENT, BACKGROUND, BORDER, ERROR, FONT, HEADING, LABEL, MUTED, PANEL, SUCCESS, TEXT, button, icon_image, surface
)


class AuthenticationView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=BACKGROUND)
        self.authentication = AuthenticationService()
        self.result_active = False

        panels = tk.Frame(self, bg=BACKGROUND)
        panels.pack(fill="both", expand=True, pady=(14, 12))
        for column in (0, 1):
            panels.columnconfigure(column, weight=1, uniform="preview")
        panels.rowconfigure(0, weight=1)
        self.processed_preview = self.create_panel(
            panels, 0, "Imagen procesada", "Aparecerá después de la verificación", "scan"
        )
        original_preview = self.create_panel(panels, 1, "Imagen original", "Sin imagen seleccionada", "image")

        controls = surface(self, padx=15, pady=12)
        controls.pack(fill="x", pady=(0, 12))
        form = tk.Frame(controls, bg=PANEL)
        form.pack(side="left")
        tk.Label(form, text="Código de usuario", bg=PANEL, fg=TEXT, font=LABEL).pack(side="left", padx=(0, 10))
        self.user_code = tk.StringVar(self)
        self.code_field = ttk.Entry(form, width=17, textvariable=self.user_code)
        self.code_field.pack(side="left")
        self.code_field.bind("<Return>", lambda event: self.authenticate())

        self.authenticate_button = button(
            form, "Autenticar", self.authenticate, icon="scan", style="Primary.TButton", state="disabled"
        )
        self.authenticate_button.pack(side="left", padx=(8, 0))
        source_buttons = tk.Frame(controls, bg=PANEL)
        source_buttons.pack(side="right")
        self.source = ImageSource(source_buttons, original_preview, self.source_changed, self.set_status)

        self.result_panel = surface(self, padx=15, pady=11)
        self.result_panel.pack(fill="x")
        self.result_icons = {
            None: icon_image(self, "lock", ACCENT, size=25),
            True: icon_image(self, "check", SUCCESS, size=25),
            False: icon_image(self, "close", ERROR, size=25)
        }
        self.result_icon = tk.Label(self.result_panel, bg=PANEL, image=self.result_icons[None], padx=9, pady=8)
        self.result_icon.pack(side="left", anchor="n", padx=(0, 9))
        self.result_content = tk.Frame(self.result_panel, bg=PANEL)
        self.result_content.pack(side="left", fill="both", expand=True)
        self.result_title = tk.Label(self.result_content, bg=PANEL, fg=TEXT, font=HEADING, anchor="w")
        self.result_title.pack(fill="x")
        self.status = tk.Label(
            self.result_content, bg=PANEL, fg=MUTED, font=FONT, anchor="w", justify="left", wraplength=750
        )
        self.status.pack(fill="x", pady=(3, 0))
        self.result_content.bind("<Configure>", self.resize_result)
        self.task = BackgroundTask(self, LoadingIndicator(self.result_panel, self.result_content))
        self.set_status("Ingresa tu código y selecciona una fotografía o una captura.")
        self.user_code.trace_add("write", self.code_changed)

    def create_panel(self, parent, column, title, placeholder, icon):
        panel = surface(parent, padx=13, pady=12)
        panel.grid(row=0, column=column, sticky="nsew", padx=(0, 6) if column == 0 else (6, 0))
        tk.Label(panel, text=title, bg=PANEL, fg=TEXT, font=LABEL).pack(anchor="w", pady=(0, 9))
        preview = ImagePreview(panel, placeholder, height=210, icon=icon)
        preview.pack(fill="both", expand=True)
        return preview

    def resize_result(self, event):
        self.status.configure(wraplength=max(180, event.width - 6))

    def update_result_panel(self, title, message, allowed=None, notice_color=MUTED):
        background, accent = {
            None: (PANEL, ACCENT), True: ("#182720", SUCCESS), False: ("#2c2028", ERROR)
        }[allowed]
        self.result_panel.configure(bg=background, highlightbackground=accent if allowed is not None else BORDER)
        self.result_content.configure(bg=background)
        self.result_icon.configure(bg=background, image=self.result_icons[allowed])
        self.result_title.configure(bg=background, fg=accent if allowed is not None else TEXT, text=title)
        self.status.configure(bg=background, text=message, fg=notice_color)

    def set_status(self, message, color=MUTED):
        self.result_active = False
        self.update_result_panel("Resultado de acceso", message, notice_color=color)

    def code_changed(self, *_args):
        self.clear_result("El código cambió. Pulsa Autenticar para verificar el acceso.")

    def clear_result(self, message):
        if self.result_active:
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
            partial(self.authentication.authenticate, code, image), self.show_result, self.show_error,
            operation="Autenticar usuario"
        )
        self.set_status("Verificando identidad y permiso de acceso…")
        self.update_controls()

    def show_result(self, result: AuthenticationResult):
        self.update_controls()
        if result.processed_image is not None:
            self.processed_preview.show(result.processed_image)

        identity = f"Código {result.code}"
        if result.full_name:
            identity = f"{result.full_name} · {identity}"

        self.result_active = True
        self.update_result_panel(
            "ACCESO PERMITIDO" if result.allowed else "ACCESO NO PERMITIDO",
            f"{identity}\n{result.reason}", result.allowed, TEXT
        )

    def show_error(self, _error):
        self.show_result(AuthenticationResult(
            code=self.user_code.get().strip(), reason="No se pudo completar la autenticación."
        ))

    def close(self):
        self.source.stop_camera()
        self.task.close()
