"""
listener.py — Global keyboard listener and text-expansion engine for SnipDesk.

Architecture:
  - KeyboardListener runs pynput on a daemon background thread.
  - On each keypress it maintains a rolling character buffer.
  - When the buffer ends with a known abbreviation it spawns a short-lived
    expansion thread that sends backspaces and either pastes directly or
    signals the GUI to show a fill-in popup.
  - A threading.Event (_suppressing) blocks re-triggering while an
    expansion is in flight.
"""

import re
import time
import queue
import threading
from typing import Optional

try:
    import pyperclip
    PYPERCLIP_AVAILABLE = True
except ImportError:
    pyperclip = None  # type: ignore
    PYPERCLIP_AVAILABLE = False

try:
    from pynput import keyboard as _kb
    from pynput.keyboard import Key, Controller
    PYNPUT_AVAILABLE = True
except Exception:
    PYNPUT_AVAILABLE = False

from date_utils import resolve_date_tokens

# ---------------------------------------------------------------------------
# Fill-field parsing — module-level so it can be unit-tested independently
# ---------------------------------------------------------------------------

_FILL_PATTERN = re.compile(r'\[([^\[\]]+)\]')


def parse_fill_fields(body: str) -> list:
    """
    Parse [Field Name] and [Option A | Option B] tokens in *body*.

    Returns a list of field descriptors (dicts) in the order they appear.
    Duplicate labels are deduplicated (same label → same widget, same value).

    Each descriptor:
      {
        "label":       str,          # display label in the popup
        "placeholder": str,          # the exact text inside [...] used for substitution
        "type":        "text"|"dropdown",
        "options":     list[str]|None,
      }
    """
    fields = []
    seen = set()
    for m in _FILL_PATTERN.finditer(body):
        inner = m.group(1)
        if inner in seen:
            continue
        seen.add(inner)
        if '|' in inner:
            options = [o.strip() for o in inner.split('|')]
            # Use the full inner text (with pipes) as the placeholder so
            # substitution targets exactly what is in the body.
            fields.append({
                'label': inner,         # e.g. "Yes | No" — shown as the field label
                'placeholder': inner,
                'type': 'dropdown',
                'options': options,
            })
        else:
            fields.append({
                'label': inner,
                'placeholder': inner,
                'type': 'text',
                'options': None,
            })
    return fields


# ---------------------------------------------------------------------------
# Keyboard listener
# ---------------------------------------------------------------------------

_BUFFER_MAX = 60

# Keys that reset the buffer without adding a character.
# Built lazily so the module can be imported even when pynput is absent.
def _build_reset_keys():
    if not PYNPUT_AVAILABLE:
        return set()
    return {
        Key.esc, Key.enter, Key.tab,
        Key.up, Key.down, Key.left, Key.right,
        Key.home, Key.end, Key.page_up, Key.page_down,
        Key.f1, Key.f2, Key.f3, Key.f4, Key.f5,
        Key.f6, Key.f7, Key.f8, Key.f9, Key.f10,
        Key.f11, Key.f12,
    }

_RESET_KEYS = _build_reset_keys()


