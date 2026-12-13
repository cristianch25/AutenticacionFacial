from functools import partial
import tkinter as tk
from tkinter import ttk

from services.authentication_service import AuthenticationResult, AuthenticationService
from views.background_task import BackgroundTask, LoadingIndicator
from views.image_source import ImagePreview, ImageSource
from views.theme import (
    ACCENT, BACKGROUND, BORDER, ERROR, FONT, LABEL, MUTED, PANEL, RESULT_TITLE, SUCCESS, TEXT, WARNING,
    button, colors, frame, icon_image, label, surface
)


class AuthenticationView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        colors(self, bg=BACKGROUND)
        self.authentication = AuthenticationService()
        self.result_active = False
        self._show_pending_result = False

        panels = frame(self)
        panels.pack(fill="both", expand=True, pady=(14, 12))
        for column in (0, 1):
            panels.columnconfigure(column, weight=1, uniform="preview")
        panels.rowconfigure(0, weight=1)
        self.processed_preview = self.create_panel(
            panels, 0, "Imagen analizada", "Aparecerá después de la verificación", "scan", enlarge=True
        )
        original_preview = self.create_panel(panels, 1, "Imagen original", "Sin imagen seleccionada", "image")

        controls = surface(self, padx=15, pady=12)
        controls.pack(fill="x", pady=(0, 12))
        form = frame(controls, bg=PANEL)
        form.pack(side="left")
        label(form, text="Código de usuario", bg=PANEL, font=LABEL).pack(side="left", padx=(0, 10))
        self.user_code = tk.StringVar(self)
        self.code_field = ttk.Entry(form, width=17, textvariable=self.user_code)
        self.code_field.pack(side="left")
        self.code_field.bind("<Return>", lambda event: self.authenticate())

        self.authenticate_button = button(
            form, "Autenticar", self.authenticate, icon="scan", style="Primary.TButton", state="disabled"
        )
        self.authenticate_button.pack(side="left", padx=(8, 0))
        source_buttons = frame(controls, bg=PANEL)
        source_buttons.pack(side="right")
        self.source = ImageSource(source_buttons, original_preview, self.source_changed, self.set_status)

        self.result_panel = surface(self, padx=15, pady=11)
        self.result_panel.pack(fill="x")
        self.result_icons = {
            None: icon_image(self, "lock", ACCENT, size=25),
            True: icon_image(self, "check", SUCCESS, size=25),
            False: icon_image(self, "close", ERROR, size=25)
        }
        self.result_icon = label(self.result_panel, bg=PANEL, image=self.result_icons[None], padx=9, pady=8)
        self.result_icon.pack(side="left", anchor="n", padx=(0, 9))
        self.result_content = frame(self.result_panel, bg=PANEL)
        self.result_content.pack(side="left", fill="both", expand=True)
        self.result_title = label(self.result_content, bg=PANEL, font=RESULT_TITLE, anchor="w")
        self.result_title.pack(fill="x")
        self.status = label(
            self.result_content, bg=PANEL, fg=MUTED, font=FONT, anchor="w", justify="left", wraplength=750
        )
        self.status.pack(fill="x", pady=(3, 0))
        self.result_content.bind("<Configure>", self.resize_result)
        self.task = BackgroundTask(self, LoadingIndicator(self.result_panel, self.result_content))
        self.set_status("Ingresa tu código y selecciona una fotografía o una captura.")
        self.user_code.trace_add("write", self.code_changed)

    def create_panel(self, parent, column, title, placeholder, icon, *, enlarge=False):
        panel = surface(parent, padx=13, pady=12)
        panel.grid(row=0, column=column, sticky="nsew", padx=(0, 6) if column == 0 else (6, 0))
        label(panel, text=title, bg=PANEL, font=LABEL).pack(anchor="w", pady=(0, 9))
        preview = ImagePreview(panel, placeholder, height=210, icon=icon, enlarge=enlarge)
        preview.pack(fill="both", expand=True)
        return preview

    def resize_result(self, event):
        self.status.configure(wraplength=max(180, event.width - 6))

    def update_result_panel(self, title, message, allowed=None, notice_color=MUTED):
        background, accent = {
            None: (PANEL, BORDER), True: ("success_panel", SUCCESS), False: ("error_panel", ERROR)
        }[allowed]
        colors(self.result_panel, bg=background, highlightbackground=accent)
        colors(self.result_content, bg=background)
        colors(self.result_icon, bg=background).configure(image=self.result_icons[allowed])
        colors(self.result_title, bg=background, fg=accent if allowed is not None else TEXT).configure(text=title)
        colors(self.status, bg=background, fg=notice_color).configure(text=message)

    def set_status(self, message, color=MUTED):
        self.result_active = False
        self.update_result_panel("Resultado de acceso", message, notice_color=color)

    def code_changed(self, *_args):
        self.clear_result("El código cambió. Selecciona una imagen para volver a verificar el acceso.")

    def clear_result(self, message):
        if self.result_active or self._show_pending_result:
            self._show_pending_result = False
            self.source.clear()
            self.set_status(message)

    def source_changed(self):
        self.processed_preview.clear()
        self.update_controls()

    def update_controls(self):
        available = not self.task.busy
        self.source.set_enabled(available)
        self.code_field.configure(state="normal" if available else "disabled")
        can_authenticate = available and self.source.can_capture
        self.authenticate_button.configure(state="normal" if can_authenticate else "disabled")

    def authenticate(self):
        if self.task.busy:
            return

        code = self.user_code.get().strip()
        if not code:
            self.set_status("Ingresa el código del usuario.", WARNING)
            self.code_field.focus_set()
            return
        if not self.source.can_capture:
            self.set_status("Selecciona una nueva fotografía o captura.", WARNING)
            return

        image = self.source.take_image()
        if image is None:
            return

        self.processed_preview.clear()
        self._show_pending_result = True
        self.task.start(
            partial(self.authentication.authenticate, code, image), self.show_result, partial(self.show_error, code),
            operation="Autenticar usuario"
        )
        self.set_status("Verificando identidad y permiso de acceso…")
        self.update_controls()

    def show_result(self, result: AuthenticationResult):
        self.update_controls()
        if not self._show_pending_result:
            return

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
        self._show_pending_result = False

    def show_error(self, code, _error):
        self.show_result(AuthenticationResult(
            code=code, reason="No se pudo completar la autenticación."
        ))

    def deactivate(self):
        if self.task.busy or self.source.camera_active:
            self._show_pending_result = False
            self.source.clear()
            self.set_status("Selecciona una imagen para volver a verificar el acceso.")

    def close(self):
        self.source.stop_camera()
        self.task.close()
