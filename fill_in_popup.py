"""
fill_in_popup.py — Fill-in field popup dialog for SnipDesk.

Appears when a snippet body contains [Field Name] or [Option A | Option B]
tokens.  Always-on-top, modal within the app.  After the user confirms,
it substitutes values into the body and pastes via clipboard + Ctrl+V.
"""

import re
import time
import queue
import threading
import tkinter as tk
from tkinter import ttk
from typing import Optional

import pyperclip

try:
    from pynput.keyboard import Controller, Key
    PYNPUT_AVAILABLE = True
except ImportError:
    PYNPUT_AVAILABLE = False

_FILL_PATTERN = re.compile(r'\[([^\[\]]+)\]')


class FillInPopup(tk.Toplevel):
    """
    Modal popup that collects user input for snippet fill-in fields.

    Parameters
    ----------
    parent        : tk.Tk root window
    body          : snippet body after date-token resolution
    fields        : list of field dicts from listener.parse_fill_fields()
    snippet_id    : used to call increment_usage after successful paste
    snippet_manager : SnippetManager instance
    keyboard_listener : KeyboardListener instance (for clear_suppression)
    gui_queue     : the shared queue (unused here but kept for symmetry)
    theme         : colour-scheme dict from MainWindow._get_theme()
    """

    def __init__(
        self,
        parent: tk.Tk,
        body: str,
        fields: list,
        snippet_id: str,
        snippet_manager,
        keyboard_listener,
        gui_queue: queue.Queue,
        theme: dict,
    ):
        super().__init__(parent)
        self.title("SnipDesk — Fill In Fields")
        self.resizable(False, False)

        # Always on top; no taskbar button on Windows
        self.attributes('-topmost', True)
        try:
            self.attributes('-toolwindow', True)
        except tk.TclError:
            pass

        self.grab_set()  # modal — blocks interaction with parent window

        self._body = body
        self._fields = fields
        self._snippet_id = snippet_id
        self._mgr = snippet_manager
        self._listener = keyboard_listener
        self._theme = theme

        # Maps placeholder string → tk.StringVar
        self._vars: dict[str, tk.StringVar] = {}
        # Ordered list of input widgets (for Tab-focus cycling)
        self._widgets: list[tk.Widget] = []

        self.configure(bg=theme['bg'])
        self._build_ui()
        self._center()

        # Key bindings
        self.bind('<Return>', lambda _e: self._on_confirm())
        self.bind('<Escape>', lambda _e: self._on_cancel())

        # Focus first widget
        if self._widgets:
            self._widgets[0].focus_set()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        t = self._theme
        PAD = 16

        # Header
        hdr = tk.Frame(self, bg=t['accent'], height=4)
        hdr.pack(fill='x')

        tk.Label(
            self,
            text="Fill in the fields and press Enter to insert.",
            bg=t['bg'], fg=t['muted'],
            font=('Segoe UI', 9),
            anchor='w',
        ).pack(padx=PAD, pady=(12, 2), fill='x')

        # Fields grid
        grid = tk.Frame(self, bg=t['bg'])
        grid.pack(padx=PAD, pady=8, fill='x')
        grid.columnconfigure(1, weight=1)

        for i, field in enumerate(self._fields):
            placeholder = field['placeholder']

            tk.Label(
                grid,
                text=field['label'] + ':',
                bg=t['bg'], fg=t['text'],
                font=('Segoe UI', 9, 'bold'),
                anchor='w',
            ).grid(row=i, column=0, sticky='w', padx=(0, 10), pady=4)

            var = tk.StringVar()
            self._vars[placeholder] = var

            if field['type'] == 'dropdown':
                options = field['options']
                widget = ttk.Combobox(
                    grid,
                    textvariable=var,
                    values=options,
                    state='readonly',
                    width=32,
                )
                widget.current(0)
                # Style the combobox to match theme
                style = ttk.Style(self)
                style.configure('Fill.TCombobox', fieldbackground=t['input_bg'],
                                 background=t['input_bg'], foreground=t['text'])
                widget.configure(style='Fill.TCombobox')
            else:
                widget = tk.Entry(
                    grid,
                    textvariable=var,
                    width=34,
                    bg=t['input_bg'], fg=t['text'],
                    insertbackground=t['text'],
                    relief='flat',
                    highlightthickness=1,
                    highlightcolor=t['accent'],
                    highlightbackground=t.get('border', '#CCCCCC'),
                    font=('Segoe UI', 9),
                )

            widget.grid(row=i, column=1, sticky='ew', pady=4)
            self._widgets.append(widget)

            # Tab moves focus to next field manually (Combobox swallows Tab)
            widget.bind('<Tab>', self._focus_next)

        # Divider
        tk.Frame(self, bg=t.get('border', '#CCCCCC'), height=1).pack(fill='x', padx=PAD)

        # Button row
        btn_row = tk.Frame(self, bg=t['bg'])
        btn_row.pack(padx=PAD, pady=10)

        confirm_btn = tk.Button(
            btn_row,
            text='Confirm  (Enter)',
            command=self._on_confirm,
            bg=t['accent'], fg='white',
            activebackground=t.get('accent_hover', '#357ABD'),
            activeforeground='white',
            font=('Segoe UI', 9, 'bold'),
            relief='flat', bd=0,
            padx=18, pady=7,
            cursor='hand2',
        )
        confirm_btn.pack(side='left', padx=(0, 8))

        cancel_btn = tk.Button(
            btn_row,
            text='Cancel  (Esc)',
            command=self._on_cancel,
            bg=t.get('btn_secondary', '#888888'), fg='white',
            activebackground=t.get('btn_secondary_hover', '#666666'),
            activeforeground='white',
            font=('Segoe UI', 9),
            relief='flat', bd=0,
            padx=18, pady=7,
            cursor='hand2',
        )
        cancel_btn.pack(side='left')

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _center(self) -> None:
        self.update_idletasks()
        w = self.winfo_reqwidth()
        h = self.winfo_reqheight()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        self.geometry(f'{w}x{h}+{x}+{y}')

    def _focus_next(self, event: tk.Event) -> str:
        try:
            idx = self._widgets.index(event.widget)
            nxt = self._widgets[(idx + 1) % len(self._widgets)]
            nxt.focus_set()
        except (ValueError, IndexError):
            pass
        return 'break'

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _on_confirm(self) -> None:
        # Build substituted body — replace each [placeholder] with its value
        result = self._body
        for placeholder, var in self._vars.items():
            value = var.get().strip()
            if not value:
                value = f'[{placeholder}]'  # keep placeholder if left blank
            result = result.replace(f'[{placeholder}]', value)

        self.destroy()
        self._do_paste(result)

    def _on_cancel(self) -> None:
        self.destroy()
        # Release the suppression flag so typing works again
        self._listener.clear_suppression()

    def _do_paste(self, text: str) -> None:
        """Paste *text* at the cursor position and release suppression."""

        def _paste_worker():
            # Save original clipboard
            try:
                original = pyperclip.paste()
            except Exception:
                original = ''

            try:
                pyperclip.copy(text)
            except Exception as exc:
                print(f"[SnipDesk] Clipboard copy error: {exc}")
                self._listener.clear_suppression()
                return

            time.sleep(0.06)

            if PYNPUT_AVAILABLE:
                ctrl = Controller()
                ctrl.press(Key.ctrl)
                ctrl.press('v')
                ctrl.release('v')
                ctrl.release(Key.ctrl)
            else:
                # Fallback: leave text in clipboard; user pastes manually
                print("[SnipDesk] pynput not available; text copied to clipboard.")

            # Increment usage
            try:
                self._mgr.increment_usage(self._snippet_id)
            except Exception:
                pass

            # Restore original clipboard
            time.sleep(0.20)
            try:
                pyperclip.copy(original)
            except Exception:
                pass

            # Release suppression so the listener is active again
            self._listener.clear_suppression()

        threading.Thread(target=_paste_worker, daemon=True).start()
