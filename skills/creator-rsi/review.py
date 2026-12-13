"""Turn channel snapshots and previously recorded suggestions into a local review."""
from __future__ import annotations

import argparse
import csv
from html import escape
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from statistics import median

REQUIRED = ("平台", "账号", "作品ID", "发布时间", "窗口小时", "时长秒", "标题", "方向", "播放量")
UNITS = {"播放量": "次", "2秒跳出率": "个百分点", "完播率": "个百分点", "每千播放新增关注": "人"}
RATES = {"2秒跳出率", "完播率"}


def stamp(value):
    dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if dt.utcoffset() is None:
        raise ValueError("时间须含时区，例如 2026-04-01T10:00:00+08:00")
    return dt


def number(value, *, rate=False, integer=False, positive=False):
    raw = str(value).strip()
    n = float(raw.removesuffix("%") if rate else raw)
    if not math.isfinite(n) or n < 0 or (positive and n == 0) or (rate and n > 100):
        raise ValueError(f"数字超出范围 {value}")
    if integer and not n.is_integer():
        raise ValueError(f"需要整数 {value}")
    return int(n) if integer else n


def snapshots(path):
    groups = defaultdict(dict)
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        fields = reader.fieldnames or []
        if set(REQUIRED) - set(fields) or len(fields) != len(set(fields)):
            raise ValueError("请检查缺失或重复的列名。必填列为 " + "、".join(REQUIRED))
        for row in reader:
            try:
                if None in row or None in row.values():
                    raise ValueError("列数与表头不符")
                r = {k: v.strip() for k, v in row.items()}
                missing = [k for k in REQUIRED if not r[k]]
                if missing:
                    raise ValueError("缺少 " + "、".join(missing))
                r["发布时间"] = stamp(r["发布时间"])
                r["窗口小时"] = number(r["窗口小时"], integer=True, positive=True)
                r["时长秒"] = number(r["时长秒"], positive=True)
                r["播放量"] = number(r["播放量"], integer=True)
                for k in RATES | {"新增关注", "首个结果秒"}:
                    r[k] = number(r[k], rate=k in RATES, integer=k == "新增关注") if r.get(k) else None
                if r["首个结果秒"] is not None and r["首个结果秒"] > r["时长秒"]:
                    raise ValueError("首个结果时间超过片长")
                for field in ("标题", "方向", "观众问题", "平台", "账号", "作品ID", "建议ID"):
                    if field in r and len(r[field].splitlines()) > 1:
                        raise ValueError(f"{field}须为单行文字")
                if r.get("已执行", "") not in ("", "是", "否"):
                    raise ValueError("已执行请填是、否或留空")
                if r.get("已执行") and not r.get("建议ID"):
                    raise ValueError("缺少建议ID")
                r["每千播放新增关注"] = (1000 * r["新增关注"] / r["播放量"]
                                    if r["新增关注"] is not None and r["播放量"] else None)
                key = r["平台"], r["账号"], r["窗口小时"]
                if r["作品ID"] in groups[key]:
                    raise ValueError("同平台、账号、窗口内作品ID重复")
                groups[key][r["作品ID"]] = r
            except (ValueError, OverflowError) as e:
                raise ValueError(f"第 {reader.line_num} 行 — {e}") from e
    if not groups:
        raise ValueError("没有可分析的播放记录")
    return groups


def cohort(videos, current):
    return [r for r in videos if 0.8 <= r["时长秒"] / current["时长秒"] <= 1.2]


def center(rows, metric):
    values = [r[metric] for r in rows if r[metric] is not None]
    return median(values) if values else None


def display(value, unit=""):
    if value is None:
        return "缺数据"
    suffix = f" {unit}" if unit and unit != "%" else unit
    return f"{value:,.2f}".rstrip("0").rstrip(".") + suffix


def improvement(metric, value, baseline):
    return (baseline - value) if metric == "2秒跳出率" else (value - baseline)


