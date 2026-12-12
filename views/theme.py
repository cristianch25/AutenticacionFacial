import ctypes
import logging
from pathlib import Path
import sys
import tkinter as tk
from tkinter import ttk
from weakref import WeakKeyDictionary

from PIL import Image, ImageDraw, ImageTk


BACKGROUND = "background"
PANEL = "panel"
INSET = "inset"
BORDER = "border"
TEXT = "text"
MUTED = "muted"
ACCENT = "accent"
SUCCESS = "success"
WARNING = "warning"
ERROR = "error"

PALETTES = {
    "dark": {
        BACKGROUND: "#101211", PANEL: "#191d1b", INSET: "#111513", BORDER: "#303831",
        TEXT: "#eff4f0", MUTED: "#a4afa8", ACCENT: "#39FF88", SUCCESS: "#78dfaa",
        WARNING: "#f4c477", ERROR: "#ff9dab",
        "control": "#242b27", "hover": "#303a34", "pressed": "#1d231f",
        "disabled_bg": "#202622", "disabled_text": "#7b8980",
        "primary": "#39FF88", "primary_hover": "#73ffa9", "primary_pressed": "#21d96b",
        "on_primary": "#082619", "selected": "#283d30", "selected_text": "#dcffea",
        "heading": "#222a25", "alternate": "#171d19",
        "scroll": "#455149", "scroll_hover": "#546359", "scroll_pressed": "#63766a",
        "success_panel": "#192b21", "success_hover": "#233c2e",
        "warning_panel": "#322919", "warning_hover": "#493923",
        "error_panel": "#322229", "error_hover": "#472d35"
    },
    "light": {
        BACKGROUND: "#edf2ef", PANEL: "#ffffff", INSET: "#f5f8f6", BORDER: "#c5d1c9",
        TEXT: "#18271f", MUTED: "#465c50", ACCENT: "#08783e", SUCCESS: "#17663c",
        WARNING: "#805114", ERROR: "#9b2c44",
        "control": "#eef3ef", "hover": "#dfeae2", "pressed": "#cddfd3",
        "disabled_bg": "#e9efea", "disabled_text": "#626e66",
        "primary": "#08783e", "primary_hover": "#076b37", "primary_pressed": "#06562d",
        "on_primary": "#ffffff", "selected": "#cce8d7", "selected_text": "#16482c",
        "heading": "#e7eee9", "alternate": "#edf3ef",
        "scroll": "#9baca1", "scroll_hover": "#7c9284", "scroll_pressed": "#677f71",
        "success_panel": "#e5f4ea", "success_hover": "#d4ecdc",
        "warning_panel": "#fff2da", "warning_hover": "#f7e5c2",
        "error_panel": "#fbeaf0", "error_hover": "#f5dce5"
    }
}

PREFERENCE_PATH = Path(__file__).resolve().parents[1] / ".appearance-theme"
BUTTON_STYLES = {
    "TButton": ("control", "hover", "pressed", TEXT),
    "Primary.TButton": ("primary", "primary_hover", "primary_pressed", "on_primary"),
    "Success.TButton": ("success_panel", "success_hover", "success_panel", SUCCESS),
    "Warning.TButton": ("warning_panel", "warning_hover", "warning_panel", WARNING),
    "Danger.TButton": ("error_panel", "error_hover", "error_panel", ERROR)
}

