import tkinter as tk

from views.theme import (
    BACKGROUND, FONT, HEADING, MUTED, button, colors, frame, label, style_window_frame
)


def open_dialog(parent, title):
    owner = parent.winfo_toplevel()
    dialog = colors(tk.Toplevel(owner), bg=BACKGROUND)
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

    content = frame(dialog, padx=23, pady=20)
    content.pack(fill="both", expand=True)
    heading = label(content, text="Eliminar usuario", font=HEADING)
    heading.pack(anchor="w", pady=(0, 8))
    label(
        content, text=f"Se eliminará a {user.full_name} ({user.code}) y su referencia facial.",
        fg=MUTED, font=FONT, wraplength=410, justify="left"
    ).pack(anchor="w", pady=(0, 18))
    actions = frame(content)
    actions.pack(anchor="e")
    cancel = button(actions, "Cancelar", dialog.destroy)
    cancel.pack(side="left", padx=(0, 8))
    button(actions, "Eliminar usuario", accept, icon="trash", style="Danger.TButton").pack(side="left")
    show_modal(dialog, cancel)
    return confirmed