def review_plans(key, videos, plans):
    """A test changes future advice only with prior, comparable controls and explicit adoption."""
    lines, actions = [], {}
    related = {}
    for p in plans:
        if (p["平台"], p["账号"], p["窗口小时"]) != key:
            continue
        code = p["id"]
        related[code] = p
        refs = [videos.get(i) for i in p["对照作品"]]
        when = stamp(p["登记时间"])
        lines.append(f"- {code} · {p['改动']}（对照 {'、'.join(p['对照作品'])}）")
        lines.append(f"  - 约定让{p['指标']}至少改善 {display(p['至少改善'], UNITS[p['指标']])}，"
                     f"{p['保护指标']}最多退步 {display(p['最多退步'], UNITS[p['保护指标']])}。")
        if any(r is None or r["发布时间"] + timedelta(hours=key[2]) > when for r in refs):
            lines.append("  - 对照缺失或登记时尚未到统计窗口，暂不判定。")
            continue
        attempts = [r for r in videos.values() if r.get("建议ID") == code]
        if not attempts:
            lines.append("  - 尚无对应新片。")
        for r in sorted(attempts, key=lambda v: v["发布时间"]):
            prefix = f"  - {r['作品ID']} "
            if r.get("已执行") != "是":
                lines.append(prefix + "未确认执行，不评价建议。")
                continue
            if r["发布时间"] <= when or len(cohort(refs, r)) != len(refs) or any(
                    b["方向"] != r["方向"] for b in refs):
                lines.append(prefix + "时间、方向或片长不匹配，不评价建议。")
                continue
            metrics = [p["指标"], p["保护指标"]]
            if any(v[m] is None for v in refs + [r] for m in metrics):
                lines.append(prefix + "关键数据不全，暂不判定。")
                continue
            changes = []
            for metric in metrics:
                base = center(refs, metric)
                diff = improvement(metric, r[metric], base)
                changes.append(diff)
                unit = "%" if metric in RATES else UNITS[metric]
                direction = "改善" if diff > 0 else "退步" if diff < 0 else "持平"
                amount = " " + display(abs(diff), UNITS[metric]) if diff else ""
                lines.append(prefix + f"{metric}从 {display(base,unit)} 到 {display(r[metric],unit)}，{direction}{amount}。")
            if round(changes[1], 9) < -p["最多退步"]:
                decision = f"暂停沿用，{p['保护指标']}退步超出预设范围"
            elif round(changes[0], 9) < p["至少改善"]:
                decision = "主指标未达标，调整后再试"
            else:
                decision = "本次达标，换一条同类内容复测"
            lines.append(prefix + decision + "。")
            actions.setdefault(r["方向"], {}).setdefault(code, []).append((decision, p["改动"]))
    for code in sorted({r.get("建议ID") for r in videos.values() if r.get("建议ID")} - related.keys()):
        lines.append(f"- {code} 缺同组建议记录，无法检验。")
    return lines, actions


def check_plans(plans):
    if not isinstance(plans, list):
        raise ValueError("建议文件需为 JSON 数组")
    seen = set()
    for p in plans:
        if not isinstance(p, dict) or not all(isinstance(p[k], str) and p[k].strip()
                for k in ("id", "平台", "账号", "改动", "登记时间", "指标", "保护指标")):
            raise ValueError("请检查建议的名称、时间与指标")
        p["窗口小时"] = number(p["窗口小时"], integer=True, positive=True)
        key = p["平台"], p["账号"], p["窗口小时"], p["id"]
        if key in seen:
            raise ValueError("同组建议ID重复")
        seen.add(key)
        stamp(p["登记时间"])
        ids = p["对照作品"]
        if not isinstance(ids, list) or not ids or not all(isinstance(i, str) and i.strip() for i in ids) or len(set(ids)) != len(ids):
            raise ValueError("对照作品应为不重复的作品ID列表")
        if p["指标"] not in UNITS or p["保护指标"] not in UNITS or p["指标"] == p["保护指标"]:
            raise ValueError("请指定两项不同的有效指标")
        p["至少改善"] = number(p["至少改善"], positive=True)
        p["最多退步"] = number(p["最多退步"])
    return plans


def diagnose(row, videos):
    """Compare each release to earlier snapshots that were observable before it."""
    earlier = [v for v in videos if v["方向"] == row["方向"] and
               v["发布时间"] + timedelta(hours=v["窗口小时"]) <= row["发布时间"]]
    peers = cohort(earlier, row)
    line = f"- {row['作品ID']}《{row['标题']}》 · 播放 {display(row['播放量'])}"
    if not peers:
        return [line + "。缺少当时可用的同方向对照，暂不归因。"]
    result = [line + "。对照 " + "、".join(v["作品ID"] for v in peers) + "。"]
    for metric in ("2秒跳出率", "完播率", "每千播放新增关注"):
        baseline = center(peers, metric)
        value = row[metric]
        if value is None or baseline is None:
            continue
        delta = improvement(metric, value, baseline)
        note = ""
        if delta < 0 and metric == "2秒跳出率":
            t = row["首个结果秒"]
            if t is not None and t > 2:
                note = f"首个结果在 {display(t)} 秒，回看前两秒是否看得出观众会得到什么。"
            else:
                note = "回看首帧、首句与标题是否一致。"
        elif delta < 0 and metric == "完播率":
            note = "核对中后段是否重复演示。没有留存曲线无法定位流失秒数。"
        elif delta < 0:
            note = "检查结尾是否给出继续看这一系列的理由。"
        unit = "%" if metric in RATES else "人"
        result.append(f"  - {metric} {display(value, unit)}，此前中位数 {display(baseline, unit)}。{note}")
    if len(result) == 1:
        result.append("  - 只有播放量可比，暂不诊断开头或完播。")
    return result


