"""
date_utils.py — Date token resolver for SnipDesk
Resolves {{token}} markers in snippet body text.

Supported tokens:
  {{today}}      → April 20, 2026
  {{tomorrow}}   → April 21, 2026
  {{yesterday}}  → April 19, 2026
  {{+Ndays}}     → today + N calendar days
  {{-Ndays}}     → today - N calendar days
  {{+Nweeks}}    → today + N weeks
  {{-Nweeks}}    → today - N weeks

All dates formatted as: Month DD, YYYY  (e.g. April 20, 2026)
Unrecognized tokens are returned unchanged.
"""

import re
import datetime

_TOKEN_PATTERN = re.compile(r'\{\{([^}]+)\}\}')
_PLUS_DAYS = re.compile(r'^\+(\d+)days?$', re.IGNORECASE)
_MINUS_DAYS = re.compile(r'^-(\d+)days?$', re.IGNORECASE)
_PLUS_WEEKS = re.compile(r'^\+(\d+)weeks?$', re.IGNORECASE)
_MINUS_WEEKS = re.compile(r'^-(\d+)weeks?$', re.IGNORECASE)

_DATE_FMT = "%B %d, %Y"


def resolve_date_tokens(text: str) -> str:
    """Replace all {{token}} markers in *text* with resolved date strings."""
    return _TOKEN_PATTERN.sub(_replace_match, text)


def _replace_match(match: re.Match) -> str:
    token = match.group(1).strip()
    resolved = _resolve_single(token)
    return resolved


def _resolve_single(token: str) -> str:
    today = datetime.date.today()

    lower = token.lower()

    if lower == 'today':
        return today.strftime(_DATE_FMT)

    if lower == 'tomorrow':
        return (today + datetime.timedelta(days=1)).strftime(_DATE_FMT)

    if lower == 'yesterday':
        return (today - datetime.timedelta(days=1)).strftime(_DATE_FMT)

    m = _PLUS_DAYS.match(token)
    if m:
        return (today + datetime.timedelta(days=int(m.group(1)))).strftime(_DATE_FMT)

    m = _MINUS_DAYS.match(token)
    if m:
        return (today - datetime.timedelta(days=int(m.group(1)))).strftime(_DATE_FMT)

    m = _PLUS_WEEKS.match(token)
    if m:
        return (today + datetime.timedelta(weeks=int(m.group(1)))).strftime(_DATE_FMT)

    m = _MINUS_WEEKS.match(token)
    if m:
        return (today - datetime.timedelta(weeks=int(m.group(1)))).strftime(_DATE_FMT)

    # Unrecognized — return original with braces intact
    return f'{{{{{token}}}}}'


# ---------------------------------------------------------------------------
# Quick self-test when run directly
# ---------------------------------------------------------------------------
if __name__ == '__main__':
    samples = [
        "Today is {{today}}.",
        "Tomorrow is {{tomorrow}}.",
        "Yesterday was {{yesterday}}.",
        "One week out: {{+7days}}.",
        "Fourteen days: {{+14days}}.",
        "Two weeks: {{+2weeks}}.",
        "Unknown: {{foobar}} stays.",
    ]
    for s in samples:
        print(repr(resolve_date_tokens(s)))
