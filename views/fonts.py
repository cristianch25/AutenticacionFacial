from contextlib import contextmanager
import ctypes
from pathlib import Path
import sys


FONT_PATH = Path(__file__).resolve().parents[1] / "assets" / "fonts" / "Oxanium-Bold.ttf"
PRIVATE_FONT = 0x10


@contextmanager
def bundled_font():
    if sys.platform != "win32":
        yield
        return

    gdi = ctypes.windll.gdi32
    font = ctypes.c_wchar_p(str(FONT_PATH))
    loaded = gdi.AddFontResourceExW(font, PRIVATE_FONT, None)
    try:
        yield
    finally:
        if loaded:
            gdi.RemoveFontResourceExW(font, PRIVATE_FONT, None)
