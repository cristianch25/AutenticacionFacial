from functools import partial
import tkinter as tk
from tkinter import ttk

import mssql_python
from azure.core.exceptions import AzureError

from repositories.user_repository import ReferencePersistenceError, UserRepository
from services.recognition_service import FACE_REFERENCE_VERSION, RecognitionError, RecognitionService
from views.background_task import BackgroundTask, LoadingIndicator
from views.dialogs import confirm_delete
from views.image_source import ImagePreview, ImageSource
from views.theme import (
    BACKGROUND, ERROR, FONT, HEADING, LABEL, MUTED, PANEL, SUCCESS, WARNING, button, colors, frame,
    icon_image, label, set_button_icon, surface, theme_for
)


class UserAdminView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        colors(self, bg=BACKGROUND)
        self.repository = UserRepository()
        self.recognition_service = RecognitionService()
        self.users = {}
        self.selected_user = None
        self.loaded = False
        self.code = tk.StringVar(self)
        self.full_name = tk.StringVar(self)

        content = frame(self)
        content.pack(fill="both", expand=True, pady=(14, 10))
        content.grid_columnconfigure(0, weight=3, minsize=430)
        content.grid_columnconfigure(1, weight=2, minsize=345)
        content.grid_rowconfigure(0, weight=1)
        self.build_user_list(content)
        self.build_form(content)

        status_panel = surface(self, padx=12, pady=8)
        status_panel.pack(fill="x")
        self.status = label(status_panel, bg=PANEL, fg=MUTED, font=FONT, anchor="w", justify="left")
        self.status.pack(side="left", fill="x", expand=True)
        status_panel.bind("<Configure>", self.resize_status)
        self.task = BackgroundTask(self, LoadingIndicator(status_panel, self.status))
        self.update_controls()

    def build_user_list(self, parent):
        panel = surface(parent, padx=13, pady=13)
        panel.grid(row=0, column=0, sticky="nsew", padx=(0, 7))

        toolbar = frame(panel, bg=PANEL)
        toolbar.pack(fill="x", pady=(0, 12))
        label(toolbar, text="Usuarios registrados", bg=PANEL, font=HEADING).pack(side="left")
        self.new_button = button(toolbar, "Nuevo usuario", self.new_user, icon="add", style="Primary.TButton")
        self.new_button.pack(side="right")

        search_bar = frame(panel, bg=PANEL)
        search_bar.pack(fill="x", pady=(0, 10))
        label(search_bar, text="Código o nombre", bg=PANEL, fg=MUTED, font=FONT).pack(side="left", padx=(0, 8))
        self.search_field = ttk.Entry(search_bar, width=12)
        self.search_field.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.search_field.bind("<Return>", lambda event: self.refresh_users())
        self.search_button = button(search_bar, "Buscar", self.refresh_users, icon="search")
        self.search_button.pack(side="left")
        self.all_button = button(search_bar, "Mostrar todos", self.show_all)
        self.all_button.pack(side="left", padx=(6, 0))

        table_panel = frame(panel, bg=PANEL)
        table_panel.pack(fill="both", expand=True)
        self.table = ttk.Treeview(
            table_panel, columns=("code", "name", "registered"), show="tree headings",
            selectmode="browse", height=6
        )
        for column, heading, width, stretch in (
            ("#0", "Acceso", 110, False),
            ("code", "Código", 78, False),
            ("name", "Nombres y apellidos", 128, True),
            ("registered", "Registro", 82, False)
        ):
            self.table.heading(column, text=heading, anchor="w")
            self.table.column(column, width=width, minwidth=width, stretch=stretch, anchor="w")

        self.access_icons = {
            True: icon_image(self, "dot", SUCCESS, size=14), False: icon_image(self, "dot", ERROR, size=14)
        }
        self.update_table_colors()

        scrollbar = ttk.Scrollbar(table_panel, orient="vertical", command=self.table.yview)
        scrollbar.pack(side="right", fill="y")
        self.table.configure(yscrollcommand=scrollbar.set)
        self.table.pack(fill="both", expand=True)
        self.table.bind("<<TreeviewSelect>>", self.select_user)

        actions = frame(panel, bg=PANEL)
        actions.pack(fill="x", pady=(10, 0))
        self.access_button = button(actions, "Conceder acceso", self.change_access, style="Success.TButton")
        self.access_button.pack(side="left")
        self.delete_button = button(actions, "Eliminar usuario", self.delete_user, icon="trash", style="Danger.TButton")
        self.delete_button.pack(side="right")

    def build_form(self, parent):
        panel = surface(parent, padx=13, pady=13)
        panel.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        self.form_title = label(panel, bg=PANEL, font=HEADING)
        self.form_title.pack(anchor="w", pady=(0, 12))

        fields = frame(panel, bg=PANEL)
        fields.pack(fill="x", pady=(0, 13))
        fields.columnconfigure(1, weight=1)
        self.code_field = self.add_field(fields, 0, "Código", self.code, 12)
        self.name_field = self.add_field(fields, 1, "Nombres y apellidos", self.full_name, 19)

        label(panel, text="Referencia facial", bg=PANEL, font=LABEL).pack(anchor="w")
        preview = ImagePreview(panel, "Sin imagen seleccionada", height=125)
        preview.pack(fill="both", expand=True, pady=(6, 9))
        source_buttons = frame(panel, bg=PANEL)
        source_buttons.pack(anchor="w", pady=(0, 12))
        self.source = ImageSource(source_buttons, preview, self.update_controls, self.set_status)
        actions = frame(panel, bg=PANEL)
        actions.pack(fill="x")
        self.action_button = button(actions, "Registrar usuario", self.save_user, icon="check", style="Primary.TButton")
        self.reference_button = button(actions, "Actualizar referencia", self.update_reference, icon="scan")
        self.action_button.pack(side="left", fill="x", expand=True)

    def add_field(self, parent, column, title, variable, width):
        padding = (0, 10) if column == 0 else 0
        label(parent, text=title, bg=PANEL, fg=MUTED, font=LABEL).grid(
            row=0, column=column, sticky="w", padx=padding, pady=(0, 4)
        )
        field = ttk.Entry(parent, width=width, textvariable=variable)
        field.grid(row=1, column=column, sticky="ew", padx=padding)
        return field

    def activate(self):
        if not self.loaded:
            self.refresh_users()

    def resize_status(self, event):
        self.status.configure(wraplength=max(180, event.width - 128))

    def set_status(self, message, color=MUTED):
        colors(self.status, fg=color).configure(text=message)

    def update_table_colors(self):
        self.table.tag_configure("alternate", background=theme_for(self).palette["alternate"])

    def update_controls(self):
        available = not self.task.busy
        editing = self.selected_user is not None
        has_image = self.source.can_capture
        state = "normal" if available else "disabled"
        for control in (
            self.search_field, self.search_button, self.all_button, self.new_button,
            self.code_field, self.name_field
        ):
            control.configure(state=state)

        self.table.configure(selectmode="browse" if available else "none")
        self.source.set_enabled(available)
        self.form_title.configure(text="Editar usuario" if editing else "Nuevo usuario")
        self.action_button.configure(
            text="Guardar datos" if editing else "Registrar usuario",
            state="normal" if available and (editing or has_image) else "disabled"
        )
        selected_state = "normal" if available and editing else "disabled"
        self.delete_button.configure(state=selected_state)
        self.reference_button.configure(state=selected_state if has_image else "disabled")
        if editing and not self.reference_button.winfo_manager():
            self.reference_button.pack(side="right", padx=(8, 0))
        elif not editing and self.reference_button.winfo_manager():
            self.reference_button.pack_forget()
        access_allowed = editing and self.selected_user.access_allowed
        access_style = "Warning.TButton" if access_allowed else "Success.TButton"
        self.access_button.configure(
            state=selected_state, text="Revocar acceso" if access_allowed else "Conceder acceso", style=access_style
        )
        set_button_icon(self.access_button, "lock" if access_allowed else "check", access_style)

    def start_task(self, work, progress, on_result, on_error=None):
        if self.task.start(work, on_result, on_error or self.show_error, operation=progress.rstrip("…")):
            self.update_controls()
            self.set_status(progress)

    def show_error(self, error):
        self.update_controls()
        if isinstance(error, (RecognitionError, ReferencePersistenceError)):
            message = str(error)
        elif isinstance(error, AzureError):
            message = "No se pudo verificar el rostro. Intenta de nuevo o usa otra fotografía."
        elif isinstance(error, mssql_python.Error) and error.native_error in (2601, 2627):
            message = "Ya existe un usuario con ese código."
        elif isinstance(error, (mssql_python.Error, RuntimeError)):
            message = "No se pudieron consultar o guardar los datos. Intenta de nuevo."
        else:
            message = "No se pudo completar la operación."

        self.set_status(message, ERROR)

    def show_all(self):
        self.search_field.delete(0, "end")
        self.refresh_users()

    def refresh_users(self, message=None, color=MUTED):
        search = self.search_field.get()
        self.start_task(
            partial(self.repository.list_users, search),
            "Cargando usuarios…",
            partial(self.show_users, message=message, color=color),
            partial(self.show_refresh_error, message) if message is not None else None
        )

    def show_refresh_error(self, message, _error):
        self.users.clear()
        self.table.delete(*self.table.get_children())
        self.loaded = False
        self.fill_form(None)
        self.set_status(f"{message} No se pudo actualizar la lista.", ERROR)

    def show_users(self, users, *, message, color):
        self.loaded = False
        self.users = {str(user.user_id): user for user in users}
        self.table.delete(*self.table.get_children())
        for index, (key, user) in enumerate(self.users.items()):
            self.table.insert(
                "", "end", iid=key, text="Permitido" if user.access_allowed else "Sin permiso",
                image=self.access_icons[user.access_allowed], tags=("alternate",) if index % 2 else (),
                values=(user.code, user.full_name, user.registered_at.strftime("%d/%m/%Y"))
            )

        if self.selected_user is not None:
            key = str(self.selected_user.user_id)
            if key in self.users:
                self.selected_user = self.users[key]
                self.table.selection_set(key)
            else:
                self.fill_form(None)

        if message is None:
            message = f"Usuarios encontrados: {len(users)}" if users else "No se encontraron usuarios."
        self.update_controls()
        self.set_status(message, color)
        self.loaded = True

    def select_user(self, _event):
        selection = self.table.selection()
        if self.task.busy:
            current = (str(self.selected_user.user_id),) if self.selected_user else ()
            if selection != current:
                self.table.selection_set(*current)
            return
        if not selection:
            return

        user = self.users.get(selection[0])
        if user is not None and user != self.selected_user:
            self.fill_form(user)
            if user.model_version != FACE_REFERENCE_VERSION:
                self.set_status("La referencia facial requiere actualización. Selecciona una imagen nueva.", WARNING)
            else:
                self.set_status("Edita los datos o selecciona una imagen para renovar la referencia.")

    def fill_form(self, user):
        self.selected_user = user
        self.code.set(user.code if user is not None else "")
        self.full_name.set(user.full_name if user is not None else "")
        self.source.clear()

    def new_user(self):
        self.table.selection_remove(*self.table.selection())
        self.fill_form(None)
        self.code_field.focus_set()
        self.set_status("Introduce el código y el nombre y selecciona una imagen.")

    def save_user(self):
        code = self.code.get().strip()
        name = self.full_name.get().strip()
        if not code or not name:
            self.set_status("Ingresa el código y los nombres y apellidos.", WARNING)
            return
        if len(code.encode("utf-16-le")) > 100 or len(name.encode("utf-16-le")) > 400:
            self.set_status("El código admite hasta 50 caracteres y el nombre hasta 200.", WARNING)
            return

        if self.selected_user is None:
            self.save_reference(
                partial(self.repository.register, code, name),
                "Usuario registrado con acceso denegado.", reset=True
            )
        else:
            message = "Datos del usuario actualizados."
            if self.source.can_capture:
                message += " Para guardar la imagen, usa Actualizar referencia."
            self.start_task(
                partial(self.repository.update, self.selected_user.user_id, code, name),
                "Guardando datos del usuario…",
                partial(self.finish_change, message=message)
            )

    def update_reference(self):
        if self.selected_user is not None:
            self.save_reference(
                partial(self.repository.update_embedding, self.selected_user.user_id),
                "Referencia facial actualizada."
            )

    def save_reference(self, save, message, *, reset=False):
        if self.task.busy:
            return

        image = self.source.take_image()
        if image is None:
            return

        self.start_task(
            partial(self.create_reference, image, save),
            "Procesando el rostro y guardando la referencia…",
            partial(self.finish_change, message=message, reset=reset, clear_image=True)
        )

    def create_reference(self, image, save):
        analysis = self.recognition_service.analyze(image, enrollment=True)
        if not analysis.faces:
            raise RecognitionError("No se detectó ningún rostro. Selecciona otra imagen.")
        if len(analysis.faces) > 1:
            raise RecognitionError(f"Se detectaron {len(analysis.faces)} rostros. Usa una imagen con un solo rostro.")

        if analysis.embedding is None or analysis.model_version is None:
            raise RecognitionError("No se pudo generar una referencia facial para esa imagen.")

        return save(analysis.embedding, analysis.model_version)

    def change_access(self):
        user = self.selected_user
        if user is None:
            return

        allowed = not user.access_allowed
        message = "Acceso concedido." if allowed else "Acceso revocado."
        self.start_task(
            partial(self.repository.set_access, user.user_id, allowed),
            "Actualizando permiso de acceso…",
            partial(self.finish_change, message=message)
        )

    def delete_user(self):
        user = self.selected_user
        if user is None or self.task.busy:
            return
        if confirm_delete(self, user):
            self.start_task(
                partial(self.repository.delete, user.user_id),
                "Eliminando usuario…",
                partial(self.finish_change, message="Usuario eliminado.", reset=True)
            )

    def finish_change(self, changed, *, message, reset=False, clear_image=False):
        self.update_controls()
        if not changed:
            self.refresh_users("El usuario ya no está disponible.", ERROR)
            return

        if reset:
            self.new_user()
        elif clear_image:
            self.source.clear()
        self.refresh_users(message, SUCCESS)

    def close(self):
        self.source.stop_camera()
        self.task.close()
