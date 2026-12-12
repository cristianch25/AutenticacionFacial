import ctypes
import sys
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageDraw, ImageTk


BACKGROUND = "#111217"
PANEL = "#191b23"
INSET = "#11131a"
BORDER = "#2b2e3a"
TEXT = "#f0f1f5"
MUTED = "#a8adbd"
ACCENT = "#a7a3ff"
SUCCESS = "#78dfb4"
ERROR = "#ff9caa"

FONT = ("Segoe UI", 10)
SMALL = ("Segoe UI", 9)
LABEL = ("Segoe UI", 10, "bold")
HEADING = ("Segoe UI", 13, "bold")
TITLE = ("Segoe UI", 19, "bold")

ICON_PATHS = {
    "scan": (
        ((3, 8), (3, 3), (8, 3)), ((16, 3), (21, 3), (21, 8)),
        ((21, 16), (21, 21), (16, 21)), ((8, 21), (3, 21), (3, 16)),
        ((8, 10), (8, 11)), ((16, 10), (16, 11)), ((9, 15), (11, 16), (13, 16), (15, 15))
    ),
    "users": (
        ((3, 21), (3, 18), (4, 16), (7, 15), (11, 15), (14, 16), (15, 18), (15, 21)),
        ((17, 15), (20, 16), (21, 18), (21, 21)), ((16, 4), (18, 5), (19, 7), (18, 10), (16, 11))
    ),
    "image": (
        ((3, 17), (8, 12), (12, 16), (16, 11), (21, 16)),
    ),
    "camera": (
        ((3, 7), (7, 7), (9, 4), (15, 4), (17, 7), (21, 7), (21, 20), (3, 20), (3, 7)),
    ),
    "search": (((14, 14), (21, 21)),),
    "add": (((12, 5), (12, 19)), ((5, 12), (19, 12))),
    "check": (((5, 12), (10, 17), (19, 7)),),
    "close": (((6, 6), (18, 18)), ((18, 6), (6, 18))),
    "lock": (((8, 11), (8, 7), (9, 5), (11, 4), (13, 4), (15, 5), (16, 7), (16, 11)),),
    "trash": (
        ((4, 7), (20, 7)), ((7, 7), (8, 20), (16, 20), (17, 7)), ((9, 7), (9, 4), (15, 4), (15, 7)),
        ((10, 10), (10, 17)), ((14, 10), (14, 17))
    ),
    "folder": (((3, 19), (3, 5), (9, 5), (12, 8), (21, 8), (21, 19), (3, 19)),),
    "up": (((5, 11), (12, 4), (19, 11)), ((12, 4), (12, 20))),
}
ICON_ELLIPSES = {
    "camera": ((8, 9, 16, 17),), "image": ((7, 7, 10, 10),),
    "search": ((3, 3, 16, 16),), "users": ((5, 4, 13, 12),)
}
ICON_BOXES = {"image": (3, 4, 21, 20), "lock": (5, 11, 19, 21)}


def icon_image(master, name, color=MUTED, size=18):
    image = Image.new("RGBA", (96, 96))
    draw = ImageDraw.Draw(image)
    if name == "dot":
        draw.ellipse((22, 22, 74, 74), fill=color)
    else:
        for path in ICON_PATHS.get(name, ()):
            draw.line([(x * 4, y * 4) for x, y in path], fill=color, width=7, joint="curve")
        for ellipse in ICON_ELLIPSES.get(name, ()):
            draw.ellipse(tuple(value * 4 for value in ellipse), outline=color, width=7)
        if name in ICON_BOXES:
            draw.rounded_rectangle(
                tuple(value * 4 for value in ICON_BOXES[name]), radius=8, outline=color, width=7
            )

    return ImageTk.PhotoImage(image.resize((size, size), Image.Resampling.LANCZOS), master=master)


def button(parent, text, command, *, icon=None, style="TButton", **options):
    widget = ttk.Button(parent, text=text, command=command, style=style, **options)
    if icon is not None:
        widget.icons = (icon_image(parent, icon, TEXT), icon_image(parent, icon, "#62677a"))
        normal, disabled = widget.icons
        widget.configure(image=(normal, "disabled", disabled), compound="left")
    return widget


def surface(parent, **options):
    return tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=BORDER, **options)


