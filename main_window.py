"""
main_window.py — Main 3-column snippet manager window for SnipDesk.

Layout
------
  [Top bar: search | New | Dark Mode | Export | Import]
  ┌──────────────┬──────────────────┬───────────────────────────────┐
  │  Left        │  Middle          │  Right                        │
  │  Sidebar     │  Snippet list    │  Detail / edit panel          │
  │  ~180 px     │  ~280 px         │  expands                      │
  └──────────────┴──────────────────┴───────────────────────────────┘

Starts hidden (withdrawn).  Shows when tray sends SHOW_MAIN_WINDOW.
Closing the window hides it to tray rather than quitting.
"""

import queue
import re
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import json
import os

from date_utils import resolve_date_tokens
from listener import parse_fill_fields

# ---------------------------------------------------------------------------
# Colour themes
# ---------------------------------------------------------------------------

LIGHT_THEME = {
    'bg':              '#F5F7FA',
    'sidebar':         '#EAECEF',
    'sidebar_active':  '#D0D5DE',
    'card':            '#FFFFFF',
    'card_hover':      '#EDF2FB',
    'card_selected':   '#D6E8FF',
    'accent':          '#4A90D9',
    'accent_hover':    '#357ABD',
    'text':            '#1A1A2E',
    'muted':           '#6B7280',
    'border':          '#D1D5DB',
    'input_bg':        '#FFFFFF',
    'btn_secondary':   '#6B7280',
    'btn_secondary_hover': '#4B5563',
    'pill_bg':         '#4A90D9',
    'pill_text':       '#FFFFFF',
    'tag_bg':          '#E0E7FF',
    'tag_text':        '#3730A3',
    'header_bg':       '#FFFFFF',
    'divider':         '#E5E7EB',
    'save_btn':        '#16A34A',
    'save_btn_hover':  '#15803D',
    'delete_btn':      '#DC2626',
    'delete_btn_hover':'#B91C1C',
}

