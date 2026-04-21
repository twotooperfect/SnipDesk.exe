# SnipDesk

A system-wide text expander for Windows.  Type an abbreviation in **any** application — Chrome, Word, Outlook, DocuSign, Notepad — and SnipDesk instantly replaces it with your full snippet text.

No subscription.  No browser extension.  No store installation.  Runs entirely from a single `.exe`.

---

## Quick start

1. Run **`build.bat`** (or run from source — see below).
2. Double-click **`dist\SnipDesk.exe`**.
3. SnipDesk starts silently in the **system tray** (look for the blue **S** icon near the clock).
4. Right-click the tray icon → **Open SnipDesk** to manage your snippets.
5. Type any abbreviation (e.g. `;td`) in any Windows app to expand it.

---

## Running from source

```bat
REM 1. Install Python 3.10+ from python.org (check "Add to PATH")
REM 2. Install dependencies
pip install -r requirements.txt

REM 3. Launch
python main.py
```

---

## Building the .exe

```bat
build.bat
```

Output: `dist\SnipDesk.exe`

Copy the `.exe` to any folder.  `snippets.json` is auto-created next to it on first launch — no Python installation required on the target machine.

---

## Default snippets

| Abbreviation | Name | Group |
|---|---|---|
| `;offerext` | Offer Extended Email | Recruiting Emails |
| `;intconf` | Interview Confirmation | Recruiting Emails |
| `;regret` | Regret / Not Moving Forward | Recruiting Emails |
| `;decpipe` | Candidate Declined — Pipeline Close | iCIMS / ATS Notes |
| `;pscomp` | Phone Screen Completed | iCIMS / ATS Notes |
| `;ncnotice` | Non-Compete State Notice | Offer Letter & HR |
| `;reloc` | Relocation Acknowledgment | Offer Letter & HR |
| `;td` | Today's Date | General |
| `;7d` | Date +7 Days | General |
| `;tasig` | TA Team Signature | General |

---

## Abbreviation syntax

| Syntax | Example | Behaviour |
|---|---|---|
| Plain text | `;td` | Inserts resolved text immediately |
| Fill-in field | `[Candidate Name]` | Shows a popup input field |
| Dropdown field | `[Yes \| No]` | Shows a popup dropdown |
| Date token | `{{today}}` | Resolves to today's date (e.g. *April 20, 2026*) |
| Date offset | `{{+7days}}` | Resolves to today + 7 days |
| Date offset | `{{+2weeks}}` | Resolves to today + 14 days |
| Date offset | `{{tomorrow}}` | Resolves to tomorrow |

### Fill-in popup keyboard shortcuts

| Key | Action |
|---|---|
| **Tab** | Move to next field |
| **Enter** | Confirm and insert |
| **Escape** | Cancel |

---

## System tray menu

Right-click the blue **S** tray icon:

| Menu item | Action |
|---|---|
| Open SnipDesk | Show the snippet manager window |
| Disable / Enable Expansion | Pause or resume all expansions |
| Exit | Quit SnipDesk |

Closing the manager window **hides** it to the tray — it does not quit.

---

## Snippet manager

The manager window has three columns:

- **Left sidebar** — browse by group or view (All, Recently Used, Pinned).
- **Middle column** — scrollable snippet list with abbreviation badge, tags, and usage count.
- **Right panel** — edit name, abbreviation, group, tags, and body text.  Live preview shows detected fill-in fields and date tokens.

**Top bar controls:**

| Button | Action |
|---|---|
| `+ New Snippet` | Create a new snippet |
| `☾ Dark / ☀ Light` | Toggle dark mode |
| `⇪ Export` | Save all snippets to a JSON file |
| `⇩ Import` | Load snippets from a JSON file (merge or replace) |

---

## Data storage

All snippets are stored in `snippets.json` next to `SnipDesk.exe` (or next to `main.py` when running from source).  The file is plain JSON — you can open, back up, or version-control it.

A corrupt `snippets.json` is automatically backed up to `snippets.json.bak` and the defaults are restored.

---

## Windows permissions

### Does SnipDesk need to run as Administrator?

**For most apps: no.**  pynput uses the Windows low-level keyboard hook (`WH_KEYBOARD_LL`) which works without admin rights for standard user-mode applications including Chrome, Word, Outlook, and DocuSign.

**Exception:** Apps that are themselves running as Administrator (e.g. Task Manager, some legacy enterprise tools) cannot receive hooks from a non-elevated process.  If you need expansion to work in those windows:

1. Right-click `SnipDesk.exe` → **Run as administrator**, or
2. Rebuild with the `--uac-admin` flag: open `build.bat`, uncomment the `--uac-admin` line in the PyInstaller command, and rebuild.  This causes Windows to prompt for admin rights on every launch.

### Windows Defender / antivirus false positives

PyInstaller-packaged executables that register keyboard hooks are sometimes flagged as keyloggers by antivirus software.  This is a known false-positive with PyInstaller + pynput.

**To fix:** Open **Windows Security → Virus & threat protection → Manage settings → Exclusions** and add the folder containing `SnipDesk.exe`.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| Abbreviation not expanding | Check the tray icon — make sure expansion is **Enabled**.  Try re-typing slowly. |
| Expansion fires in wrong app | Increase timing constants in `listener.py` (`_do_expand` sleep values). |
| Text inserted in wrong position | The app used may ignore synthetic Ctrl+V.  Test in Notepad first. |
| Tray icon missing | pystray or Pillow may not be installed.  Run `pip install -r requirements.txt`. |
| "Already running" message | SnipDesk is already in the tray.  Look for the blue **S** near the clock. |

---

## Tech stack

| Component | Library |
|---|---|
| Global keyboard hook | [pynput](https://pynput.readthedocs.io/) |
| Clipboard operations | [pyperclip](https://pypi.org/project/pyperclip/) |
| GUI | tkinter (Python built-in) |
| System tray | [pystray](https://pystray.readthedocs.io/) |
| Tray icon generation | [Pillow](https://pillow.readthedocs.io/) |
| Packaging | [PyInstaller](https://pyinstaller.org/) |

---

## License

MIT — free for personal and commercial use.
