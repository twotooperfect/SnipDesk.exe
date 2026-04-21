"""
snippets.py — Snippet data model and persistence for SnipDesk.

SnippetManager handles all CRUD, search, and serialisation.
No UI or threading dependencies.
"""

import json
import os
import uuid
import datetime
import shutil
from typing import Optional

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

BUILTIN_GROUPS = [
    "Recruiting Emails",
    "iCIMS / ATS Notes",
    "Offer Letter & HR",
    "General",
]

_NOW_ISO = datetime.datetime.now().isoformat(timespec='seconds')

# Starter snippets — written to disk on first run
DEFAULT_SNIPPETS = [
    {
        "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, ";offerext")),
        "name": "Offer Extended Email",
        "abbreviation": ";offerext",
        "group": "Recruiting Emails",
        "tags": ["offer", "email", "recruiting"],
        "body": (
            "Subject: Offer Extended — [Job Title]\n\n"
            "Dear [Candidate Name],\n\n"
            "On behalf of [Company Name], we are thrilled to extend a formal offer of employment "
            "for the position of [Job Title].\n\n"
            "Please review the offer details at your earliest convenience. "
            "Kindly confirm your acceptance by [Decision Deadline].\n\n"
            "We look forward to welcoming you to the team and are excited about the contributions "
            "you will bring.\n\n"
            "Warm regards,\n"
            "[Your Name]"
        ),
        "usage_count": 0,
        "pinned": False,
        "created_at": _NOW_ISO,
        "updated_at": _NOW_ISO,
    },
    {
        "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, ";intconf")),
        "name": "Interview Confirmation",
        "abbreviation": ";intconf",
        "group": "Recruiting Emails",
        "tags": ["interview", "scheduling", "email"],
        "body": (
            "Subject: Interview Confirmation — [Job Title]\n\n"
            "Dear [Candidate Name],\n\n"
            "This email confirms your upcoming interview for the [Job Title] role.\n\n"
            "Date: [DATE]\n"
            "Time: [Time]\n"
            "Interviewer: [Interviewer Name]\n\n"
            "Please reply to confirm receipt or reach out if you need to reschedule.\n\n"
            "Best regards,\n"
            "[Your Name]"
        ),
        "usage_count": 0,
        "pinned": False,
        "created_at": _NOW_ISO,
        "updated_at": _NOW_ISO,
    },
    {
        "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, ";regret")),
        "name": "Regret / Not Moving Forward",
        "abbreviation": ";regret",
        "group": "Recruiting Emails",
        "tags": ["regret", "rejection", "email"],
        "body": (
            "Subject: Your Application — [Job Title]\n\n"
            "Dear [Candidate Name],\n\n"
            "Thank you for your interest in the [Job Title] position and for the time "
            "you invested in our interview process.\n\n"
            "After careful consideration, we have decided to move forward with another candidate "
            "whose experience more closely aligns with our current needs.\n\n"
            "We truly appreciate your interest and encourage you to apply for future openings "
            "that match your background.\n\n"
            "We wish you all the best in your job search.\n\n"
            "Best wishes,\n"
            "[Your Name]"
        ),
        "usage_count": 0,
        "pinned": False,
        "created_at": _NOW_ISO,
        "updated_at": _NOW_ISO,
    },
    {
        "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, ";decpipe")),
        "name": "Candidate Declined — Pipeline Close",
        "abbreviation": ";decpipe",
        "group": "iCIMS / ATS Notes",
        "tags": ["pipeline", "ats", "notes", "declined"],
        "body": (
            "{{today}} — Pipeline Closure Note\n\n"
            "Req ID: [Req ID]\n"
            "Decline Reason: [Decline Reason]\n\n"
            "Candidate has been removed from the active pipeline. "
            "This requisition/candidate record has been closed in iCIMS."
        ),
        "usage_count": 0,
        "pinned": False,
        "created_at": _NOW_ISO,
        "updated_at": _NOW_ISO,
    },
    {
        "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, ";pscomp")),
        "name": "Phone Screen Completed",
        "abbreviation": ";pscomp",
        "group": "iCIMS / ATS Notes",
        "tags": ["phone screen", "ats", "notes"],
        "body": (
            "{{today}} — Phone Screen Completed\n\n"
            "Interview Notes: [Interview Notes]\n\n"
            "Recommended Next Stage: [Next Stage]\n\n"
            "Candidate record updated in iCIMS."
        ),
        "usage_count": 0,
        "pinned": False,
        "created_at": _NOW_ISO,
        "updated_at": _NOW_ISO,
    },
    {
        "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, ";ncnotice")),
        "name": "Non-Compete State Notice",
        "abbreviation": ";ncnotice",
        "group": "Offer Letter & HR",
        "tags": ["non-compete", "legal", "hr", "notice"],
        "body": (
            "{{today}} — Non-Compete Notice\n\n"
            "State: [State]\n"
            "Applicable Threshold / Earnings: [Threshold]\n\n"
            "This notice is provided pursuant to applicable state non-compete regulations. "
            "Please retain a copy for the employee's offer file."
        ),
        "usage_count": 0,
        "pinned": False,
        "created_at": _NOW_ISO,
        "updated_at": _NOW_ISO,
    },
    {
        "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, ";reloc")),
        "name": "Relocation Acknowledgment",
        "abbreviation": ";reloc",
        "group": "Offer Letter & HR",
        "tags": ["relocation", "offer", "hr"],
        "body": (
            "Re: Relocation Acknowledgment — [Job Title]\n\n"
            "Position Location: [City, State]\n"
            "Target Start Date: [Start Date]\n"
            "Candidate willing to relocate: [Yes | No]\n\n"
            "Please retain this acknowledgment as part of the offer documentation."
        ),
        "usage_count": 0,
        "pinned": False,
        "created_at": _NOW_ISO,
        "updated_at": _NOW_ISO,
    },
    {
        "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, ";td")),
        "name": "Today's Date",
        "abbreviation": ";td",
        "group": "General",
        "tags": ["date", "utility"],
        "body": "{{today}}",
        "usage_count": 0,
        "pinned": True,
        "created_at": _NOW_ISO,
        "updated_at": _NOW_ISO,
    },
    {
        "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, ";7d")),
        "name": "Date +7 Days",
        "abbreviation": ";7d",
        "group": "General",
        "tags": ["date", "utility"],
        "body": "{{+7days}}",
        "usage_count": 0,
        "pinned": False,
        "created_at": _NOW_ISO,
        "updated_at": _NOW_ISO,
    },
    {
        "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, ";tasig")),
        "name": "TA Team Signature",
        "abbreviation": ";tasig",
        "group": "General",
        "tags": ["signature", "email", "ta"],
        "body": (
            "[Your Name]\n"
            "Talent Acquisition | [Company Name]\n"
            "[Phone] | [Email]"
        ),
        "usage_count": 0,
        "pinned": True,
        "created_at": _NOW_ISO,
        "updated_at": _NOW_ISO,
    },
]


