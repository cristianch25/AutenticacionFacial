from pathlib import Path
import tkinter as tk
from tkinter import ttk

from views.theme import (
    ACCENT, BACKGROUND, ERROR, FONT, HEADING, MUTED, TEXT, button, icon_image, style_window_frame
)


PHOTO_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp"}


def open_dialog(parent, title):
    owner = parent.winfo_toplevel()
    dialog = tk.Toplevel(owner, bg=BACKGROUND)
    dialog.withdraw()
    dialog.title(title)
    dialog.transient(owner)
    dialog.bind("<Escape>", lambda _event: dialog.destroy())
    return dialog


def show_modal(dialog, focus):
    dialog.update_idletasks()
    owner = dialog.master
    x = max(0, owner.winfo_rootx() + (owner.winfo_width() - dialog.winfo_reqwidth()) // 2)
    y = max(0, owner.winfo_rooty() + (owner.winfo_height() - dialog.winfo_reqheight()) // 2)
    dialog.geometry(f"+{x}+{y}")
    dialog.deiconify()
    if not dialog.winfo_viewable():
        dialog.wait_visibility()
    style_window_frame(dialog)
    dialog.grab_set()
    focus.focus_set()
    dialog.wait_window()


def confirm_delete(parent, user):
    dialog = open_dialog(parent, "Eliminar usuario")
    dialog.resizable(False, False)
    confirmed = False

    def accept():
        nonlocal confirmed
        confirmed = True
        dialog.destroy()

    content = tk.Frame(dialog, bg=BACKGROUND, padx=23, pady=20)
    content.pack(fill="both", expand=True)
    heading = tk.Label(content, text="Eliminar usuario", bg=BACKGROUND, fg=TEXT, font=HEADING)
    heading.pack(anchor="w", pady=(0, 8))
    tk.Label(
        content, text=f"Se eliminará a {user.full_name} ({user.code}) y su referencia facial.",
        bg=BACKGROUND, fg=MUTED, font=FONT, wraplength=410, justify="left"
    ).pack(anchor="w", pady=(0, 18))
    actions = tk.Frame(content, bg=BACKGROUND)
    actions.pack(anchor="e")
    cancel = button(actions, "Cancelar", dialog.destroy)
    cancel.pack(side="left", padx=(0, 8))
    button(actions, "Eliminar usuario", accept, icon="trash", style="Danger.TButton").pack(side="left")
    show_modal(dialog, cancel)
    return confirmed


class PhotoDialog:
    def __init__(self, parent, start_directory):
        self.window = open_dialog(parent, "Cargar fotografía")
        self.window.minsize(570, 365)
        self.directory = Path(start_directory)
        self.selected_path = None
        self.paths = {}
        self.address = tk.StringVar(self.window)
        self.icons = {
            True: icon_image(self.window, "folder", ACCENT),
            False: icon_image(self.window, "image", MUTED)
        }

        content = tk.Frame(self.window, bg=BACKGROUND, padx=18, pady=16)
        content.pack(fill="both", expand=True)
        bar = tk.Frame(content, bg=BACKGROUND)
        bar.pack(fill="x", pady=(0, 10))
        button(bar, "Inicio", lambda: self.show_directory(Path.home()), icon="folder").pack(side="left")
        self.up_button = button(bar, "Subir", lambda: self.show_directory(self.directory.parent), icon="up")
        self.up_button.pack(side="left", padx=6)
        self.path_field = ttk.Entry(bar, textvariable=self.address, width=48)
        self.path_field.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.path_field.bind("<Return>", lambda _event: self.open_address())
        button(bar, "Ir", self.open_address).pack(side="left")

        listing = tk.Frame(content, bg=BACKGROUND)
        listing.pack(fill="both", expand=True)
        self.files = ttk.Treeview(listing, show="tree headings", selectmode="browse", height=10)
        self.files.heading("#0", text="Carpetas y fotografías", anchor="w")
        scroll = ttk.Scrollbar(listing, orient="vertical", command=self.files.yview)
        self.files.configure(yscrollcommand=scroll.set)
        self.files.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.files.bind("<Double-1>", self.open_row)
        self.files.bind("<Return>", lambda _event: self.open_selection())
        self.files.bind("<<TreeviewSelect>>", self.selection_changed)

        footer = tk.Frame(content, bg=BACKGROUND)
        footer.pack(fill="x", pady=(10, 0))
        self.status = tk.Label(footer, bg=BACKGROUND, fg=MUTED, font=FONT)
        self.status.pack(side="left")
        self.open_button = button(
            footer, "Abrir", self.open_selection, style="Primary.TButton", state="disabled"
        )
        self.open_button.pack(side="right")
        button(footer, "Cancelar", self.window.destroy).pack(side="right", padx=(0, 8))

        if not self.show_directory(self.directory):
            self.show_directory(Path.home())

    def show_directory(self, directory):
        entries = []
        try:
            directory = directory.resolve()
            for path in directory.iterdir():
                if path.name.startswith("."):
                    continue
                try:
                    is_directory = path.is_dir()
                    if is_directory or (path.suffix.lower() in PHOTO_EXTENSIONS and path.is_file()):
                        entries.append((not is_directory, path.name.casefold(), path))
                except OSError:
                    continue
        except (OSError, RuntimeError, ValueError):
            self.status.configure(text="No se pudo abrir la carpeta.", fg=ERROR)
            return False

        self.directory = directory
        self.address.set(str(directory))
        self.files.delete(*self.files.get_children())
        self.paths.clear()
        for index, (is_file, _, path) in enumerate(sorted(entries, key=lambda entry: entry[:2])):
            key = str(index)
            self.paths[key] = path
            self.files.insert("", "end", iid=key, text=path.name, image=self.icons[not is_file])

        self.up_button.configure(state="normal" if directory != directory.parent else "disabled")
        self.selection_changed()
        self.status.configure(
            text="JPG, JPEG, PNG y BMP" if entries else "Esta carpeta no contiene fotografías compatibles.",
            fg=MUTED
        )
        return True

    def selection_changed(self, _event=None):
        self.open_button.configure(state="normal" if self.files.selection() else "disabled")

    def open_address(self):
        value = self.address.get().strip().strip('"')
        if not value:
            return

        try:
            self.open_path(self.directory / Path(value).expanduser())
        except (RuntimeError, ValueError):
            self.status.configure(text="No se pudo abrir esa ubicación.", fg=ERROR)

    def open_row(self, event):
        key = self.files.identify_row(event.y)
        if key in self.paths:
            self.open_path(self.paths[key])

    def open_selection(self):
        selection = self.files.selection()
        if selection and selection[0] in self.paths:
            self.open_path(self.paths[selection[0]])

    def open_path(self, path):
        try:
            if path.is_dir():
                self.show_directory(path)
                return
            if path.suffix.lower() in PHOTO_EXTENSIONS and path.is_file():
                self.selected_path = path
                self.window.destroy()
                return
        except (OSError, ValueError):
            pass

        self.status.configure(text="Selecciona una fotografía compatible.", fg=ERROR)

    def choose(self):
        show_modal(self.window, self.files)
        return self.selected_path
