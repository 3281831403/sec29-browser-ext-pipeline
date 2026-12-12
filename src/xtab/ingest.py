"""Intake for an extension surface ledger.

Four semicolon separated fields per line: extension id, permission, site and the
sequence stamp.  An extension id is ``x-`` and three to eight lower case letters
or digits, a site is ``s-`` and three to eight lower case letters, a permission
is one of the documented seven, and the stamp is a decimal from one to nine
thousand nine hundred and ninety nine.

A line is taken whole or refused under the first rule it broke; a refused line
never reaches the table.  Each line costs one unit, each admitted declaration
two more.
"""

from __future__ import annotations

import re

from . import PERMS, Tally, WEIGHT

_EXT = re.compile(r"^x-[a-z0-9]{3,8}$")
_SITE = re.compile(r"^s-[a-z]{3,8}$")
_STAMP = re.compile(r"^[0-9]{1,4}$")


def read(lines, tally=None):
    """Split raw lines into records; returns ``(records, refused)``."""
    tally = Tally() if tally is None else tally
    pending = []
    refused = {}

    def refuse(code):
        refused[code] = refused.get(code, 0) + 1

    for line in lines:
        tally.charge(1)
        parts = line.strip().split(";")
        if len(parts) != 4:
            refuse("bad_fields")
            continue
        ext, perm, site, stamp_text = parts
        if not _EXT.match(ext):
            refuse("bad_ext")
            continue
        if perm not in PERMS:
            refuse("bad_perm")
            continue
        if not _SITE.match(site):
            refuse("bad_site")
            continue
        if not _STAMP.match(stamp_text):
            refuse("bad_stamp")
            continue
        stamp = int(stamp_text)
        if stamp < 1 or stamp > 9999:
            refuse("bad_stamp")
            continue
        tally.charge(2)
        pending.append(
            {
                "id": len(pending),
                "ext": ext,
                "perm": perm,
                "site": site,
                "seq": stamp,
                "weight": WEIGHT[perm],
            }
        )
    return pending, refused