# ---------------------------------------------------------------------------
# Manager
# ---------------------------------------------------------------------------

class SnippetManager:
    """
    Single source of truth for snippet data.
    Thread-safe for reads; callers should not mutate returned dicts directly.
    """

    def __init__(self, data_path: str):
        self._path = data_path
        self._snippets: list[dict] = []
        self._groups: list[str] = list(BUILTIN_GROUPS)
        self.load()

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def load(self) -> None:
        if not os.path.exists(self._path):
            self._snippets = [dict(s) for s in DEFAULT_SNIPPETS]
            self._groups = list(BUILTIN_GROUPS)
            self.save()
            return

        try:
            with open(self._path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self._snippets = data.get('snippets', [])
            self._groups = data.get('groups', list(BUILTIN_GROUPS))
            # Ensure all builtin groups are present
            for g in BUILTIN_GROUPS:
                if g not in self._groups:
                    self._groups.append(g)
        except (json.JSONDecodeError, OSError) as exc:
            bak = self._path + '.bak'
            try:
                shutil.copy2(self._path, bak)
            except OSError:
                pass
            print(f"[SnipDesk] snippets.json was corrupt ({exc}). "
                  f"Backed up to {bak}, loading defaults.")
            self._snippets = [dict(s) for s in DEFAULT_SNIPPETS]
            self._groups = list(BUILTIN_GROUPS)
            self.save()

    def save(self) -> None:
        tmp = self._path + '.tmp'
        try:
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(
                    {'version': 1, 'groups': self._groups, 'snippets': self._snippets},
                    f,
                    indent=2,
                    ensure_ascii=False,
                )
            os.replace(tmp, self._path)
        except OSError as exc:
            print(f"[SnipDesk] Failed to save snippets: {exc}")

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get_all(self) -> list[dict]:
        return sorted(self._snippets, key=lambda s: s.get('name', '').lower())

    def get_by_group(self, group: str) -> list[dict]:
        return [s for s in self._snippets if s.get('group') == group]

    def get_pinned(self) -> list[dict]:
        return [s for s in self._snippets if s.get('pinned')]

    def get_recent(self, n: int = 10) -> list[dict]:
        used = [s for s in self._snippets if s.get('usage_count', 0) > 0]
        return sorted(used, key=lambda s: s.get('updated_at', ''), reverse=True)[:n]

    def get_by_id(self, snippet_id: str) -> Optional[dict]:
        for s in self._snippets:
            if s['id'] == snippet_id:
                return s
        return None

    def search(self, query: str) -> list[dict]:
        q = query.lower().strip()
        if not q:
            return self.get_all()
        results = []
        for s in self._snippets:
            haystack = ' '.join([
                s.get('name', ''),
                s.get('abbreviation', ''),
                s.get('body', ''),
                ' '.join(s.get('tags', [])),
                s.get('group', ''),
            ]).lower()
            if q in haystack:
                results.append(s)
        return sorted(results, key=lambda s: s.get('name', '').lower())

    def get_groups(self) -> list[str]:
        return list(self._groups)

    def get_abbreviation_map(self) -> dict:
        """Returns {abbreviation: snippet_dict} for all snippets with non-empty abbreviations."""
        return {
            s['abbreviation']: s
            for s in self._snippets
            if s.get('abbreviation', '').strip()
        }

    # ------------------------------------------------------------------
    # Mutations
    # ------------------------------------------------------------------

    def create(self, name: str, abbreviation: str, group: str,
               tags: list, body: str) -> dict:
        now = datetime.datetime.now().isoformat(timespec='seconds')
        snippet = {
            'id': str(uuid.uuid4()),
            'name': name,
            'abbreviation': abbreviation,
            'group': group,
            'tags': tags,
            'body': body,
            'usage_count': 0,
            'pinned': False,
            'created_at': now,
            'updated_at': now,
        }
        self._snippets.append(snippet)
        self.save()
        return snippet

    def update(self, snippet_id: str, **fields) -> Optional[dict]:
        snippet = self.get_by_id(snippet_id)
        if snippet is None:
            return None
        allowed = {'name', 'abbreviation', 'group', 'tags', 'body', 'pinned'}
        for key, value in fields.items():
            if key in allowed:
                snippet[key] = value
        snippet['updated_at'] = datetime.datetime.now().isoformat(timespec='seconds')
        self.save()
        return snippet

    def delete(self, snippet_id: str) -> bool:
        before = len(self._snippets)
        self._snippets = [s for s in self._snippets if s['id'] != snippet_id]
        if len(self._snippets) < before:
            self.save()
            return True
        return False

    def increment_usage(self, snippet_id: str) -> None:
        snippet = self.get_by_id(snippet_id)
        if snippet:
            snippet['usage_count'] = snippet.get('usage_count', 0) + 1
            snippet['updated_at'] = datetime.datetime.now().isoformat(timespec='seconds')
            self.save()

    def add_group(self, name: str) -> None:
        if name and name not in self._groups:
            self._groups.append(name)
            self.save()

    def abbreviation_exists(self, abbreviation: str,
                             exclude_id: Optional[str] = None) -> bool:
        for s in self._snippets:
            if s.get('abbreviation') == abbreviation:
                if exclude_id is None or s['id'] != exclude_id:
                    return True
        return False
