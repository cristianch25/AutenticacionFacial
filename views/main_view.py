import tkinter as tk
from tkinter import ttk

from config import APP_HEIGHT, APP_TITLE, APP_WIDTH
from views.authentication_view import AuthenticationView
from views.theme import ACCENT, BACKGROUND, BORDER, TEXT, TITLE, configure_theme, icon_image, style_window_frame
from views.user_admin_view import UserAdminView


class MainView:
    def __init__(self, root):
        self.root = root
        root.title(APP_TITLE)
        root.geometry(f"{APP_WIDTH}x{APP_HEIGHT}")
        root.minsize(940, 640)
        root.configure(bg=BACKGROUND)
        root.protocol("WM_DELETE_WINDOW", self.close)
        configure_theme(root)
        root.bind("<Map>", self.style_frame, add="+")

        header = tk.Frame(root, bg=BACKGROUND, padx=25, pady=15)
        header.pack(fill="x")
        self.brand_icon = icon_image(root, "scan", ACCENT, size=28)
        tk.Label(header, image=self.brand_icon, bg=BACKGROUND).pack(side="left", padx=(0, 9))
        tk.Label(header, text=APP_TITLE, font=TITLE, bg=BACKGROUND, fg=TEXT).pack(side="left")
        tk.Frame(root, bg=BORDER, height=1).pack(fill="x", padx=25, pady=(0, 8))
        root.iconphoto(True, self.brand_icon)

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True, padx=25, pady=(0, 18))
        self.authentication = AuthenticationView(self.notebook)
        self.admin = UserAdminView(self.notebook)
        self.tab_icons = (icon_image(root, "scan", ACCENT), icon_image(root, "users", ACCENT))
        self.notebook.add(self.authentication, text="Autenticación facial", image=self.tab_icons[0], compound="left")
        self.notebook.add(self.admin, text="Administración de usuarios", image=self.tab_icons[1], compound="left")
        self.notebook.bind("<<NotebookTabChanged>>", self.change_tab)
        self.notebook.enable_traversal()

    def style_frame(self, event):
        if event.widget is self.root:
            style_window_frame(self.root)

    def change_tab(self, _event):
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
