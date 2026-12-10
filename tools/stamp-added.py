#!/usr/bin/env python3
"""Stamp every card with the date its words entered the deck.

The cards never recorded where they came from, but the repository does: each
commit that touched deck.json brought a batch in. This walks that history and
writes the date onto each card as `added`, so the app can offer a round over
the words from the most recent lesson.

Two batches landing on one day get a letter, the same way deck.json's own
`updated` field already does: 2026-10-27a, 2026-10-27b.

Only cards with no `added` are stamped, so adding words later and running this
again leaves the older ones alone. It is Spanish-side data, identical in both
versions.

Run from the project root:  python3 tools/stamp-added.py
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DECKS = [ROOT / "data" / "deck.json", ROOT / "en" / "data" / "deck.json"]
TRACKED = "data/deck.json"


def git(*args):
    out = subprocess.run(["git", "-C", str(ROOT), *args],
                         capture_output=True, text=True)
    if out.returncode:
        print("git failed:", out.stderr.strip(), file=sys.stderr)
        sys.exit(1)
    return out.stdout


def first_seen():
    """id -> the date it first appeared, with a letter when a day has several batches."""
    log = [l for l in git("log", "--reverse", "--format=%H %ad", "--date=short",
                          "--", TRACKED).strip().split("\n") if l]
    seen, per_day = {}, {}
    for line in log:
        sha, date = line.split()
        cards = json.loads(git("show", f"{sha}:{TRACKED}"))["cards"]
        new = [c["id"] for c in cards if c["id"] not in seen]
        if not new:
            continue
        per_day.setdefault(date, []).append(new)
        for cid in new:
            seen[cid] = date
    # a day with more than one batch gets a, b, c... in the order they landed
    for date, batches in per_day.items():
        if len(batches) == 1:
            continue
        for n, batch in enumerate(batches):
            for cid in batch:
                seen[cid] = date + chr(ord("a") + n)
    return seen


def main():
    stamps = first_seen()
    for path in DECKS:
        deck = json.loads(path.read_text(encoding="utf-8"))
        done = missing = 0
        for card in deck["cards"]:
            if card.get("added"):
                continue
            when = stamps.get(card["id"])
            if when:
                card["added"] = when
                done += 1
            else:
                missing += 1
        path.write_text(
            json.dumps(deck, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
            encoding="utf-8")
        note = f", {missing} not in the history yet" if missing else ""
        print(f"{path.relative_to(ROOT)}: stamped {done}{note}")

    batches = {}
    for card in json.loads(DECKS[0].read_text(encoding="utf-8"))["cards"]:
        batches[card.get("added", "?")] = batches.get(card.get("added", "?"), 0) + 1
    print("\nwords by the day they were added:")
    for when in sorted(batches):
        print(f"  {when}: {batches[when]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