def configure_theme(root):
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=BACKGROUND, foreground=TEXT, font=FONT)

    style.layout("TButton", [
        ("Button.border", {"sticky": "nsew", "children": [
            ("Button.padding", {"sticky": "nsew", "children": [("Button.label", {"sticky": "nsew"})]})
        ]})
    ])
    for name, base, hover, pressed, foreground in (
        ("TButton", "#232630", "#303442", "#1c1f28", TEXT),
        ("Primary.TButton", "#5350be", "#625ed0", "#44419e", "#ffffff"),
        ("Danger.TButton", "#2b2029", "#3d2732", "#261b24", ERROR)
    ):
        style.configure(
            name, padding=(12, 8), background=base, foreground=foreground, bordercolor=BORDER,
            lightcolor=base, darkcolor=base, borderwidth=2, relief="flat"
        )
        background = [("disabled", "#1d1f28"), ("pressed", pressed), ("active", hover)]
        style.map(
            name, background=background, lightcolor=background, darkcolor=background,
            bordercolor=[("focus", "!disabled", ACCENT)], relief=[("focus", "!disabled", "solid")],
            foreground=[("disabled", "#62677a")]
        )

    style.configure(
        "TEntry", padding=(9, 7), fieldbackground=INSET, foreground=TEXT, insertcolor=TEXT,
        selectbackground="#5350be", selectforeground="#ffffff", bordercolor=BORDER,
        lightcolor=INSET, darkcolor=INSET
    )
    style.map(
        "TEntry", fieldbackground=[("disabled", "#1d1f28")], foreground=[("disabled", MUTED)],
        bordercolor=[("focus", ACCENT)]
    )
    style.configure(
        "TNotebook", background=BACKGROUND, bordercolor=BACKGROUND, lightcolor=BACKGROUND,
        darkcolor=BACKGROUND, borderwidth=0, tabmargins=(0, 0, 0, 0)
    )
    style.map("TNotebook", background=[("active", BACKGROUND), ("disabled", BACKGROUND)])
    style.configure(
        "TNotebook.Tab", background=BACKGROUND, foreground=MUTED, padding=(15, 9), borderwidth=0,
        bordercolor=BACKGROUND, lightcolor=BACKGROUND, darkcolor=BACKGROUND, focuscolor=ACCENT, font=LABEL
    )
    tab_colors = [("selected", "#272641"), ("active", PANEL)]
    style.map(
        "TNotebook.Tab", background=tab_colors, bordercolor=tab_colors, lightcolor=tab_colors,
        darkcolor=tab_colors, padding=[],
        foreground=[("selected", "#dedcff"), ("active", TEXT)], expand=[("selected", (0, 0, 0, 0))]
    )
    style.configure(
        "Treeview", background=INSET, fieldbackground=INSET, foreground=TEXT, rowheight=33,
        bordercolor=BORDER, lightcolor=INSET, darkcolor=INSET, relief="flat"
    )
    style.map("Treeview", background=[("selected", "#353456")], foreground=[("selected", "#ffffff")])
    style.configure(
        "Treeview.Heading", background="#242630", foreground=MUTED, font=SMALL, padding=(7, 8),
        bordercolor=BORDER, lightcolor="#242630", darkcolor="#242630", relief="flat"
    )
    style.map("Treeview.Heading", background=[("active", "#2a2d39")])
    style.configure(
        "TScrollbar", background="#3c4050", troughcolor=INSET, bordercolor=INSET,
        arrowcolor=MUTED, lightcolor="#3c4050", darkcolor="#3c4050", arrowsize=12, gripcount=0
    )
    scroll_colors = [("pressed", "#60657d"), ("active", "#4c5166")]
    style.map("TScrollbar", background=scroll_colors, lightcolor=scroll_colors, darkcolor=scroll_colors)
    style.configure(
        "Horizontal.TProgressbar", background=ACCENT, troughcolor=INSET, bordercolor=INSET,
        lightcolor=ACCENT, darkcolor=ACCENT, thickness=5
    )


def style_window_frame(window):
    if sys.platform != "win32":
        return

    try:
        handle = ctypes.c_void_p(int(str(window.wm_frame()), 0))
        for attribute, color in ((35, BACKGROUND), (36, TEXT)):
            colorref = ctypes.c_uint(int.from_bytes(bytes.fromhex(color[1:]), "little"))
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                handle, attribute, ctypes.byref(colorref), ctypes.sizeof(colorref)
            )
    except (AttributeError, OSError, tk.TclError, ValueError):
        pass
