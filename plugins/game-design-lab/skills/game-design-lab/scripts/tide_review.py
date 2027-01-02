#!/usr/bin/env python3
"""以相同牌序比較兩種掌舵順序，檢查不同座位的選擇機會。"""

import json
import sys
from collections import Counter
from itertools import permutations

from lab import ROOT, check, read_json, review
from tide_study import DECK


def measure(decks, order):
    choices, informed = [0] * 4, [0] * 4
    for deck in decks:
        left = Counter(deck)
        for seat, card in zip(order, deck):
            # 方向編碼 0/1 為東西，2/3 為南北。只能得知軸和歷史牌。
            a, b = left[card], left[card ^ 1]
            if a and b:
                choices[seat - 1] += 1
                if a != b:
                    informed[seat - 1] += 1
            left[card] -= 1
    return {"order": order, "choices": choices, "informed": informed}


def snapshot(plan, result, deck_count, informed_floor):
    values = result["choices"]
    counts = Counter(result["order"])
    version = "".join(map(str, result["order"]))
    source = "scripts/tide_review.py，順序 " + version

    def row(key, metric, priority, rule, target, value):
        return dict(id=key, metric=metric, priority=priority, rule=rule, target=target,
                    value=value, kind="simulation", unit="次", source=source)

    return {
        "title": plan["title"], "version": version,
        "goal": plan["goal"], "mechanics": [],
        "scenario": f"同一副八張方向牌的 {deck_count} 種牌序，提示只有軸，已翻牌公開。",
        "checks": [
            row("seat_gap", "各座位可選兩個方向的總次數極差", "goal", "max", 0,
                max(values) - min(values)),
            row("min_informed", "可用張數差推理的次數最少的座位", "guardrail", "min",
                informed_floor, min(result["informed"])),
            row("turns", "各座位掌舵次數偏離兩次的最大值", "blocker", "exact", 0,
                max(abs(counts[s] - 2) for s in range(1, 5))),
        ],
    }


def main():
    plan = read_json(ROOT / "assets" / "tabletop.json")
    cards = read_json(ROOT / "references" / "strategies.json")
    validation = check(plan, {c["id"]: c for c in cards})
    if validation["status"] != "ready_for_review":
        print(json.dumps(validation, ensure_ascii=False))
        return 1
    if plan["group_size"] != 4 or plan["session"]["rounds"] != len(DECK):
        raise ValueError("此模型只適用四人八輪")
    decks = sorted(set(permutations(DECK)))
    base = measure(decks, [1, 2, 3, 4, 1, 2, 3, 4])
    candidate = measure(decks, [1, 2, 3, 4, 1, 4, 3, 2])
    floor = min(base["informed"])
    report = review(snapshot(plan, base, len(decks), floor),
                    snapshot(plan, candidate, len(decks), floor))
    print(json.dumps({"decks": len(decks), "baseline": base, "candidate": candidate,
                      "report": report}, ensure_ascii=False, indent=2))
    return int(report["status"] == "blocked")


if __name__ == "__main__":
    sys.exit(main())
