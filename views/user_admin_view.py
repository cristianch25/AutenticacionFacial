from functools import partial
import tkinter as tk
from tkinter import messagebox, ttk

import mssql_python
from azure.core.exceptions import AzureError

from repositories.user_repository import UserRepository
from services.recognition_service import RecognitionError, RecognitionService
from views.background_task import BackgroundTask
from views.image_source import BACKGROUND, ERROR, PANEL, SUCCESS, TEXT, ImagePreview, ImageSource


class UserAdminView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=BACKGROUND)
        self.repository = UserRepository()
        self.recognition_service = RecognitionService()
        self.task = BackgroundTask(self)
        self.users = {}
        self.selected_user = None
        self.loaded = False

        content = tk.Frame(self, bg=BACKGROUND)
        content.pack(fill="both", expand=True, padx=20, pady=(14, 8))
        self.build_user_list(content)
        self.build_form(content)

        self.status = tk.Label(self, bg=PANEL, fg=TEXT, anchor="w", padx=12, pady=8)
        self.status.pack(fill="x", padx=20, pady=(0, 12))
        self.update_controls()

    def build_user_list(self, parent):
        panel = tk.Frame(parent, bg=BACKGROUND)
        panel.pack(side="left", fill="both", expand=True, padx=(0, 16))

        search_bar = tk.Frame(panel, bg=BACKGROUND)
        search_bar.pack(fill="x", pady=(0, 10))
        tk.Label(search_bar, text="Código o nombre", bg=BACKGROUND, fg=TEXT).pack(side="left")
        self.search_field = ttk.Entry(search_bar)
        self.search_field.pack(side="left", fill="x", expand=True, padx=8)
        self.search_field.bind("<Return>", lambda event: self.refresh_users())
        self.search_button = ttk.Button(search_bar, text="Buscar", command=self.refresh_users)
        self.search_button.pack(side="left")
        self.all_button = ttk.Button(search_bar, text="Mostrar todos", command=self.show_all)
        self.all_button.pack(side="left", padx=(6, 0))

        table_panel = tk.Frame(panel, bg=BACKGROUND)
        table_panel.pack(fill="both", expand=True)
        columns = ("code", "name", "access", "registered")
        self.table = ttk.Treeview(
            table_panel, columns=columns, show="headings", selectmode="browse", style="Users.Treeview"
        )
        for column, label, width, stretch in (
            ("code", "Código", 84, False),
            ("name", "Nombres y apellidos", 190, True),
            ("access", "Acceso", 86, False),
            ("registered", "Registro (UTC)", 103, False)
        ):
            self.table.heading(column, text=label)
            self.table.column(column, width=width, minwidth=width, stretch=stretch)

        scrollbar = ttk.Scrollbar(table_panel, orient="vertical", command=self.table.yview)
        scrollbar.pack(side="right", fill="y")
        self.table.configure(yscrollcommand=scrollbar.set)
        self.table.pack(fill="both", expand=True)
        self.table.bind("<<TreeviewSelect>>", self.select_user)

        actions = tk.Frame(panel, bg=BACKGROUND)
        actions.pack(fill="x", pady=(10, 0))
        self.new_button = ttk.Button(actions, text="Nuevo usuario", command=self.new_user)
        self.access_button = ttk.Button(actions, text="Conceder acceso", command=self.change_access)
        self.delete_button = ttk.Button(actions, text="Eliminar usuario", command=self.delete_user)
        for button in (self.new_button, self.access_button, self.delete_button):
            button.pack(side="left", padx=(0, 6))

    def build_form(self, parent):
        panel = tk.Frame(parent, bg=PANEL, padx=14, pady=12)
        panel.pack(side="right", fill="y")
        self.form_title = tk.Label(panel, bg=PANEL, fg="white", font=("Segoe UI", 12, "bold"))
        self.form_title.pack(anchor="w", pady=(0, 8))

        tk.Label(panel, text="Código", bg=PANEL, fg=TEXT).pack(anchor="w")
        self.code_field = ttk.Entry(panel)
        self.code_field.pack(fill="x", pady=(2, 8))
        tk.Label(panel, text="Nombres y apellidos", bg=PANEL, fg=TEXT).pack(anchor="w")
        self.name_field = ttk.Entry(panel)
        self.name_field.pack(fill="x", pady=(2, 10))

        tk.Label(panel, text="Referencia facial", bg=PANEL, fg=TEXT).pack(anchor="w")
        preview = ImagePreview(panel, (336, 170))
        preview.pack(pady=(4, 6))
        source_buttons = tk.Frame(panel, bg=PANEL)
        source_buttons.pack(pady=(0, 10))
        self.action_button = ttk.Button(panel, command=self.save_user)
        self.reference_button = ttk.Button(
            panel, text="Actualizar referencia", command=self.update_reference
        )
        self.action_button.pack(fill="x", pady=(0, 6))
        self.reference_button.pack(fill="x")
        self.source = ImageSource(source_buttons, preview, self.update_controls, self.set_status)

    def activate(self):
        if not self.loaded:
            self.refresh_users()

    def set_status(self, message, color=TEXT):
        self.status.configure(text=message, fg=color)

    def update_controls(self):
        available = not self.task.busy
        editing = self.selected_user is not None
        has_image = self.source.image is not None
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
            text="Guardar cambios" if editing else "Registrar usuario",
            state="normal" if available and (editing or has_image) else "disabled"
        )
        selected_state = "normal" if available and editing else "disabled"
        self.delete_button.configure(state=selected_state)
        self.reference_button.configure(state=selected_state if has_image else "disabled")
        access_allowed = editing and self.selected_user.access_allowed
        self.access_button.configure(
            state=selected_state, text="Revocar acceso" if access_allowed else "Conceder acceso"
        )

    def start_task(self, work, progress, on_result, on_error=None):
        if self.task.start(work, on_result, on_error or self.show_error):
            self.update_controls()
            self.set_status(progress)

    def show_error(self, error):
        self.update_controls()
        if isinstance(error, RecognitionError):
            message = str(error)
        elif isinstance(error, AzureError):
            message = "No se pudo procesar la imagen con Azure AI Face."
        elif isinstance(error, mssql_python.Error) and error.native_error in (2601, 2627):
            message = "Ya existe un usuario con ese código."
        elif isinstance(error, (mssql_python.Error, RuntimeError)):
            message = "No se pudo completar la operación en Azure SQL."
        else:
            message = "No se pudo completar la operación."

        self.set_status(message, ERROR)

    def show_all(self):
        self.search_field.delete(0, "end")
        self.refresh_users()

    def refresh_users(self, message=None, color=TEXT):
        search = self.search_field.get()
        self.start_task(
            partial(self.repository.list_users, search),
            "Consultando usuarios en Azure SQL…",
            partial(self.show_users, message=message, color=color),
            partial(self.show_refresh_error, message) if message is not None else None
        )

    def show_refresh_error(self, message, _error):
        self.users.clear()
        self.table.delete(*self.table.get_children())
        self.loaded = False
        self.update_controls()
        self.fill_form(None)
        self.set_status(f"{message} No se pudo actualizar la lista.", ERROR)

    def show_users(self, users, *, message, color):
        self.loaded = True
        self.users = {str(user.user_id): user for user in users}
        self.table.delete(*self.table.get_children())
        for key, user in self.users.items():
            self.table.insert("", "end", iid=key, values=(
                user.code, user.full_name, "Permitido" if user.access_allowed else "Denegado",
                user.registered_at.strftime("%d/%m/%Y")
            ))

        self.update_controls()
        if self.selected_user is not None:
            key = str(self.selected_user.user_id)
            if key in self.users:
                self.selected_user = self.users[key]
                self.table.selection_set(key)
            else:
                self.fill_form(None)

        self.update_controls()
        if message is None:
            message = f"Usuarios encontrados: {len(users)}" if users else "No se encontraron usuarios."
        self.set_status(message, color)

    def select_user(self, event):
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
            self.set_status("Usuario seleccionado.")

    def fill_form(self, user):
        self.selected_user = user
        self.code_field.delete(0, "end")
        self.name_field.delete(0, "end")
        if user is not None:
            self.code_field.insert(0, user.code)
            self.name_field.insert(0, user.full_name)

        self.source.clear()

    def new_user(self):
        self.table.selection_remove(*self.table.selection())
        self.fill_form(None)
        self.code_field.focus_set()
        self.set_status("Introduce el código y el nombre y selecciona una imagen.")

    def save_user(self):
        code = self.code_field.get().strip()
        name = self.name_field.get().strip()
        if not code or not name:
            self.set_status("Ingresa el código y los nombres y apellidos.", ERROR)
            return
        if len(code.encode("utf-16-le")) > 100 or len(name.encode("utf-16-le")) > 400:
            self.set_status("El código admite hasta 50 caracteres y el nombre hasta 200.", ERROR)
            return

        if self.selected_user is None:
            self.save_reference(
                partial(self.repository.register, code, name),
                "Usuario registrado con acceso denegado.", reset=True
            )
        else:
            self.start_task(
                partial(self.repository.update, self.selected_user.user_id, code, name),
                "Guardando datos del usuario…",
                partial(self.finish_change, message="Datos del usuario actualizados.")
            )

    def update_reference(self):
        if self.selected_user is not None:
            self.save_reference(
                partial(self.repository.update_embedding, self.selected_user.user_id),
                "Referencia facial actualizada."
            )

    def save_reference(self, save, message, *, reset=False):
        image = self.source.image
        if image is None or self.task.busy:
            return

        self.source.stop_camera()
        self.start_task(
            partial(self.create_reference, image, save),
            "Procesando el rostro y guardando la referencia…",
            partial(self.finish_change, message=message, reset=reset, clear_image=True)
        )

    def create_reference(self, image, save):
        faces, embedding = self.recognition_service.analyze(image)
        if not faces:
            raise RecognitionError("No se detectó ningún rostro. Selecciona otra imagen.")
        if len(faces) > 1:
            raise RecognitionError(f"Se detectaron {len(faces)} rostros. Usa una imagen con un solo rostro.")

        return save(embedding, self.recognition_service.model_version)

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
        confirmed = messagebox.askyesno(
            "Eliminar usuario", f"¿Eliminar a {user.full_name} ({user.code}) y su referencia facial?",
            parent=self, default=messagebox.NO
        )
        if confirmed:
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
