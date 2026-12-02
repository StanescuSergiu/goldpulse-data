#!/usr/bin/env python3
"""GoldPulse collector - by Scrumex.

Runs on GitHub Actions every hour (also while your PC is off). Downloads TSM's public price file
for your WoW Forever realm and, when TSM has published new data, saves a small snapshot
(item id + lowest buyout) to data/snaps/. GoldPulse Sync on your PC downloads these.
Only uses TSM's public CSV files (https://tradeskillmaster.com/public-data).
"""
import csv, datetime, gzip, io, json, os, pathlib, sys, time, urllib.request

GAME = os.environ.get("TSM_GAME", "forever")
REGION = os.environ.get("TSM_REGION", "eu")
REALM = os.environ.get("TSM_REALM", "pvp-horde")
KEEP_DAYS = int(os.environ.get("KEEP_DAYS", "30"))
URL = f"https://public-data.tradeskillmaster.com/{GAME}/{REGION}/realm/{REALM}/items.csv"

root = pathlib.Path("data")
(root / "snaps").mkdir(parents=True, exist_ok=True)
state_path = root / "state.json"
state = json.loads(state_path.read_text()) if state_path.exists() else {}

req = urllib.request.Request(URL, headers={"User-Agent": "GoldPulse-collector/1.0 (personal use, hourly)"})
with urllib.request.urlopen(req, timeout=90) as r:
    text = r.read().decode("utf-8")
rows = list(csv.DictReader(io.StringIO(text)))
if not rows:
    print("TSM file is empty - nothing to do")
    sys.exit(0)

updated = rows[0].get("updatedAt", "")
if not updated:
    print("no updatedAt column - nothing to do")
    sys.exit(0)
if state.get("updatedAt") == updated:
    print("no new data since", updated)
    sys.exit(0)

t = int(datetime.datetime.fromisoformat(updated.replace("Z", "+00:00")).timestamp())
lines = []
for r in rows:
    item, buy = (r.get("itemId") or "").strip(), (r.get("minBuyout") or "0").strip()
    if item.isdigit() and buy.isdigit() and int(buy) > 0:
        lines.append(f"{item},{buy}")

name = f"snaps/{t}.csv.gz"
with gzip.open(root / name, "wt", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")

index_path = root / "index.txt"
entries = [l.strip() for l in (index_path.read_text().splitlines() if index_path.exists() else []) if l.strip()]
entries.append(f"{t},{name}")
cut = time.time() - KEEP_DAYS * 86400
keep = {}
for e in entries:
    et, en = e.split(",", 1)
    if int(et) < cut:
        (root / en).unlink(missing_ok=True)
    else:
        keep[int(et)] = en
index_path.write_text("".join(f"{k},{v}\n" for k, v in sorted(keep.items())))

state["updatedAt"] = updated
state_path.write_text(json.dumps(state))
print(f"saved {name}: {len(lines)} items, TSM data from {updated}")
