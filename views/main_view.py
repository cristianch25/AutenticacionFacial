import tkinter as tk
from tkinter import ttk

from config import APP_HEIGHT, APP_TITLE, APP_WIDTH
from views.authentication_view import AuthenticationView
from views.image_source import BACKGROUND, PANEL, TEXT
from views.user_admin_view import UserAdminView


class MainView:
    def __init__(self, root):
        self.root = root
        root.title(APP_TITLE)
        root.geometry(f"{APP_WIDTH}x{APP_HEIGHT}")
        root.minsize(APP_WIDTH, APP_HEIGHT)
        root.configure(bg=BACKGROUND)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.configure_styles()

        tk.Label(
            root, text="SISTEMA DE AUTENTICACIÓN FACIAL", font=("Segoe UI", 20, "bold"),
            bg=BACKGROUND, fg="white"
        ).pack(pady=(14, 3))
        tk.Label(
            root, text="Microsoft Azure AI Face", font=("Segoe UI", 11),
            bg=BACKGROUND, fg="#94a3b8"
        ).pack(pady=(0, 10))

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True, padx=14)
        self.authentication = AuthenticationView(self.notebook)
        self.admin = UserAdminView(self.notebook)
        self.notebook.add(self.authentication, text="Autenticación facial")
        self.notebook.add(self.admin, text="Administración de usuarios")
        self.notebook.bind("<<NotebookTabChanged>>", self.change_tab)

    def configure_styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TNotebook", background=BACKGROUND, borderwidth=0)
        style.configure("TNotebook.Tab", background=PANEL, foreground=TEXT, padding=(13, 8))
        style.map("TNotebook.Tab", background=[("selected", "#334155")], foreground=[("selected", "white")])
        style.configure(
            "Users.Treeview", background="#0f172a", fieldbackground="#0f172a",
            foreground=TEXT, rowheight=27
        )
        style.map("Users.Treeview", background=[("selected", "#334155")], foreground=[("selected", "white")])
        style.configure("Users.Treeview.Heading", background=PANEL, foreground="white")

    def change_tab(self, event):
        if self.notebook.select() == str(self.admin):
            self.authentication.source.stop_camera()
            self.admin.activate()
        else:
            self.admin.source.stop_camera()
            self.authentication.clear_result("Pulsa Autenticar para volver a verificar el acceso.")

    def close(self):
        self.authentication.close()
        self.admin.close()
        self.root.destroy()