DARK_THEME = {
    'bg':              '#1E2130',
    'sidebar':         '#252836',
    'sidebar_active':  '#2D3148',
    'card':            '#252836',
    'card_hover':      '#2D3148',
    'card_selected':   '#1E3A5F',
    'accent':          '#5B9BD5',
    'accent_hover':    '#4A87C2',
    'text':            '#E8EAF0',
    'muted':           '#9CA3AF',
    'border':          '#374151',
    'input_bg':        '#2D3148',
    'btn_secondary':   '#4B5563',
    'btn_secondary_hover': '#374151',
    'pill_bg':         '#5B9BD5',
    'pill_text':       '#FFFFFF',
    'tag_bg':          '#1E3A5F',
    'tag_text':        '#93C5FD',
    'header_bg':       '#252836',
    'divider':         '#374151',
    'save_btn':        '#16A34A',
    'save_btn_hover':  '#15803D',
    'delete_btn':      '#DC2626',
    'delete_btn_hover':'#B91C1C',
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_button(parent, text, command, bg, fg='white',
                 hover_bg=None, font=('Segoe UI', 9), padx=12, pady=5,
                 bold=False):
    f = ('Segoe UI', 9, 'bold') if bold else font
    btn = tk.Button(
        parent, text=text, command=command,
        bg=bg, fg=fg,
        activebackground=hover_bg or bg,
        activeforeground=fg,
        font=f, relief='flat', bd=0,
        padx=padx, pady=pady, cursor='hand2',
    )
    if hover_bg:
        btn.bind('<Enter>', lambda _e: btn.configure(bg=hover_bg))
        btn.bind('<Leave>', lambda _e: btn.configure(bg=bg))
    return btn


def _parse_tags(raw: str) -> list:
    return [t.strip().lower() for t in re.split(r'[,\s]+', raw) if t.strip()]


# ---------------------------------------------------------------------------
# Snippet card widget (middle column)
# ---------------------------------------------------------------------------

class SnippetCard(tk.Frame):
    """A single row in the snippet list."""

    def __init__(self, parent, snippet: dict, on_select, theme: dict):
        super().__init__(parent, bg=theme['card'], cursor='hand2')
        self._snippet = snippet
        self._on_select = on_select
        self._theme = theme
        self._selected = False
        self._build(theme)
        self._bind_all_children()

    def _build(self, t: dict) -> None:
        self.configure(bg=t['card'])
        inner = tk.Frame(self, bg=t['card'], padx=10, pady=8)
        inner.pack(fill='both', expand=True)

        # Row 1: name + abbreviation pill
        row1 = tk.Frame(inner, bg=t['card'])
        row1.pack(fill='x')

        tk.Label(
            row1, text=self._snippet.get('name', '(unnamed)'),
            bg=t['card'], fg=t['text'],
            font=('Segoe UI', 10, 'bold'), anchor='w',
        ).pack(side='left')

        abbrev = self._snippet.get('abbreviation', '')
        if abbrev:
            pill = tk.Label(
                row1, text=abbrev,
                bg=t['pill_bg'], fg=t['pill_text'],
                font=('Segoe UI', 8, 'bold'),
                padx=6, pady=1,
            )
            pill.pack(side='left', padx=(6, 0))

        # Row 2: tags + usage count
        row2 = tk.Frame(inner, bg=t['card'])
        row2.pack(fill='x', pady=(3, 0))

        tags = self._snippet.get('tags', [])
        for tag in tags[:4]:  # show max 4 tags
            tk.Label(
                row2, text=tag,
                bg=t['tag_bg'], fg=t['tag_text'],
                font=('Segoe UI', 7),
                padx=5, pady=1,
            ).pack(side='left', padx=(0, 3))

        usage = self._snippet.get('usage_count', 0)
        if usage > 0:
            tk.Label(
                row2, text=f'×{usage}',
                bg=t['card'], fg=t['muted'],
                font=('Segoe UI', 8),
            ).pack(side='right')

        # Bottom divider
        tk.Frame(self, bg=t['divider'], height=1).pack(fill='x')

    def _bind_all_children(self) -> None:
        for w in [self] + list(self.winfo_children()) + \
                  [c for child in self.winfo_children() for c in child.winfo_children()]:
            try:
                w.bind('<Button-1>', self._handle_click)
                w.bind('<Enter>', self._on_enter)
                w.bind('<Leave>', self._on_leave)
            except tk.TclError:
                pass

    def _handle_click(self, _event=None) -> None:
        self._on_select(self._snippet)

    def _on_enter(self, _event=None) -> None:
        if not self._selected:
            self._set_bg(self._theme['card_hover'])

    def _on_leave(self, _event=None) -> None:
        if not self._selected:
            self._set_bg(self._theme['card'])

    def set_selected(self, selected: bool) -> None:
        self._selected = selected
        self._set_bg(self._theme['card_selected'] if selected else self._theme['card'])

    def _set_bg(self, color: str) -> None:
        for w in [self] + list(self.winfo_children()) + \
                  [c for child in self.winfo_children() for c in child.winfo_children()]:
            try:
                w.configure(bg=color)
            except tk.TclError:
                pass


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------

class MainWindow(tk.Tk):

    def __init__(self, snippet_manager, keyboard_listener, gui_queue: queue.Queue):
        super().__init__()
        self.title('SnipDesk')
        self.geometry('960x660')
        self.minsize(720, 500)

        self._mgr = snippet_manager
        self._listener = keyboard_listener
        self._queue = gui_queue

        self._dark_mode = False
        self._selected_group = 'All'
        self._selected_snippet = None
        self._card_widgets: list[SnippetCard] = []

        self._search_var = tk.StringVar()
        self._search_var.trace_add('write', lambda *_: self._refresh_snippet_list())

        self._theme = LIGHT_THEME.copy()

        self._build_ui()

        # Hide on close; exit only via tray menu
        self.protocol('WM_DELETE_WINDOW', self._hide_to_tray)

        # Start the queue poll loop
        self.after(50, self._poll_queue)

        # Start minimised to tray
        self.withdraw()

    # ------------------------------------------------------------------
    # Theme
    # ------------------------------------------------------------------

    def _get_theme(self) -> dict:
        return self._theme

    def _apply_theme(self) -> None:
        self._theme = DARK_THEME.copy() if self._dark_mode else LIGHT_THEME.copy()
        t = self._theme
        self.configure(bg=t['bg'])
        # Cascade to all frames / labels via recursive re-colour
        self._recolor_widget(self)

    def _recolor_widget(self, widget) -> None:
        """Recursively attempt to apply theme bg to all child widgets."""
        t = self._theme
        cls = widget.winfo_class()
        try:
            if cls in ('Frame', 'Labelframe'):
                widget.configure(bg=t['bg'])
            elif cls == 'Label':
                widget.configure(bg=t['bg'], fg=t['text'])
            elif cls == 'Text':
                widget.configure(bg=t['input_bg'], fg=t['text'],
                                  insertbackground=t['text'])
            elif cls == 'Entry':
                widget.configure(bg=t['input_bg'], fg=t['text'],
                                  insertbackground=t['text'])
        except tk.TclError:
            pass
        for child in widget.winfo_children():
            self._recolor_widget(child)

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        t = self._theme

        # ── Top bar ────────────────────────────────────────────────────
        self._top_bar = tk.Frame(self, bg=t['header_bg'], height=54)
        self._top_bar.pack(fill='x', side='top')
        self._top_bar.pack_propagate(False)
        self._build_top_bar()

        # Thin accent line under top bar
        tk.Frame(self, bg=t['accent'], height=2).pack(fill='x')

        # ── Body: PanedWindow ─────────────────────────────────────────
        self._paned = tk.PanedWindow(
            self, orient='horizontal',
            bg=t['bg'], sashwidth=4, sashrelief='flat',
            bd=0,
        )
        self._paned.pack(fill='both', expand=True)

        self._build_sidebar()
        self._build_middle()
        self._build_right_panel()

        self._refresh_sidebar()
        self._refresh_snippet_list()

    def _build_top_bar(self) -> None:
        t = self._theme
        bar = self._top_bar

        # App name
        tk.Label(bar, text='SnipDesk', bg=t['header_bg'], fg=t['accent'],
                 font=('Segoe UI', 13, 'bold')).pack(side='left', padx=(14, 0))

        # Right-side buttons
        btn_frame = tk.Frame(bar, bg=t['header_bg'])
        btn_frame.pack(side='right', padx=10)

        self._dark_btn = _make_button(
            btn_frame, '☾ Dark', self._toggle_dark_mode,
            bg=t['btn_secondary'], hover_bg=t['btn_secondary_hover'],
        )
        self._dark_btn.pack(side='right', padx=3, pady=8)

        _make_button(btn_frame, '⇪ Export', self._export,
                     bg=t['btn_secondary'], hover_bg=t['btn_secondary_hover'],
                     ).pack(side='right', padx=3, pady=8)

        _make_button(btn_frame, '⇩ Import', self._import,
                     bg=t['btn_secondary'], hover_bg=t['btn_secondary_hover'],
                     ).pack(side='right', padx=3, pady=8)

        _make_button(btn_frame, '+ New Snippet', self._new_snippet,
                     bg=t['accent'], hover_bg=t['accent_hover'],
                     bold=True,
                     ).pack(side='right', padx=(3, 6), pady=8)

        # Search box
        search_frame = tk.Frame(bar, bg=t['header_bg'])
        search_frame.pack(side='left', padx=16, pady=10, fill='y')

        tk.Label(search_frame, text='🔍', bg=t['header_bg'], fg=t['muted'],
                 font=('Segoe UI', 10)).pack(side='left')

        self._search_entry = tk.Entry(
            search_frame, textvariable=self._search_var,
            bg=t['input_bg'], fg=t['text'],
            insertbackground=t['text'],
            relief='flat', width=28,
            font=('Segoe UI', 10),
            highlightthickness=1,
            highlightcolor=t['accent'],
            highlightbackground=t['border'],
        )
        self._search_entry.pack(side='left', padx=(4, 0), ipady=4)

    # ── Sidebar ────────────────────────────────────────────────────────

    def _build_sidebar(self) -> None:
        t = self._theme
        self._sidebar_frame = tk.Frame(self._paned, bg=t['sidebar'], width=190)
        self._paned.add(self._sidebar_frame, minsize=120, width=190)

        # Toggle collapse button
        toggle_row = tk.Frame(self._sidebar_frame, bg=t['sidebar'])
        toggle_row.pack(fill='x', pady=(8, 4))
        tk.Label(toggle_row, text='  LIBRARY', bg=t['sidebar'], fg=t['muted'],
                 font=('Segoe UI', 8, 'bold')).pack(side='left', padx=8)
        self._collapse_btn = tk.Button(
            toggle_row, text='«', bg=t['sidebar'], fg=t['muted'],
            relief='flat', bd=0, font=('Segoe UI', 10),
            command=self._toggle_sidebar, cursor='hand2',
        )
        self._collapse_btn.pack(side='right', padx=6)

        # Scrollable group list
        self._sidebar_scroll = tk.Frame(self._sidebar_frame, bg=t['sidebar'])
        self._sidebar_scroll.pack(fill='both', expand=True, pady=(0, 8))

    def _refresh_sidebar(self) -> None:
        t = self._theme
        for w in self._sidebar_scroll.winfo_children():
            w.destroy()

        views = ['All', 'Recently Used', 'Pinned']
        groups = self._mgr.get_groups()

        def _make_group_btn(label):
            active = (label == self._selected_group)
            bg = t['sidebar_active'] if active else t['sidebar']
            fg = t['accent'] if active else t['text']
            btn = tk.Button(
                self._sidebar_scroll, text=f'  {label}',
                bg=bg, fg=fg,
                activebackground=t['sidebar_active'], activeforeground=t['accent'],
                relief='flat', bd=0, anchor='w',
                font=('Segoe UI', 9, 'bold') if active else ('Segoe UI', 9),
                padx=4, pady=6, cursor='hand2',
            )
            btn.pack(fill='x', padx=4, pady=1)
            btn.bind('<Button-1>', lambda _e, lbl=label: self._select_group(lbl))
            btn.bind('<Enter>',
                     lambda _e, b=btn: b.configure(bg=t['sidebar_active'])
                     if label != self._selected_group else None)
            btn.bind('<Leave>',
                     lambda _e, b=btn, lbl=label:
                     b.configure(bg=t['sidebar_active'] if lbl == self._selected_group
                                 else t['sidebar']))

        # Section header helper
        def _section(text):
            tk.Label(
                self._sidebar_scroll, text=text,
                bg=t['sidebar'], fg=t['muted'],
                font=('Segoe UI', 7, 'bold'), anchor='w',
            ).pack(fill='x', padx=12, pady=(10, 2))

        _section('VIEWS')
        for v in views:
            _make_group_btn(v)

        _section('GROUPS')
        for g in groups:
            _make_group_btn(g)

    def _toggle_sidebar(self) -> None:
        info = self._paned.paneconfig(self._sidebar_frame)
        current_width = self._sidebar_frame.winfo_width()
        if current_width > 40:
            self._paned.paneconfig(self._sidebar_frame, width=0, minsize=0)
            self._collapse_btn.configure(text='»')
        else:
            self._paned.paneconfig(self._sidebar_frame, width=190, minsize=120)
            self._collapse_btn.configure(text='«')

    # ── Middle column ──────────────────────────────────────────────────

    def _build_middle(self) -> None:
        t = self._theme
        self._middle_frame = tk.Frame(self._paned, bg=t['bg'], width=290)
        self._paned.add(self._middle_frame, minsize=180, width=290)

        # Header
        self._list_header = tk.Frame(self._middle_frame, bg=t['bg'], height=36)
        self._list_header.pack(fill='x')
        self._list_header.pack_propagate(False)

        self._count_label = tk.Label(
            self._list_header, text='',
            bg=t['bg'], fg=t['muted'],
            font=('Segoe UI', 8),
        )
        self._count_label.pack(side='left', padx=10, pady=8)

        tk.Frame(self._middle_frame, bg=t['divider'], height=1).pack(fill='x')

        # Scrollable canvas
        container = tk.Frame(self._middle_frame, bg=t['bg'])
        container.pack(fill='both', expand=True)

        self._list_canvas = tk.Canvas(container, bg=t['bg'], bd=0,
                                       highlightthickness=0)
        scrollbar = ttk.Scrollbar(container, orient='vertical',
                                   command=self._list_canvas.yview)
        self._list_canvas.configure(yscrollcommand=scrollbar.set)

        scrollbar.pack(side='right', fill='y')
        self._list_canvas.pack(side='left', fill='both', expand=True)

        self._list_inner = tk.Frame(self._list_canvas, bg=t['bg'])
        self._canvas_window = self._list_canvas.create_window(
            (0, 0), window=self._list_inner, anchor='nw'
        )

        self._list_inner.bind('<Configure>', self._on_list_configure)
        self._list_canvas.bind('<Configure>', self._on_canvas_configure)
        self._list_canvas.bind('<MouseWheel>', self._on_mousewheel)
        self._list_inner.bind('<MouseWheel>', self._on_mousewheel)

    def _on_list_configure(self, _event=None) -> None:
        self._list_canvas.configure(
            scrollregion=self._list_canvas.bbox('all')
        )

    def _on_canvas_configure(self, event) -> None:
        self._list_canvas.itemconfig(self._canvas_window, width=event.width)

    def _on_mousewheel(self, event) -> None:
        self._list_canvas.yview_scroll(int(-1 * (event.delta / 120)), 'units')

    def _refresh_snippet_list(self) -> None:
        query = self._search_var.get().strip()
        group = self._selected_group

        if query:
            snippets = self._mgr.search(query)
        elif group == 'All':
            snippets = self._mgr.get_all()
        elif group == 'Recently Used':
            snippets = self._mgr.get_recent(20)
        elif group == 'Pinned':
            snippets = self._mgr.get_pinned()
        else:
            snippets = self._mgr.get_by_group(group)

        # Rebuild card list
        for w in self._list_inner.winfo_children():
            w.destroy()
        self._card_widgets.clear()

        for s in snippets:
            card = SnippetCard(
                self._list_inner, s,
                on_select=self._select_snippet,
                theme=self._theme,
            )
            card.pack(fill='x')
            # Propagate mousewheel to canvas
            card.bind('<MouseWheel>', self._on_mousewheel)
            self._card_widgets.append(card)

        # Restore selection highlight
        if self._selected_snippet:
            for card in self._card_widgets:
                if card._snippet['id'] == self._selected_snippet.get('id'):
                    card.set_selected(True)

        n = len(snippets)
        group_label = f'"{query}"' if query else group
        self._count_label.configure(
            text=f'{n} snippet{"s" if n != 1 else ""} in {group_label}'
        )

    # ── Right panel ────────────────────────────────────────────────────

    def _build_right_panel(self) -> None:
        t = self._theme
        self._right_frame = tk.Frame(self._paned, bg=t['bg'])
        self._paned.add(self._right_frame, minsize=300)

        # ── Form ──
        form = tk.Frame(self._right_frame, bg=t['bg'])
        form.pack(fill='x', padx=20, pady=(16, 0))
        form.columnconfigure(1, weight=1)

        def _field_row(row, label, widget_factory):
            tk.Label(form, text=label, bg=t['bg'], fg=t['muted'],
                     font=('Segoe UI', 8, 'bold'), anchor='e',
                     width=10).grid(row=row, column=0, sticky='ne', pady=5, padx=(0, 8))
            w = widget_factory(form)
            w.grid(row=row, column=1, sticky='ew', pady=5)
            return w

        # Name
        self._name_var = tk.StringVar()
        self._name_entry = _field_row(0, 'NAME', lambda p: tk.Entry(
            p, textvariable=self._name_var,
            bg=t['input_bg'], fg=t['text'], insertbackground=t['text'],
            relief='flat', font=('Segoe UI', 10),
            highlightthickness=1, highlightcolor=t['accent'],
            highlightbackground=t['border'],
        ))

        # Abbreviation + group on same row
        abbr_group = tk.Frame(form, bg=t['bg'])
        abbr_group.grid(row=1, column=1, sticky='ew', pady=5)
        abbr_group.columnconfigure(0, weight=1)
        abbr_group.columnconfigure(2, weight=1)

        tk.Label(form, text='ABBREV', bg=t['bg'], fg=t['muted'],
                 font=('Segoe UI', 8, 'bold'), anchor='e',
                 width=10).grid(row=1, column=0, sticky='ne', pady=5, padx=(0, 8))

        self._abbrev_var = tk.StringVar()
        self._abbrev_entry = tk.Entry(
            abbr_group, textvariable=self._abbrev_var,
            bg=t['input_bg'], fg=t['accent'], insertbackground=t['accent'],
            relief='flat', font=('Segoe UI', 10, 'bold'),
            highlightthickness=1, highlightcolor=t['accent'],
            highlightbackground=t['border'],
        )
        self._abbrev_entry.grid(row=0, column=0, sticky='ew')

        tk.Label(abbr_group, text='GROUP', bg=t['bg'], fg=t['muted'],
                 font=('Segoe UI', 8, 'bold')).grid(row=0, column=1, padx=(14, 6))

        self._group_var = tk.StringVar()
        groups = self._mgr.get_groups()
        self._group_combo = ttk.Combobox(
            abbr_group, textvariable=self._group_var,
            values=groups, state='readonly', width=20,
            font=('Segoe UI', 9),
        )
        if groups:
            self._group_combo.current(0)
        self._group_combo.grid(row=0, column=2, sticky='ew')

        # Tags
        self._tags_var = tk.StringVar()
        self._tags_entry = _field_row(2, 'TAGS', lambda p: tk.Entry(
            p, textvariable=self._tags_var,
            bg=t['input_bg'], fg=t['text'], insertbackground=t['text'],
            relief='flat', font=('Segoe UI', 9),
            highlightthickness=1, highlightcolor=t['accent'],
            highlightbackground=t['border'],
        ))

        # Tags hint
        tk.Label(form, text='', bg=t['bg']).grid(row=3, column=0)
        tk.Label(form, text='comma-separated tags  •  use [Field Name] for fill-ins  •  {{today}} for dates',
                 bg=t['bg'], fg=t['muted'], font=('Segoe UI', 7),
                 anchor='w').grid(row=3, column=1, sticky='w')

        # Body text area
        tk.Label(form, text='BODY', bg=t['bg'], fg=t['muted'],
                 font=('Segoe UI', 8, 'bold'), anchor='ne',
                 width=10).grid(row=4, column=0, sticky='ne', pady=(8, 0), padx=(0, 8))

        body_frame = tk.Frame(form, bg=t['border'])
        body_frame.grid(row=4, column=1, sticky='nsew', pady=(8, 0))
        form.rowconfigure(4, weight=1)

        self._body_text = tk.Text(
            body_frame,
            bg=t['input_bg'], fg=t['text'],
            insertbackground=t['text'],
            relief='flat', font=('Segoe UI', 10),
            wrap='word', height=14,
            padx=8, pady=6,
            undo=True,
        )
        body_scroll = ttk.Scrollbar(body_frame, command=self._body_text.yview)
        self._body_text.configure(yscrollcommand=body_scroll.set)
        body_scroll.pack(side='right', fill='y')
        self._body_text.pack(side='left', fill='both', expand=True)

        # ── Fill-in preview row ──
        self._preview_frame = tk.Frame(self._right_frame, bg=t['bg'])
        self._preview_frame.pack(fill='x', padx=20, pady=(8, 0))

        # ── Action bar ──
        action_bar = tk.Frame(self._right_frame, bg=t['bg'])
        action_bar.pack(fill='x', padx=20, pady=12)

        self._copy_btn = _make_button(
            action_bar, '⎘ Copy', self._copy_to_clipboard,
            bg=t['btn_secondary'], hover_bg=t['btn_secondary_hover'],
        )
        self._copy_btn.pack(side='left', padx=(0, 6))

        self._save_btn = _make_button(
            action_bar, '✓ Save', self._save_snippet,
            bg=t['save_btn'], hover_bg=t['save_btn_hover'],
            bold=True,
        )
        self._save_btn.pack(side='left', padx=(0, 6))

        self._delete_btn = _make_button(
            action_bar, '✕ Delete', self._delete_snippet,
            bg=t['delete_btn'], hover_bg=t['delete_btn_hover'],
        )
        self._delete_btn.pack(side='right')

        # Abbreviation conflict label
        self._conflict_label = tk.Label(
            action_bar, text='', bg=t['bg'],
            fg='#DC2626', font=('Segoe UI', 8),
        )
        self._conflict_label.pack(side='left', padx=6)

        self._clear_right_panel()

    def _clear_right_panel(self) -> None:
        self._name_var.set('')
        self._abbrev_var.set('')
        self._tags_var.set('')
        self._body_text.delete('1.0', 'end')
        groups = self._mgr.get_groups()
        self._group_combo.configure(values=groups)
        if groups:
            self._group_combo.current(0)
        self._update_preview()
        self._conflict_label.configure(text='')

    def _select_snippet(self, snippet: dict) -> None:
        self._selected_snippet = snippet

        # Update cards
        for card in self._card_widgets:
            card.set_selected(card._snippet['id'] == snippet['id'])

        # Populate form
        self._name_var.set(snippet.get('name', ''))
        self._abbrev_var.set(snippet.get('abbreviation', ''))
        self._tags_var.set(', '.join(snippet.get('tags', [])))

        groups = self._mgr.get_groups()
        self._group_combo.configure(values=groups)
        grp = snippet.get('group', '')
        if grp in groups:
            self._group_combo.set(grp)
        elif groups:
            self._group_combo.current(0)

        self._body_text.delete('1.0', 'end')
        self._body_text.insert('1.0', snippet.get('body', ''))

        self._update_preview()
        self._conflict_label.configure(text='')

        # Bind body changes to update preview live
        self._body_text.bind('<<Modified>>', self._on_body_modified)

    def _on_body_modified(self, _event=None) -> None:
        self._body_text.edit_modified(False)
        self._update_preview()

    def _update_preview(self) -> None:
        t = self._theme
        for w in self._preview_frame.winfo_children():
            w.destroy()

        body = self._body_text.get('1.0', 'end-1c')
        if not body.strip():
            return

        fields = parse_fill_fields(body)
        # Date token count
        date_tokens = re.findall(r'\{\{[^}]+\}\}', body)

        if not fields and not date_tokens:
            return

        tk.Label(self._preview_frame, text='FIELDS & TOKENS',
                 bg=t['bg'], fg=t['muted'],
                 font=('Segoe UI', 7, 'bold')).pack(anchor='w')

        chip_row = tk.Frame(self._preview_frame, bg=t['bg'])
        chip_row.pack(fill='x', pady=(2, 0))

        for f in fields:
            chip_bg = t['accent'] if f['type'] == 'dropdown' else t['tag_bg']
            chip_fg = t['pill_text'] if f['type'] == 'dropdown' else t['tag_text']
            label = f['label'] if len(f['label']) <= 20 else f['label'][:18] + '…'
            tk.Label(chip_row, text=label,
                     bg=chip_bg, fg=chip_fg,
                     font=('Segoe UI', 7),
                     padx=6, pady=2).pack(side='left', padx=(0, 4))

        for dt in date_tokens[:6]:
            tk.Label(chip_row, text=dt,
                     bg='#FEF3C7', fg='#92400E',
                     font=('Segoe UI', 7),
                     padx=6, pady=2).pack(side='left', padx=(0, 4))

    # ------------------------------------------------------------------
    # CRUD actions
    # ------------------------------------------------------------------

    def _new_snippet(self) -> None:
        self._selected_snippet = None
        for card in self._card_widgets:
            card.set_selected(False)
        self._clear_right_panel()
        self._name_entry.focus_set()

    def _save_snippet(self) -> None:
        name = self._name_var.get().strip()
        abbrev = self._abbrev_var.get().strip()
        group = self._group_var.get().strip()
        tags = _parse_tags(self._tags_var.get())
        body = self._body_text.get('1.0', 'end-1c')

        if not name:
            messagebox.showwarning('Missing Name', 'Please enter a snippet name.',
                                   parent=self)
            self._name_entry.focus_set()
            return

        if not abbrev:
            messagebox.showwarning('Missing Abbreviation',
                                   'Please enter an abbreviation (e.g. ;myabbrev).',
                                   parent=self)
            self._abbrev_entry.focus_set()
            return

        exclude_id = self._selected_snippet['id'] if self._selected_snippet else None
        if self._mgr.abbreviation_exists(abbrev, exclude_id=exclude_id):
            self._conflict_label.configure(
                text=f'⚠ "{abbrev}" is already in use by another snippet.'
            )
            self._abbrev_entry.focus_set()
            return

        self._conflict_label.configure(text='')

        if self._selected_snippet is None:
            new_s = self._mgr.create(name, abbrev, group, tags, body)
            self._selected_snippet = new_s
        else:
            self._mgr.update(
                self._selected_snippet['id'],
                name=name, abbreviation=abbrev,
                group=group, tags=tags, body=body,
            )
            self._selected_snippet = self._mgr.get_by_id(self._selected_snippet['id'])

        # Notify listener to rebuild abbreviation map
        self._listener.refresh_abbreviations()
        self._refresh_sidebar()
        self._refresh_snippet_list()

    def _delete_snippet(self) -> None:
        if not self._selected_snippet:
            return
        name = self._selected_snippet.get('name', 'this snippet')
        if not messagebox.askyesno(
            'Delete Snippet',
            f'Permanently delete "{name}"?\n\nThis cannot be undone.',
            parent=self,
        ):
            return
        self._mgr.delete(self._selected_snippet['id'])
        self._selected_snippet = None
        self._listener.refresh_abbreviations()
        self._clear_right_panel()
        self._refresh_snippet_list()

    def _copy_to_clipboard(self) -> None:
        body = self._body_text.get('1.0', 'end-1c')
        if not body.strip():
            return
        resolved = resolve_date_tokens(body)
        import pyperclip
        try:
            pyperclip.copy(resolved)
        except Exception as exc:
            messagebox.showerror('Clipboard Error', str(exc), parent=self)
            return
        # Brief visual feedback
        orig = self._copy_btn.cget('text')
        self._copy_btn.configure(text='✓ Copied!')
        self.after(1200, lambda: self._copy_btn.configure(text=orig))

    # ------------------------------------------------------------------
    # Group selection
    # ------------------------------------------------------------------

    def _select_group(self, group: str) -> None:
        self._selected_group = group
        self._refresh_sidebar()
        self._refresh_snippet_list()

    # ------------------------------------------------------------------
    # Dark mode
    # ------------------------------------------------------------------

    def _toggle_dark_mode(self) -> None:
        self._dark_mode = not self._dark_mode
        self._theme = DARK_THEME.copy() if self._dark_mode else LIGHT_THEME.copy()
        t = self._theme

        # Rebuild entire UI with new theme
        for w in self.winfo_children():
            w.destroy()
        self._card_widgets.clear()

        self._build_ui()

        # Restore button label
        self._dark_btn.configure(
            text='☀ Light' if self._dark_mode else '☾ Dark'
        )

    # ------------------------------------------------------------------
    # Export / Import
    # ------------------------------------------------------------------

    def _export(self) -> None:
        path = filedialog.asksaveasfilename(
            parent=self,
            title='Export Snippets',
            defaultextension='.json',
            filetypes=[('JSON files', '*.json'), ('All files', '*.*')],
            initialfile='snippets_export.json',
        )
        if not path:
            return
        data = {
            'version': 1,
            'groups': self._mgr.get_groups(),
            'snippets': self._mgr.get_all(),
        }
        try:
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            messagebox.showinfo('Export Complete',
                                f'Exported {len(data["snippets"])} snippets to:\n{path}',
                                parent=self)
        except OSError as exc:
            messagebox.showerror('Export Failed', str(exc), parent=self)

    def _import(self) -> None:
        path = filedialog.askopenfilename(
            parent=self,
            title='Import Snippets',
            filetypes=[('JSON files', '*.json'), ('All files', '*.*')],
        )
        if not path:
            return

        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as exc:
            messagebox.showerror('Import Failed', f'Could not read file:\n{exc}',
                                 parent=self)
            return

        incoming = data.get('snippets', [])
        if not incoming:
            messagebox.showwarning('Nothing to Import',
                                   'No snippets found in the selected file.',
                                   parent=self)
            return

        mode = messagebox.askquestion(
            'Import Mode',
            f'Found {len(incoming)} snippet(s).\n\n'
            'Click YES to merge (skip duplicates by abbreviation).\n'
            'Click NO to replace ALL existing snippets.',
            parent=self,
        )

        if mode == 'yes':
            existing_abbrevs = {s['abbreviation'] for s in self._mgr.get_all()}
            added = 0
            for s in incoming:
                if s.get('abbreviation') not in existing_abbrevs:
                    self._mgr.create(
                        s.get('name', 'Imported'),
                        s.get('abbreviation', ''),
                        s.get('group', 'General'),
                        s.get('tags', []),
                        s.get('body', ''),
                    )
                    added += 1
            messagebox.showinfo('Import Complete',
                                f'Added {added} new snippet(s). '
                                f'{len(incoming) - added} duplicate(s) skipped.',
                                parent=self)
        else:
            # Replace mode — clear and reload
            for s in list(self._mgr.get_all()):
                self._mgr.delete(s['id'])
            added = 0
            for s in incoming:
                self._mgr.create(
                    s.get('name', 'Imported'),
                    s.get('abbreviation', ''),
                    s.get('group', 'General'),
                    s.get('tags', []),
                    s.get('body', ''),
                )
                added += 1
            # Import groups too
            for g in data.get('groups', []):
                self._mgr.add_group(g)
            messagebox.showinfo('Import Complete',
                                f'Replaced all snippets. {added} imported.',
                                parent=self)

        self._listener.refresh_abbreviations()
        self._selected_snippet = None
        self._clear_right_panel()
        self._refresh_sidebar()
        self._refresh_snippet_list()

    # ------------------------------------------------------------------
    # Queue polling
    # ------------------------------------------------------------------

    def _poll_queue(self) -> None:
        try:
            while True:
                msg = self._queue.get_nowait()
                self._handle_message(msg)
        except queue.Empty:
            pass
        self.after(50, self._poll_queue)

    def _handle_message(self, msg: dict) -> None:
        mtype = msg.get('type')

        if mtype == 'SHOW_MAIN_WINDOW':
            self.deiconify()
            self.lift()
            self.focus_force()

        elif mtype == 'SHOW_FILL_POPUP':
            from gui.fill_in_popup import FillInPopup
            FillInPopup(
                parent=self,
                body=msg['body'],
                fields=msg['fields'],
                snippet_id=msg['snippet_id'],
                snippet_manager=self._mgr,
                keyboard_listener=self._listener,
                gui_queue=self._queue,
                theme=self._theme,
            )

        elif mtype == 'SET_ENABLED':
            self._listener.set_enabled(msg['enabled'])

        elif mtype == 'EXIT':
            self._on_exit()

        elif mtype == 'SNIPPET_CHANGED':
            self._listener.refresh_abbreviations()
            self._refresh_snippet_list()

    # ------------------------------------------------------------------
    # Window lifecycle
    # ------------------------------------------------------------------

    def _hide_to_tray(self) -> None:
        self.withdraw()

    def _on_exit(self) -> None:
        try:
            self._listener.stop()
        except Exception:
            pass
        self.destroy()
