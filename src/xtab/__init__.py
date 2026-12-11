"""Extension surface ledger.

Stages exchange plain dicts; these shapes are the frozen contract:

    Record = {"id": int, "ext": str, "perm": str, "site": str, "seq": int,
              "weight": int}
    Row    = {"site": str, "perms": int, "weight": int}
    Spec   = {"ext": str, "min_weight": int, "take": int}

One line is one permission that one extension declares for one site: the
extension id, the permission, the site and the sequence stamp the browser put on
the declaration.  The seven permissions are ``clipboard``, ``cookies``,
``downloads``, ``history``, ``scripting``, ``tabs`` and ``webrequest``.

``WEIGHT`` prices a permission: request interception, cookies and history are
the expensive three, the rest cost one or two units.  A row is one site of one
extension: how many distinct permissions reached it and what they cost in
total.

Every stage charges abstract work units for what it touches; a caller may hand
in a :class:`Tally`, otherwise the stage keeps a throw-away counter.
"""

from __future__ import annotations

__all__ = ["Tally", "PERMS", "WEIGHT", "MAX_WEIGHT", "__version__"]

__version__ = "1"

PERMS = (
    "clipboard",
    "cookies",
    "downloads",
    "history",
    "scripting",
    "tabs",
    "webrequest",
)
WEIGHT = {
    "clipboard": 2,
    "cookies": 3,
    "downloads": 1,
    "history": 2,
    "scripting": 1,
    "tabs": 1,
    "webrequest": 3,
}
MAX_WEIGHT = 12


class Tally:
    """Counts abstract work units charged by the stages that touch a line."""

    __slots__ = ("units",)

    def __init__(self):
        self.units = 0

    def charge(self, amount=1):
        amount = int(amount)
        if amount > 0:
            self.units += amount

    def reset(self):
        self.units = 0

    def __repr__(self):  # pragma: no cover - debugging aid
        return "Tally(units=%d)" % self.units