class KeyboardListener:
    """
    Monitors all keystrokes system-wide and triggers snippet expansion when
    the typed character buffer ends with a known abbreviation.
    """

    def __init__(self, snippet_manager, gui_queue: queue.Queue):
        self._mgr = snippet_manager
        self._queue = gui_queue

        self._buffer: list[str] = []
        self._abbrev_map: dict = {}
        self._lock = threading.Lock()

        self._controller: Optional[Controller] = Controller() if PYNPUT_AVAILABLE else None
        self._listener = None
        self._suppressing = threading.Event()
        self._enabled = True

        self.refresh_abbreviations()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start(self) -> None:
        if not PYNPUT_AVAILABLE:
            print("[SnipDesk] pynput not available — keyboard listener disabled.")
            return
        self._listener = _kb.Listener(
            on_press=self._on_press,
            on_release=self._on_release,
            suppress=False,
        )
        self._listener.daemon = True
        self._listener.start()

    def stop(self) -> None:
        if self._listener:
            try:
                self._listener.stop()
            except Exception:
                pass

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        if not enabled:
            with self._lock:
                self._buffer.clear()

    def is_enabled(self) -> bool:
        return self._enabled

    def refresh_abbreviations(self) -> None:
        """Rebuild the abbreviation lookup table. Call after any snippet CRUD."""
        new_map = self._mgr.get_abbreviation_map()
        with self._lock:
            self._abbrev_map = new_map

    def clear_suppression(self) -> None:
        """Called by the GUI after a fill-in popup completes its paste."""
        self._suppressing.clear()

    # ------------------------------------------------------------------
    # pynput callbacks
    # ------------------------------------------------------------------

    def _on_press(self, key) -> None:
        if self._suppressing.is_set() or not self._enabled:
            return

        with self._lock:
            if key == Key.backspace:
                if self._buffer:
                    self._buffer.pop()
                return

            if key in _RESET_KEYS:
                self._buffer.clear()
                return

            char = self._key_to_char(key)
            if char is None:
                # Modifier key or other special key — reset buffer to be safe
                # (avoids stale partial matches when focus changes)
                if hasattr(key, 'value'):
                    self._buffer.clear()
                return

            # Space and punctuation characters that can't be part of any
            # abbreviation also reset the buffer — but we still add them so
            # that abbreviations ending in a letter are matched correctly.
            self._buffer.append(char)
            if len(self._buffer) > _BUFFER_MAX:
                self._buffer.pop(0)

            self._check_for_match()

    def _on_release(self, key) -> None:
        pass  # required by pynput API

    @staticmethod
    def _key_to_char(key) -> Optional[str]:
        try:
            return key.char
        except AttributeError:
            return None

    # ------------------------------------------------------------------
    # Matching
    # ------------------------------------------------------------------

    def _check_for_match(self) -> None:
        """Called while self._lock is held."""
        buf = ''.join(self._buffer)
        for abbrev, snippet in self._abbrev_map.items():
            if buf.endswith(abbrev):
                self._buffer.clear()
                t = threading.Thread(
                    target=self._do_expand,
                    args=(snippet, len(abbrev)),
                    daemon=True,
                )
                t.start()
                break

    # ------------------------------------------------------------------
    # Expansion
    # ------------------------------------------------------------------

    def _do_expand(self, snippet: dict, abbrev_len: int) -> None:
        self._suppressing.set()
        try:
            # Small pause lets the last typed character land in the target app
            time.sleep(0.06)

            # Erase the abbreviation
            for _ in range(abbrev_len):
                self._controller.press(Key.backspace)
                self._controller.release(Key.backspace)
                time.sleep(0.012)

            # Resolve date tokens
            body = resolve_date_tokens(snippet['body'])

            # Detect fill-in fields
            fields = parse_fill_fields(body)

            if fields:
                # Signal GUI thread to show the fill-in popup.
                # Suppression stays set — cleared by GUI after paste.
                self._queue.put({
                    'type': 'SHOW_FILL_POPUP',
                    'snippet_id': snippet['id'],
                    'body': body,
                    'fields': fields,
                })
                # Do NOT clear suppression here
            else:
                self._paste_text(body)
                self._mgr.increment_usage(snippet['id'])
                self._suppressing.clear()

        except Exception as exc:
            print(f"[SnipDesk] Expansion error: {exc}")
            self._suppressing.clear()

    def _paste_text(self, text: str) -> None:
        """Save clipboard → copy text → Ctrl+V → restore clipboard."""
        try:
            original = pyperclip.paste() if PYPERCLIP_AVAILABLE else ''
        except Exception:
            original = ''

        try:
            if PYPERCLIP_AVAILABLE:
                pyperclip.copy(text)
        except Exception as exc:
            print(f"[SnipDesk] Clipboard copy failed: {exc}")
            return

        time.sleep(0.05)

        self._controller.press(Key.ctrl)
        self._controller.press('v')
        self._controller.release('v')
        self._controller.release(Key.ctrl)

        # Restore original clipboard content after the paste has landed
        def _restore():
            time.sleep(0.20)
            try:
                if PYPERCLIP_AVAILABLE and original is not None:
                    pyperclip.copy(original)
            except Exception:
                pass

        threading.Thread(target=_restore, daemon=True).start()
