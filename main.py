"""
main.py — SnipDesk entry point.

Resolves the data directory, wires all modules together, and enters the
tkinter main loop.  Works both when run from source (python main.py) and
when packaged as a frozen PyInstaller .exe.
"""

import os
import sys
import queue

# ---------------------------------------------------------------------------
# Determine where to read/write snippets.json.
# For a frozen exe:   next to SnipDesk.exe
# For dev:            same directory as main.py
# ---------------------------------------------------------------------------
if getattr(sys, 'frozen', False):
    APP_DIR = os.path.dirname(sys.executable)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))

SNIPPETS_PATH = os.path.join(APP_DIR, 'snippets.json')


def _fix_dpi() -> None:
    """Enable DPI-aware rendering on Windows so the window isn't blurry."""
    if sys.platform != 'win32':
        return
    try:
        import ctypes
        # PROCESS_PER_MONITOR_DPI_AWARE = 2 (best); SYSTEM_AWARE = 1 (safe fallback)
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except (AttributeError, OSError):
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def _single_instance_guard() -> None:
    """
    Prevent two instances from running simultaneously on Windows.
    Uses a named Win32 mutex.  Non-blocking — exits if mutex already exists.
    """
    if sys.platform != 'win32':
        return
    try:
        import ctypes
        mutex = ctypes.windll.kernel32.CreateMutexW(None, False, 'SnipDesk_SingleInstance')
        if ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            import tkinter as tk
            from tkinter import messagebox
            _r = tk.Tk()
            _r.withdraw()
            messagebox.showinfo(
                'SnipDesk',
                'SnipDesk is already running.\n'
                'Check the system tray (bottom-right of the taskbar).',
            )
            _r.destroy()
            sys.exit(0)
    except Exception:
        pass


def main() -> None:
    _fix_dpi()
    _single_instance_guard()

    # Shared communication queue between all threads and the GUI
    gui_queue: queue.Queue = queue.Queue()

    from snippets import SnippetManager
    from listener import KeyboardListener
    from gui.main_window import MainWindow
    from gui.tray_app import TrayApp

    # Instantiate core objects
    mgr = SnippetManager(SNIPPETS_PATH)
    listener = KeyboardListener(snippet_manager=mgr, gui_queue=gui_queue)

    # Main window (also the tkinter Tk root)
    app = MainWindow(
        snippet_manager=mgr,
        keyboard_listener=listener,
        gui_queue=gui_queue,
    )

    # System tray
    tray = TrayApp(gui_queue=gui_queue)

    # Start background threads before entering mainloop
    listener.start()
    tray.run_in_thread()

    # Block here until app.destroy() is called
    app.mainloop()


if __name__ == '__main__':
    main()
