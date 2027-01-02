#!/usr/bin/env python3
"""離線設計檢查。只有通過硬規則才附上供人或 AI 評讀的問題。"""

import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path

from game_review import MEASUREMENT, SNAPSHOT, audit

ROOT = Path(__file__).resolve().parents[1]
SOURCE_NOTE = "外部書目尚待逐篇連線核對。引用前請確認原文與適用範圍。"
MEDIA = ("digital", "tabletop", "activity", "incentive")
POSITIVE = (1, None)
NATURAL = (0, None)
TRIAL = {
    "metric": str, "unit": str, "window": str, "control": str, "variant": str,
    "min_per_arm": POSITIVE, "min_gain_pp": (1, 100), "guardrail": str,
    "max_harm_pct": (0, 100),
}
ARM = {"n": POSITIVE, "success": NATURAL, "harm": NATURAL}
PLAN = {
    "title": str, "medium": MEDIA, "audience": str, "goal": str,
    "players": POSITIVE, "group_size": POSITIVE, "strategies": [str],
    "loop": {"action": str, "feedback": str, "end": str},
    "session": {
        "setup_s": NATURAL, "rounds": POSITIVE, "round_s": POSITIVE,
        "wrap_s": NATURAL, "limit_s": POSITIVE,
    },
    "trial": TRIAL,
}
OPTIONAL = {
    "kits": POSITIVE,
    "reward": {
        "unit_cost": NATURAL, "per_person_cap": POSITIVE, "budget": NATURAL,
        "opt_out": str, "abuse_control": str,
    },
    "scoring": {"rule": ("exact", "at_least"), "target": NATURAL, "deltas": [(0, 1000)]},
    "observations": {"control": ARM, "variant": ARM},
}


def strict_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"重複欄位 {key}")
        obj[key] = value
    return obj


def invalid_number(value):
    raise ValueError(f"非 JSON 數字 {value}")


def read_json(path):
    raw = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
    return json.loads(raw, object_pairs_hook=strict_object, parse_constant=invalid_number)


def error(code, path, message):
    return {"code": code, "path": path or "$", "message": message}


def validate(value, schema, path=""):
    """以欄位路徑回報所有結構錯誤。只有根物件允許選填區塊。"""
    if isinstance(schema, dict):
        if not isinstance(value, dict):
            yield error("object", path, "請提供物件")
            return
        required = dict(schema)
        fields = dict(schema)
        if schema is PLAN:
            fields.update(OPTIONAL)
            if value.get("medium") == "tabletop":
                required["kits"] = POSITIVE
            if value.get("medium") == "incentive":
                required["reward"] = OPTIONAL["reward"]
        prefix = path + "." if path else ""
        for key in sorted(required.keys() - value.keys()):
            yield error("required", prefix + key, "缺少必填欄位")
        for key, item in value.items():
            if key not in fields:
                yield error("unknown", prefix + key, "未定義欄位，請檢查拼字")
            else:
                yield from validate(item, fields[key], prefix + key)
    elif isinstance(schema, list):
        if not isinstance(value, list) or (not value and schema is not SNAPSHOT["mechanics"]):
            yield error("list", path, "請提供非空陣列")
            return
        for i, item in enumerate(value):
            yield from validate(item, schema[0], f"{path}[{i}]")
    elif schema is MEASUREMENT or schema is int:
        if type(value) is not int and not (schema is MEASUREMENT and value is None):
            yield error("integer", path, "請提供整數，僅未測量的 value 可用 null")
    elif schema is str:
        if not isinstance(value, str) or not value.strip():
            yield error("text", path, "請填入非空白文字")
    elif isinstance(schema[0], str):
        if value not in schema:
            yield error("choice", path, "可選值為 " + "、".join(schema))
    else:
        low, high = schema
        if type(value) is not int or value < low or (high is not None and value > high):
            bound = f"{low} 至 {high}" if high is not None else f"至少 {low}"
            yield error("integer", path, f"請提供{bound} 的整數")


def scoring(score, rounds, facts):
    deltas = score["deltas"]
    if rounds > 500 or len(deltas) > 16:
        return [error("model_limit", "scoring", "精確計分支援至多 500 回合及 16 種增量")]
    if len(set(deltas)) != len(deltas):
        return [error("duplicate", "scoring.deltas", "只列相異增量，重複值不代表機率")]
    # 第 i 位代表 i 分可達，每輪由所有上一輪可達分數各自轉移。
    bits = 1
    for _ in range(rounds):
        previous, bits = bits, 0
        for delta in deltas:
            bits |= previous << delta
    low, high = rounds * min(deltas), bits.bit_length() - 1
    facts.update(min_score=low, max_score=high, reachable_totals=bin(bits).count("1"))
    target = score["target"]
    if score["rule"] == "exact":
        possible = target <= high and (bits >> target) & 1
        forced = low == high == target
    else:
        possible, forced = high >= target, low >= target
    if not possible:
        return [error("unreachable", "scoring.target", f"結算無法達標，分數範圍 {low} 到 {high}，中間可能有缺值")]
    if forced:
        return [error("forced_win", "scoring.target", "所有路徑都達標，若只記錄進度可移除勝負模型")]
    return []


