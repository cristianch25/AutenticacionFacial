import tkinter as tk

from diagnostics import configure_terminal_diagnostics
from views.fonts import bundled_font
from views.main_view import MainView


def main():
    configure_terminal_diagnostics()
    with bundled_font():
        root = tk.Tk()
        MainView(root)
        root.mainloop()


if __name__ == "__main__":
    main()
