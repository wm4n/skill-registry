"""既有遊戲的單版檢查與同條件比較。由 lab.py 驗證輸入結構。"""

import operator

MEASUREMENT = object()
RULES = {"max": operator.le, "min": operator.ge, "exact": operator.eq}
PRIORITY = ("blocker", "guardrail", "goal")
SNAPSHOT = {
    "title": str, "version": str, "goal": str, "scenario": str,
    "mechanics": [str],
    "checks": [{
        "id": str, "metric": str, "unit": str, "source": str,
        "kind": ("rule", "test", "simulation", "playtest", "synthetic"),
        "priority": PRIORITY, "rule": tuple(RULES),
        "target": int, "value": MEASUREMENT,
    }],
}


def passed(row):
    return row["value"] is not None and RULES[row["rule"]](row["value"], row["target"])


def distance(row):
    return 0 if passed(row) else abs(row["value"] - row["target"])


def index(snapshot, label, cards, errors):
    rows = {}
    for i, row in enumerate(snapshot["checks"]):
        if row["id"] in rows:
            errors.append({"code": "duplicate", "path": f"{label}.checks[{i}].id",
                           "message": "指標代碼重複"})
        rows[row["id"]] = row
    seen = set()
    for i, key in enumerate(snapshot["mechanics"]):
        if key in seen or key not in cards:
            errors.append({"code": "mechanic", "path": f"{label}.mechanics[{i}]",
                           "message": "機制代碼重複或不存在，請用 mechanics 查詢"})
        seen.add(key)
    return rows


def compare(before, after):
    diff = {"delta": {}, "changed": [], "resolved": [], "regressed": [],
            "lost": [], "newly_measured": [], "baseline_checks": list(before.values())}
    for key, old in before.items():
        new = after[key]
        a, b = old["value"], new["value"]
        if a is None or b is None:
            if a != b:
                diff["lost" if b is None else "newly_measured"].append(key)
            continue
        diff["delta"][key] = b - a
        if a != b:
            diff["changed"].append(key)
        if not passed(old) and passed(new):
            diff["resolved"].append(key)
        if distance(new) > distance(old):
            diff["regressed"].append(key)
    return diff


def audit(base, candidate, library):
    errors = []
    report = {"status": "blocked", "errors": errors}
    cards = {c["id"]: c for c in library["cards"]}
    if len(cards) != len(library["cards"]):
        raise ValueError("機制庫代碼重複")
    before = index(base, "baseline", cards, errors)
    current, rows = base, before
    if candidate is not None:
        current = candidate
        rows = index(candidate, "candidate", cards, errors)
        mismatches = [k for k in ("title", "scenario", "goal") if base[k] != candidate[k]]
        if base["version"] == candidate["version"]:
            mismatches.append("version")
        if before.keys() != rows.keys():
            mismatches.append("checks")
        for key in before.keys() & rows.keys():
            for field in ("metric", "unit", "kind", "priority", "rule", "target"):
                if before[key][field] != rows[key][field]:
                    mismatches.append(f"checks.{key}.{field}")
        for field in sorted(mismatches):
            errors.append({"code": "incomparable", "path": "candidate." + field,
                           "message": "版本需有別，遊戲、目標、測試情境與指標規格須相同"})
    if errors:
        return report

    if candidate is not None:
        diff = compare(before, rows)
        report["comparison"] = diff
        report["baseline_version"] = base["version"]
        for key in diff["lost"]:
            errors.append({"code": "lost", "path": f"candidate.checks.{key}.value",
                           "message": "新版缺少原本已有的測量結果"})

    findings, missing = [], []
    report.update(title=current["title"], version=current["version"], goal=current["goal"],
                  scenario=current["scenario"], findings=findings, unverified=missing,
                  checks=list(rows.values()))
    for key, row in sorted(rows.items(), key=lambda pair: PRIORITY.index(pair[1]["priority"])):
        if passed(row):
            continue
        if row["value"] is None:
            missing.append(key)
        else:
            findings.append({**row, "gap": distance(row)})
        if row["priority"] != "goal":
            errors.append({"code": row["priority"], "path": f"checks.{key}.value",
                           "message": "必要檢查未測量" if row["value"] is None else "必要檢查未通過"})
    if len(missing) == len(rows):
        errors.append({"code": "no_evidence", "path": "checks",
                       "message": "所有指標都未測量，請先取得至少一項可核對的結果"})
    if errors:
        return report

    report.update(status="ready_for_review", review=[cards[key] for key in current["mechanics"]])
    if report["review"]:
        report["source_note"] = library["source"]
    return report