def evaluate(trial, observations, errors):
    rates = {}
    for label, arm in observations.items():
        for key in ("success", "harm"):
            if arm[key] > arm["n"]:
                errors.append(error("count", f"observations.{label}.{key}", "人次或單位數超過樣本數"))
        if arm["harm"] * 100 > trial["max_harm_pct"] * arm["n"]:
            errors.append(error("guardrail", f"observations.{label}.harm", "不良事件比率超標，暫停並查明原因"))
        rates[label] = Fraction(arm["success"], arm["n"])
    gain = 100 * (rates["variant"] - rates["control"])
    if any(arm["n"] < trial["min_per_arm"] for arm in observations.values()):
        decision = "insufficient"
    elif gain >= trial["min_gain_pp"]:
        decision = "threshold_met"
    else:
        decision = "revise"
    return {"decision": decision, "gain_pp": round(float(gain), 4)}


def check(plan, catalog):
    errors = list(validate(plan, PLAN))
    blocked = {"status": "blocked", "errors": errors}
    if errors:
        return blocked
    ids = plan["strategies"]
    if len(ids) != len(set(ids)):
        errors.append(error("duplicate", "strategies", "請勿重複選用同一策略"))
    for i, key in enumerate(ids):
        if key not in catalog:
            errors.append(error("strategy", f"strategies[{i}]", "找不到策略，請用 list 查詢代碼"))
    groups, remainder = divmod(plan["players"], plan["group_size"])
    if remainder:
        errors.append(error("groups", "group_size", f"等額分組剩 {remainder} 人，請調整組別"))
    elif "kits" in plan and plan["kits"] < groups:
        errors.append(error("kits", "kits", f"同步進行需要至少 {groups} 套器材"))
    session = plan["session"]
    total = session["setup_s"] + session["rounds"] * session["round_s"] + session["wrap_s"]
    facts = {"groups": groups, "total_s": total, "slack_s": session["limit_s"] - total}
    if total > session["limit_s"]:
        errors.append(error("time", "session.limit_s", f"超時 {total - session['limit_s']} 秒"))
    if "scoring" in plan:
        errors.extend(scoring(plan["scoring"], session["rounds"], facts))
    if "reward" in plan:
        reward = plan["reward"]
        cost = plan["players"] * reward["unit_cost"] * reward["per_person_cap"]
        facts["max_cost"] = cost
        if cost > reward["budget"]:
            errors.append(error("budget", "reward.budget", f"全員領滿時超支 {cost - reward['budget']}"))
    trial = plan["trial"]
    if trial["control"].strip() == trial["variant"].strip():
        errors.append(error("identical", "trial.variant", "實驗組與對照組敘述完全相同"))
    pilot = {"decision": "unmeasured"}
    if "observations" in plan:
        pilot = evaluate(trial, plan["observations"], errors)
    if errors:
        return blocked
    return {
        "status": "ready_for_review", "facts": facts, "pilot": pilot,
        "source_note": SOURCE_NOTE,
        "sources": [{"id": key, "url": catalog[key]["url"], "limit": catalog[key]["limit"]}
                    for key in ids],
        "review": [catalog[key]["question"] for key in ids],
    }


def review(base, candidate=None):
    errors = list(validate(base, SNAPSHOT, "baseline"))
    if candidate is not None:
        errors.extend(validate(candidate, SNAPSHOT, "candidate"))
    if errors:
        return {"status": "blocked", "errors": errors}
    return audit(base, candidate, read_json(ROOT / "references" / "mechanics.json"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="cmd", required=True)
    listing = commands.add_parser("list", help="依需求列出有來源的策略")
    listing.add_argument("--goal", help="搜尋策略名稱、需求或代碼")
    checker = commands.add_parser("check", help="執行規則及試玩門檻檢查")
    checker.add_argument("file", help="JSON 路徑或 -（標準輸入）")
    mechanisms = commands.add_parser("mechanics", help="查詢既有遊戲的機制與試玩方式")
    mechanisms.add_argument("--goal", help="以類別、名稱、原文標題或代碼搜尋")
    reviewer = commands.add_parser("review", help="審查既有遊戲或比較兩個版本")
    reviewer.add_argument("file", help="原版審查 JSON 路徑或 -")
    reviewer.add_argument("--candidate", help="候選版審查 JSON 路徑或 -")
    args = parser.parse_args()
    try:
        if args.cmd in ("check", "list"):
            cards = read_json(ROOT / "references" / "strategies.json")
            catalog = {card["id"]: card for card in cards}
            if len(catalog) != len(cards):
                raise ValueError("策略代碼重複")
        if args.cmd in ("list", "mechanics"):
            term = (args.goal or "").strip().casefold()
        if args.cmd == "list":
            report = {"source_note": SOURCE_NOTE, "strategies": [c for c in cards if any(
                term in c[k].casefold() for k in ("goal", "name", "id"))]}
        elif args.cmd == "mechanics":
            report = read_json(ROOT / "references" / "mechanics.json")
            report["cards"] = [c for c in report["cards"] if any(
                term in c[k].casefold() for k in ("group", "title", "name", "id"))]
        elif args.cmd == "review":
            if args.file == args.candidate == "-":
                raise ValueError("原版與候選版只能有一份從標準輸入讀取")
            base = read_json(args.file)
            candidate = None
            if args.candidate is not None:
                candidate = read_json(args.candidate)
                if candidate is None:
                    raise ValueError("候選版不可為 null")
            report = review(base, candidate)
        else:
            report = check(read_json(args.file), catalog)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return int(report.get("status") == "blocked")
    except (OSError, ValueError, RecursionError) as exc:
        print(json.dumps({"status": "input_error", "message": str(exc)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    sys.exit(main())
