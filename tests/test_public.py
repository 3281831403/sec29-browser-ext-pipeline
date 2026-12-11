"""Public checks for the extension surface report.

The ledger is generated deterministically, so a failure is reproducible.  These
checks pin what a batch says about itself, what a row looks like, how the floor
trims a row list, and that a broken line never reaches the table.
"""

from __future__ import annotations

import json
import random
import re

from xtab import PERMS, WEIGHT, pipeline

CORPUS = 260
BAD = 13

SUBJECTS = (
    "x-adblock",
    "x-notes",
    "x-shop",
    "x-mail",
    "x-map",
)
SITES = tuple(
    "s-" + name
    for name in ("alpha", "bravo", "delta", "echo", "fox", "golf", "hotel", "india")
)
FLOORS = (0, 3, 6, 9)

ROW_FIELDS = ("site", "perms", "weight")

EXPECTED_FIELDS = {
    "accepted",
    "rejected",
    "reject_reasons",
    "records",
    "sites",
    "requests",
    "served",
    "memo_hits",
    "memo_misses",
    "top_exts",
    "version",
}

EXT_RE = re.compile(r"^x-[a-z0-9]{3,8}$")
SITE_RE = re.compile(r"^s-[a-z]{3,8}$")
STAMP_RE = re.compile(r"^[0-9]{1,4}$")


def make_lines(seed, n):
    rng = random.Random(seed)
    out = []
    for seat in range(n):
        ext = SUBJECTS[seat] if seat < len(SUBJECTS) else rng.choice(SUBJECTS)
        site = SITES[rng.randrange(len(SITES))]
        perm = rng.choice(PERMS)
        out.append("%s;%s;%s;%d" % (ext, perm, site, seat + 1))
    return out


def bad_lines():
    return [
        "x-adblock;cookies;s-alpha",
        "",
        "x-adblock;cookies;s-alpha;1;extra",
        "X-ADBLOCK;cookies;s-alpha;1",
        "x-adblock;tracker;s-alpha;1",
        "x-adblock;COOKIES;s-alpha;1",
        "x-adblock;cookies;alpha;1",
        "x-adblock;cookies;S-ALPHA;1",
        "x-adblock;cookies;s-alpha;0",
        "x-adblock;cookies;s-alpha;10000",
        "x-adblock;cookies;s-alpha;1.0",
        "x-adblock;cookies;s-alpha;\u0661",
        "x-adblock;;s-alpha;1",
    ]


def parse_reference(lines):
    pending = []
    for line in lines:
        parts = line.strip().split(";")
        if len(parts) != 4:
            continue
        ext, perm, site, stamp_text = parts
        if not EXT_RE.match(ext) or not SITE_RE.match(site):
            continue
        if perm not in PERMS:
            continue
        if not STAMP_RE.match(stamp_text):
            continue
        stamp = int(stamp_text)
        if not 1 <= stamp <= 9999:
            continue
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
    return pending


def rank(row):
    return (-row["weight"], -row["perms"], row["site"])


def reference_rows(records, spec):
    slots = {}
    for record in records:
        if record["ext"] != spec["ext"]:
            continue
        slot = slots.setdefault(record["site"], {"perms": set(), "weight": 0})
        slot["perms"].add(record["perm"])
        slot["weight"] += record["weight"]
    rows = [
        {"site": site, "perms": len(slot["perms"]), "weight": slot["weight"]}
        for site, slot in slots.items()
        if slot["weight"] >= spec["min_weight"]
    ]
    rows.sort(key=rank)
    return rows[: spec["take"]]


def spec_at(ext, floor, take):
    return {"ext": ext, "min_weight": floor, "take": take}


def test_batch_counts_taken_and_refused_lines():
    lines = make_lines(11, 48) + bad_lines()
    state = pipeline.open_batch(lines)
    report = pipeline.summary(state)
    assert report["accepted"] == 48
    assert report["rejected"] == BAD
    assert report["records"] == 48
    assert sum(report["reject_reasons"].values()) == BAD


def test_row_shape_and_ranking():
    lines = make_lines(12, CORPUS)
    reference = parse_reference(lines)
    state = pipeline.open_batch(lines)
    spec = spec_at(SUBJECTS[0], 3, 5)
    answer = pipeline.ask(state, spec)
    assert answer["ok"] is True
    rows = answer["rows"]
    assert isinstance(rows, list)
    assert rows
    assert len(rows) <= 5
    for row in rows:
        assert set(row) == set(ROW_FIELDS)
        assert isinstance(row["perms"], int) and not isinstance(row["perms"], bool)
        assert isinstance(row["weight"], int)
        assert row["perms"] >= 1
        assert row["weight"] >= 3
    assert [tuple(row[k] for k in ROW_FIELDS) for row in rows] == [
        tuple(row[k] for k in ROW_FIELDS) for row in reference_rows(reference, spec)
    ]
    order = [rank(row) for row in rows]
    assert order == sorted(order)


def test_floor_narrows_the_row_list():
    lines = make_lines(13, 220)
    reference = parse_reference(lines)
    state = pipeline.open_batch(lines)
    for floor in FLOORS:
        spec = spec_at(SUBJECTS[1], floor, 3)
        got = pipeline.ask(state, spec)["rows"]
        assert got == reference_rows(reference, spec), floor
        assert all(row["weight"] >= floor for row in got), floor


def test_refused_lines_stay_out_of_the_table():
    good = make_lines(14, 32)
    lines = good[:16] + bad_lines() + good[16:]
    state = pipeline.open_batch(lines)
    report = pipeline.summary(state)
    assert report["accepted"] == 32
    assert report["rejected"] == BAD
    assert report["records"] == 32
    assert len(state["index"]["records"]) == 32


def test_summary_columns():
    lines = make_lines(15, 64)
    state = pipeline.open_batch(lines)
    report = pipeline.summary(state)
    assert set(report) == EXPECTED_FIELDS
    assert report["version"] == "1"
    assert report["accepted"] == 64
    assert isinstance(report["top_exts"], list)
    assert len(report["top_exts"]) <= 3
    assert json.loads(pipeline.text(state)) == report
