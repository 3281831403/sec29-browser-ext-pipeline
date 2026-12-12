"""Question screening and row assembly.

A question names an extension, a floor on the total price of a site and a cap on
rows.  Screening is strict: exactly those three keys, an id shaped like an
extension, a floor inside the documented span and a cap inside its own.  A
refused question moves nothing.

A row is one site of the named extension: how many distinct permissions it drew
and what they cost in total.  Sites below the floor are dropped, the rest come
out by total price, then by permission count, then by site name, and only then
is the list cut.
"""

from __future__ import annotations

import re

from . import MAX_WEIGHT, Tally

_EXT = re.compile(r"^x-[a-z0-9]{3,8}$")


def valid(spec):
    """Return ``(ok, reason)`` for a question."""
    if not isinstance(spec, dict):
        return False, "spec_shape"
    if set(spec) != {"ext", "min_weight", "take"}:
        return False, "spec_keys"
    ext = spec["ext"]
    if not isinstance(ext, str) or not _EXT.match(ext):
        return False, "spec_ext"
    floor = spec["min_weight"]
    if (
        not isinstance(floor, int)
        or isinstance(floor, bool)
        or not 0 <= floor <= MAX_WEIGHT
    ):
        return False, "spec_floor"
    take = spec["take"]
    if not isinstance(take, int) or isinstance(take, bool) or not 1 <= take <= MAX_WEIGHT:
        return False, "spec_take"
    return True, ""


def run(index, memo, spec, tally=None):
    """Assemble the rows for an already screened question."""
    tally = Tally() if tally is None else tally
    ext = spec["ext"]
    floor = spec["min_weight"]
    take = spec["take"]
    key = (ext, floor)
    rows = memo.take(key)
    if rows is None:
        by_id = index["by_id"]
        rows = []
        for site, ids in index["groups"].get(ext, {}).items():
            tally.charge(1)
            perms = set()
            weight = 0
            for rid in ids:
                tally.charge(1)
                record = by_id[rid]
                perms.add(record["perm"])
                weight += record["weight"]
            if weight < floor:
                continue
            rows.append({"site": site, "perms": len(perms), "weight": weight})
        rows.sort(key=lambda row: (-row["weight"], -row["perms"], row["site"]))
        memo.hold(key, rows)
    return rows[:take]
