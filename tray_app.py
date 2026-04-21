"""
tray_app.py — Windows system tray icon for SnipDesk.

Uses pystray + Pillow.  The tray icon is generated programmatically —
no external .ico file required.
"""

import queue
import threading

try:
    from PIL import Image, ImageDraw, ImageFont
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

try:
    import pystray
    from pystray import MenuItem as Item, Menu
    PYSTRAY_AVAILABLE = True
except ImportError:
    PYSTRAY_AVAILABLE = False


class TrayApp:
    """
    Manages the system-tray icon and its right-click menu.

    All user actions put messages on *gui_queue* so the main tkinter
    thread can handle them safely.

    Messages produced:
      {'type': 'SHOW_MAIN_WINDOW'}
      {'type': 'SET_ENABLED', 'enabled': bool}
      {'type': 'EXIT'}
    """

    def __init__(self, gui_queue: queue.Queue):
        self._queue = gui_queue
        self._icon = None
        self._enabled = True

    # ------------------------------------------------------------------
    # Icon image
    # ------------------------------------------------------------------

    def _make_icon_image(self) -> 'Image.Image':
        size = 64
        img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Rounded square background (accent blue)
        bg = (74, 144, 217, 255)
        r = 14
        draw.rounded_rectangle([0, 0, size - 1, size - 1], radius=r, fill=bg)

        # White "S" glyph — try to load a system font, fallback to default
        text = "S"
        text_color = (255, 255, 255, 255)
        try:
            # Windows system font
            font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 38)
        except Exception:
            try:
                font = ImageFont.truetype("arial.ttf", 38)
            except Exception:
                font = ImageFont.load_default()

        # Centre the glyph
        try:
            bbox = draw.textbbox((0, 0), text, font=font)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
        except AttributeError:
            tw, th = draw.textsize(text, font=font)

        x = (size - tw) // 2 - (bbox[0] if hasattr(draw, 'textbbox') else 0)
        y = (size - th) // 2 - (bbox[1] if hasattr(draw, 'textbbox') else 0)
        # Recompute cleanly
        try:
            bbox = draw.textbbox((0, 0), text, font=font)
            x = (size - (bbox[2] - bbox[0])) // 2 - bbox[0]
            y = (size - (bbox[3] - bbox[1])) // 2 - bbox[1]
        except Exception:
            x, y = 14, 10

        draw.text((x, y), text, fill=text_color, font=font)
        return img

    # ------------------------------------------------------------------
    # Menu callbacks
    # ------------------------------------------------------------------

    def _on_open(self, icon=None, item=None) -> None:
        self._queue.put({'type': 'SHOW_MAIN_WINDOW'})

    def _on_toggle(self, icon=None, item=None) -> None:
        self._enabled = not self._enabled
        self._queue.put({'type': 'SET_ENABLED', 'enabled': self._enabled})
        if self._icon:
            self._icon.update_menu()

    def _on_exit(self, icon=None, item=None) -> None:
        self._queue.put({'type': 'EXIT'})
        if self._icon:
            self._icon.stop()

    def _toggle_label(self, item) -> str:
        return 'Disable Expansion' if self._enabled else 'Enable Expansion'

    def _build_menu(self):
        return Menu(
            Item('Open SnipDesk', self._on_open, default=True),
            Item(self._toggle_label, self._on_toggle),
            Menu.SEPARATOR,
            Item('Exit', self._on_exit),
        )

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def run_in_thread(self) -> None:
        """Spawn the pystray icon on a daemon thread. Non-blocking."""
        if not PYSTRAY_AVAILABLE or not PIL_AVAILABLE:
            print("[SnipDesk] pystray/Pillow not available — tray icon disabled.")
            return
        t = threading.Thread(target=self._run, daemon=True)
        t.start()

    def _run(self) -> None:
        try:
            icon_image = self._make_icon_image()
            self._icon = pystray.Icon(
                name='SnipDesk',
                icon=icon_image,
                title='SnipDesk — text expander',
                menu=self._build_menu(),
            )
            self._icon.run()
        except Exception as exc:
            print(f"[SnipDesk] Tray icon error: {exc}")

    def show_notification(self, title: str, message: str) -> None:
        """Show a balloon/toast notification from the tray icon."""
        if self._icon:
            try:
                self._icon.notify(message, title)
            except Exception:
                pass
