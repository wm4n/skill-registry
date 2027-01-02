#!/usr/bin/env python3
"""潮汐郵局的完整枚舉。兩策略共用所有牌序與每輪二選一的同一串決勝位元。"""

import json
from collections import Counter
from itertools import permutations, product

# 0、1 為東西，2、3 為南北。每個方向兩張。
DECK = (0, 0, 1, 1, 2, 2, 3, 3)


def compare(deck):
    remaining = Counter(deck)
    turns = []
    for card in deck:
        first = card // 2 * 2
        second = first + 1
        # 提示只揭露軸，依翻開過的牌決定是否有較常見的方向。
        if remaining[first] == remaining[second]:
            preferred = None
        else:
            preferred = first if remaining[first] > remaining[second] else second
        turns.append((card, first, preferred))
        remaining[card] -= 1
    for coins in product((0, 1), repeat=len(deck)):
        random_score = memory_score = 0
        for bit, (card, first, preferred) in zip(coins, turns):
            guess = first + bit
            random_score += guess == card
            memory_score += (guess if preferred is None else preferred) == card
        yield random_score, memory_score


def summarize(counts):
    paths = sum(counts.values())
    return {
        "counts": [counts[i] for i in range(9)],
        "mean": sum(score * n for score, n in counts.items()) / paths,
        "win_pct": {i: round(100 * sum(n for score, n in counts.items() if score >= i)
                             / paths, 4) for i in range(4, 9)},
    }


def study():
    baseline, memory = Counter(), Counter()
    decks = set(permutations(DECK))
    for deck in decks:
        for score_a, score_b in compare(deck):
            baseline[score_a] += 1
            memory[score_b] += 1
    return {
        "decks": len(decks), "paths_per_strategy": sum(baseline.values()),
        "random": summarize(baseline), "memory": summarize(memory),
    }


if __name__ == "__main__":
    print(json.dumps(study(), indent=2))