FONT = ("Segoe UI", 10)
SMALL = ("Segoe UI", 9)
LABEL = ("Segoe UI", 10, "bold")
HEADING = ("Segoe UI", 13, "bold")
TITLE = ("Oxanium", 20, "bold")
RESULT_TITLE = ("Oxanium", 14, "bold")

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
    "sun": (
        ((12, 2), (12, 5)), ((12, 19), (12, 22)), ((2, 12), (5, 12)), ((19, 12), (22, 12)),
        ((5, 5), (7, 7)), ((17, 17), (19, 19)), ((5, 19), (7, 17)), ((17, 7), (19, 5))
    ),
    "moon": (((20, 15), (17, 20), (12, 22), (7, 20), (4, 16), (3, 12), (5, 7),
              (10, 3), (9, 7), (10, 11), (13, 14), (17, 15), (20, 15)),),
}
ICON_ELLIPSES = {
    "camera": ((8, 9, 16, 17),), "image": ((7, 7, 10, 10),),
    "search": ((3, 3, 16, 16),), "users": ((5, 4, 13, 12),), "sun": ((7, 7, 17, 17),)
}
ICON_BOXES = {"image": (3, 4, 21, 20), "lock": (5, 11, 19, 21)}


class Theme:
    def __init__(self, root):
        self.root = root
        self.widgets = WeakKeyDictionary()
        self.icons = {}
        root.app_theme = self
        try:
            preference = PREFERENCE_PATH.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeError):
            preference = "dark"

        self.apply(preference if preference in PALETTES else "dark")

    def apply(self, mode):
        self.mode = mode
        self.palette = PALETTES[mode]
        configure_theme(self.root, self.palette)
        for widget, options in list(self.widgets.items()):
            if widget.winfo_exists():
                self.update_colors(widget, options)
        for (name, role, size), photo in self.icons.items():
            photo.paste(draw_icon(name, self.palette[role], size))

    def toggle(self):
        self.apply("light" if self.mode == "dark" else "dark")
        try:
            PREFERENCE_PATH.write_text(self.mode + "\n", encoding="utf-8")
        except OSError:
            logging.getLogger(__name__).warning("No se pudo guardar la preferencia de apariencia.")

    def update_colors(self, widget, options):
        widget.configure(**{option: self.palette[role] for option, role in options.items()})


def theme_for(widget):
    return widget._root().app_theme


def colors(widget, **options):
    theme = theme_for(widget)
    theme.widgets.setdefault(widget, {}).update(options)
    theme.update_colors(widget, options)
    return widget


def frame(parent, *, bg=BACKGROUND, **options):
    return colors(tk.Frame(parent, **options), bg=bg)


def label(parent, *, bg=BACKGROUND, fg=TEXT, **options):
    return colors(tk.Label(parent, **options), bg=bg, fg=fg)


def icon_image(master, name, color=MUTED, size=18):
    theme = theme_for(master)
    key = (name, color, size)
    if key not in theme.icons:
        theme.icons[key] = ImageTk.PhotoImage(draw_icon(name, theme.palette[color], size), master=theme.root)
    return theme.icons[key]


def draw_icon(name, color, size):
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

    return image.resize((size, size), Image.Resampling.LANCZOS)


def button(parent, text, command, *, icon=None, style="TButton", **options):
    widget = ttk.Button(parent, text=text, command=command, style=style, **options)
    if icon is not None:
        set_button_icon(widget, icon, style)
    return widget


def set_button_icon(widget, icon, style="TButton"):
    normal = icon_image(widget, icon, BUTTON_STYLES[style][3])
    disabled = icon_image(widget, icon, "disabled_text")
    widget.configure(image=(normal, "disabled", disabled), compound="left")


def surface(parent, **options):
    return colors(tk.Frame(parent, highlightthickness=1, **options), bg=PANEL, highlightbackground=BORDER)


