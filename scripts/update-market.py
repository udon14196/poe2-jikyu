#!/usr/bin/env python3
"""Fetch poe.ninja PoE2 economy prices server-side and write market.json.

poe.ninja API sends no Access-Control-Allow-Origin header, so browsers on
GitHub Pages cannot fetch it directly (CORS). This script runs in GitHub
Actions (server-side, no CORS) and commits market.json next to index.html;
the page then fetches ./market.json from its own origin.
"""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://poe.ninja"
CATEGORIES = [
    ("Currency", "カレンシー"), ("Expedition", "エクスペディション"),
    ("Fragments", "フラグメント"), ("Ritual", "オーメン"),
    ("Essences", "エッセンス"), ("SoulCores", "ソウルコア"),
    ("Runes", "ルーン"), ("Abyss", "アビス"),
    ("UncutGems", "未カットジェム"), ("LineageSupportGems", "リネージュ"),
    ("Delirium", "液体の感情"), ("Breach", "触媒"),
    ("Verisium", "ヴェリシウム"), ("Idols", "アイドル"),
    ("Forgemarks", "フォージマーク"),
]


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "poe2-jikyu market updater"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def main():
    leagues = get_json(BASE + "/poe2/api/economy/leagues")
    league = leagues[0]["id"]
    by_id = {}
    divine = chaos = exalted = None
    ok = 0
    for typ, ja in CATEGORIES:
        q = urllib.parse.urlencode({"league": league, "type": typ})
        try:
            data = get_json(BASE + "/poe2/api/economy/exchange/current/overview?" + q)
        except Exception as e:  # keep going with other categories
            print(f"skip {typ}: {e}")
            continue
        ok += 1
        names = {i["id"]: i["name"] for i in data.get("items", [])}
        for line in data.get("lines", []):
            pv = line.get("primaryValue")
            if not isinstance(pv, (int, float)) or pv < 0:
                continue
            if typ == "Currency":
                if line["id"] == "divine":
                    divine = pv
                elif line["id"] == "chaos":
                    chaos = pv
                elif line["id"] == "exalted":
                    exalted = pv
            vol = line.get("volumePrimaryValue") or 0
            item = [line["id"], names.get(line["id"], line["id"]), ja, pv, vol]
            if line["id"] not in by_id or vol > by_id[line["id"]][4]:
                by_id[line["id"]] = item
    if ok == 0 or not by_id:
        raise SystemExit("no market data fetched; keeping previous market.json")
    # primaryValue is already divine-denominated (divine line == 1)
    factor = 1 / divine if divine else 1
    items = sorted(by_id.values(), key=lambda a: -a[4])
    items = [[a[0], a[1], a[2], a[3] * factor, a[4] * factor] for a in items]
    market = {
        "league": league,
        "fetchedAt": int(time.time() * 1000),
        "chaosPerDivine": divine / chaos if divine and chaos else None,
        "exaltedPerDivine": divine / exalted if divine and exalted else None,
        "items": items,
    }
    out = Path(__file__).resolve().parent.parent / "market.json"
    out.write_text(json.dumps(market, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {out}: {len(items)} items, league={league}, "
          f"1div={market['chaosPerDivine']} chaos / {market['exaltedPerDivine']} exalted")


if __name__ == "__main__":
    main()