def recommend(rows, goal, actions):
    latest = max(rows, key=lambda v: v["发布时间"])
    groups = defaultdict(list)
    for r in cohort(rows, latest):
        if r[goal] is not None:
            groups[r["方向"]].append(r)
    lines = [f"以最近作品 {latest['作品ID']} 的 {display(latest['时长秒'])} 秒为参照，片长差限于 ±20%。"]
    ranked = sorted(groups.items(), key=lambda item: center(item[1], goal), reverse=goal != "2秒跳出率")
    if not ranked:
        return lines + [f"缺少{goal}数据，无法按此目标推荐。"]
    unit = "%" if goal in RATES else UNITS[goal]
    for topic, peers in ranked:
        ids = "、".join(v["作品ID"] for v in peers)
        lines.append(f"- {topic} · {len(peers)} 条，{goal}中位数 {display(center(peers,goal), unit)}（{ids}）")
    eligible = [(t, group) for t, group in ranked if len(group) >= 2]
    if not eligible:
        return lines + ["", "各方向只有一条可比记录，先积累样本，暂不推荐优先级。"]
    best = center(eligible[0][1], goal)
    for topic, peers in eligible:
        if center(peers, goal) != best:
            break
        label = "可继续试" if len(eligible) == 1 else "优先试"
        lines.extend(["", f"**{label}「{topic}」。**", ""])
        seen = {v["标题"] for v in rows}
        question = next((r for r in reversed(peers) if r.get("观众问题") and r["观众问题"] not in seen), None)
        if question:
            lines.append(f"备选题「{question['观众问题']}」来自 {question['作品ID']} 记录的观众问题。")
        else:
            lines.append("缺少未使用的观众问题，先结合候选池与素材提出具体选题。")
        for code, evidence in actions.get(topic, {}).items():
            decision, change = evidence[-1]
            if len({d for d, _ in evidence}) > 1:
                decision = "多次结果不一致，暂不沿用"
            lines.extend(["", f"上次试了「{change}」（{code}）。{decision}。"])
    return lines


def report(groups, plans, goal):
    lines = ["# CreatorRSI · 视频复盘", "", "以下为历史对照。数据差异用于提出可验证的改动，不能证明成因。"]
    for key, videos in sorted(groups.items()):
        platform, account, hours = key
        rows = sorted(videos.values(), key=lambda r: (r["发布时间"], r["作品ID"]))
        feedback, actions = review_plans(key, videos, plans)
        lines += ["", f"## {platform} · {account} · 发布后 {hours} 小时", "", "### 下一条拍什么", ""]
        lines += recommend(rows, goal, actions)
        lines += ["", "### 上次的建议还适用吗", ""] + (feedback or ["没有可核对的建议。"])
        lines += ["", "### 逐条回看", ""]
        for row in reversed(rows):
            lines += diagnose(row, rows)
    for p in plans:
        if (p["平台"], p["账号"], p["窗口小时"]) not in groups:
            lines.append(f"\n建议 {p['id']} 没有相应平台、账号和窗口的记录。")
    return escape("\n".join(lines), quote=False).replace("[", "&#91;").replace("]", "&#93;")


def main():
    parser = argparse.ArgumentParser(description="从本地视频播放记录复盘，推荐下一条的方向")
    parser.add_argument("csv", type=Path)
    parser.add_argument("--plans", type=Path, help="事前登记的建议 JSON")
    parser.add_argument("--goal", choices=UNITS, default="播放量")
    args = parser.parse_args()
    try:
        groups = snapshots(args.csv)
        plans = check_plans(json.loads(args.plans.read_text(encoding="utf-8-sig"))) if args.plans else []
        print(report(groups, plans, args.goal))
    except (OSError, ValueError, OverflowError, csv.Error, TypeError, KeyError) as exc:
        sys.exit(f"无法分析，请核对输入文件 — {exc}")


if __name__ == "__main__":
    main()
