"""Site table over admitted declarations.

A question starts at one extension, so the table keeps that extension's sites
and, under each site, the declaration ids in arrival order.  The packed form
keeps one flat list per declaration: id, extension slot, permission slot, site,
stamp and price.  Site lists are rebuilt from that list, so nothing is written
twice.
"""

from __future__ import annotations

import json

from . import PERMS, Tally

_MAGIC = "XB1"


def build(records, tally=None):
    """Group admitted declarations by extension, then by site."""
    tally = Tally() if tally is None else tally
    groups = {}
    for record in records:
        tally.charge(1)
        groups.setdefault(record["ext"], {}).setdefault(record["site"], [record["id"]])
        tally.charge(1)
    return {
        "records": list(records),
        "by_id": {record["id"]: record for record in records},
        "groups": groups,
        "keys": sorted(groups),
    }


def serialize(index, tally=None):
    """Write the table out as bytes."""
    tally = Tally() if tally is None else tally
    names = index["keys"]
    place = {name: position for position, name in enumerate(names)}
    rows = []
    for record in index["records"]:
        tally.charge(1)
        rows.append(
            [
                record["id"],
                place[record["ext"]],
                PERMS.index(record["perm"]),
                record["site"],
                record["seq"],
                record["weight"],
            ]
        )
    packed = [
        {
            "id": row[0],
            "ext": row[1],
            "perm": row[2],
            "site": row[3],
            "seq": row[4],
            "weight": row[5],
        }
        for row in rows
    ]
    groups = {
        name: {site: list(ids) for site, ids in sorted(sites.items())}
        for name, sites in sorted(index["groups"].items())
    }
    payload = {"m": _MAGIC, "x": names, "r": packed, "g": groups}
    return json.dumps(payload, indent=1, sort_keys=True).encode("utf-8")


def deserialize(data):
    """Rebuild a table from :func:`serialize` output."""
    payload = json.loads(data.decode("utf-8"))
    if payload.get("m") != _MAGIC:
        raise ValueError("unknown table payload")
    names = list(payload["x"])
    records = []
    groups = {}
    for packed in payload["r"]:
        rid, ext_slot, perm_slot, site, stamp, weight = packed
        ext = names[ext_slot]
        records.append(
            {
                "id": int(rid),
                "ext": ext,
                "perm": PERMS[perm_slot],
                "site": site,
                "seq": int(stamp),
                "weight": int(weight),
            }
        )
        groups.setdefault(ext, {}).setdefault(site, []).append(int(rid))
    return {
        "records": records,
        "by_id": {record["id"]: record for record in records},
        "groups": groups,
        "keys": sorted(groups),
    }