def configure_theme(root, palette):
    style = ttk.Style(root)
    style.theme_use("clam")
    p = palette
    bg, panel, inset, border = (p[role] for role in (BACKGROUND, PANEL, INSET, BORDER))
    text, muted, accent = (p[role] for role in (TEXT, MUTED, ACCENT))
    style.configure(".", background=bg, foreground=text, font=FONT)

    style.layout("TButton", [
        ("Button.border", {"sticky": "nsew", "children": [
            ("Button.padding", {"sticky": "nsew", "children": [("Button.label", {"sticky": "nsew"})]})
        ]})
    ])
    for name, roles in BUTTON_STYLES.items():
        base, hover, pressed, foreground = (p[role] for role in roles)
        style.configure(
            name, padding=(12, 8), background=base, foreground=foreground, bordercolor=border,
            lightcolor=base, darkcolor=base, borderwidth=2, relief="flat"
        )
        background = [("disabled", p["disabled_bg"]), ("pressed", pressed), ("active", hover)]
        style.map(
            name, background=background, lightcolor=background, darkcolor=background,
            bordercolor=[("focus", "!disabled", accent)], relief=[("focus", "!disabled", "solid")],
            foreground=[("disabled", p["disabled_text"])]
        )

    style.configure(
        "TEntry", padding=(9, 7), fieldbackground=inset, foreground=text, insertcolor=text,
        selectbackground=p["selected"], selectforeground=p["selected_text"], bordercolor=border,
        lightcolor=inset, darkcolor=inset
    )
    style.map(
        "TEntry", fieldbackground=[("disabled", p["disabled_bg"])], foreground=[("disabled", muted)],
        bordercolor=[("focus", accent)], selectbackground=[("!focus", p["selected"])],
        selectforeground=[("!focus", p["selected_text"])]
    )
    style.configure(
        "TNotebook", background=bg, bordercolor=bg, lightcolor=bg,
        darkcolor=bg, borderwidth=0, tabmargins=(0, 0, 0, 0)
    )
    style.map("TNotebook", background=[("active", bg), ("disabled", bg)])
    style.configure(
        "TNotebook.Tab", background=bg, foreground=muted, padding=(15, 9), borderwidth=0,
        bordercolor=bg, lightcolor=bg, darkcolor=bg, focuscolor=accent, font=LABEL
    )
    tab_colors = [("selected", p["selected"]), ("active", panel)]
    style.map(
        "TNotebook.Tab", background=tab_colors, bordercolor=tab_colors, lightcolor=tab_colors,
        darkcolor=tab_colors, padding=[],
        foreground=[("selected", p["selected_text"]), ("active", text)], expand=[("selected", (0, 0, 0, 0))]
    )
    style.configure(
        "Treeview", background=inset, fieldbackground=inset, foreground=text, rowheight=33,
        bordercolor=border, lightcolor=inset, darkcolor=inset, relief="flat"
    )
    style.map("Treeview", background=[("selected", p["selected"])], foreground=[("selected", p["selected_text"])])
    style.configure(
        "Treeview.Heading", background=p["heading"], foreground=muted, font=SMALL, padding=(7, 8),
        bordercolor=border, lightcolor=p["heading"], darkcolor=p["heading"], relief="flat"
    )
    style.map("Treeview.Heading", background=[("active", p["hover"])])
    style.configure(
        "TScrollbar", background=p["scroll"], troughcolor=inset, bordercolor=inset,
        arrowcolor=text, lightcolor=p["scroll"], darkcolor=p["scroll"], arrowsize=12, gripcount=0
    )
    scroll_colors = [("pressed", p["scroll_pressed"]), ("active", p["scroll_hover"])]
    style.map("TScrollbar", background=scroll_colors, lightcolor=scroll_colors, darkcolor=scroll_colors)
    style.configure(
        "Horizontal.TProgressbar", background=accent, troughcolor=inset, bordercolor=inset,
        lightcolor=accent, darkcolor=accent, thickness=5
    )


def style_window_frame(window):
    if sys.platform != "win32":
        return

    try:
        handle = ctypes.c_void_p(int(str(window.wm_frame()), 0))
        palette = theme_for(window).palette
        for attribute, color in ((35, palette[BACKGROUND]), (36, palette[TEXT])):
            colorref = ctypes.c_uint(int.from_bytes(bytes.fromhex(color[1:]), "little"))
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                handle, attribute, ctypes.byref(colorref), ctypes.sizeof(colorref)
            )
    except (AttributeError, OSError, tk.TclError, ValueError):
        pass
