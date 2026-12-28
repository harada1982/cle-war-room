#!/usr/bin/env python3
"""CLE War Room Analytics & Meta_Brain v2.1 Rule Engine.

Used both for CLI diagnostics after reading user screenshots/videos and
for syncing cle_state.json into the interactive HTML War Room artifact.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
STATE_PATH = BASE_DIR / "cle_state.json"

GRADE_ORDER = ["D", "D+", "C", "C+", "B", "B+", "A", "A+", "S", "S+", "S1", "S2", "S3"]


def grade_index(grade: str) -> int:
    g = grade.strip().upper()
    return GRADE_ORDER.index(g) if g in GRADE_ORDER else -1


def compute_daily_deltas(history: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    prev: dict[str, Any] | None = None
    for item in history:
        g = item["games"]
        w = item["wins"]
        l = item["losses"]
        win_pct = (w / g * 100.0) if g else 0.0
        if prev is None:
            dg, dw, dl = g, w, l
            d_rating = None
            d_rank = None
            day_ops = item["ops"]
            day_era = item["era"]
        else:
            dg = g - prev["games"]
            dw = w - prev["wins"]
            dl = l - prev["losses"]
            d_rating = item["rating"] - prev["rating"]
            d_rank = prev["rank"] - item["rank"]  # positive = improved rank
            day_ops = (
                (item["ops"] * g - prev["ops"] * prev["games"]) / dg
                if dg > 0
                else item["ops"]
            )
            day_era = (
                (item["era"] * g - prev["era"] * prev["games"]) / dg
                if dg > 0
                else item["era"]
            )
        d_win_pct = (dw / dg * 100.0) if dg > 0 else 0.0
        rows.append(
            {
                **item,
                "winPct": round(win_pct, 1),
                "deltaGames": dg,
                "deltaWins": dw,
                "deltaLosses": dl,
                "deltaWinPct": round(d_win_pct, 1),
                "deltaRating": d_rating,
                "deltaRank": d_rank,
                "impliedDayOps": round(day_ops, 3),
                "impliedDayEra": round(day_era, 2),
            }
        )
        prev = item
    return rows


def evaluate_potential_roll(
    role: str,
    slug_or_suppress: str,
    secondary_a: str,
    secondary_b: str,
    bonus: str = "C",
) -> dict[str, Any]:
    """Evaluate a rolled potential panel against Meta_Brain v2.1 rules."""
    main_idx = grade_index(slug_or_suppress)
    a_idx = grade_index(secondary_a)
    b_idx = grade_index(secondary_b)
    bonus_idx = grade_index(bonus)

    if role == "pitcher":
        # Target: 長抑 S/S+ + 快/變雙過 T1 (B)
        main_ok = main_idx >= grade_index("S")
        t1_both = a_idx >= grade_index("B") and b_idx >= grade_index("B")
        t2_any = a_idx >= grade_index("S+") or b_idx >= grade_index("S+")
        if main_ok and t1_both:
            tier = "神盤 (雙 T1 + 跨 T2)" if t2_any else "達標可留 (長抑 S+雙球種過 T1)"
            if bonus_idx >= grade_index("A"):
                tier += "＋沉穩加分"
            return {"verdict": "KEEP", "summary": tier}
        reasons = []
        if not main_ok:
            reasons.append(f"長抑 {slug_or_suppress} 未達 S")
        if a_idx < grade_index("B"):
            reasons.append(f"快球 {secondary_a} 未過 T1 (B)")
        if b_idx < grade_index("B"):
            reasons.append(f"變球 {secondary_b} 未過 T1 (B)")
        return {"verdict": "REROLL", "summary": "未達標：" + "、".join(reasons)}
    else:
        # Hitter (Judge '26 target: 揮大棒 S/S+ + 關鍵 A+/S)
        main_ok = main_idx >= grade_index("S")
        clutch_ok = a_idx >= grade_index("A+")
        if main_ok and clutch_ok:
            return {"verdict": "KEEP", "summary": f"達標可留（揮大棒 {slug_or_suppress} ＋ 關鍵 {secondary_a}）"}
        reasons = []
        if not main_ok:
            reasons.append(f"揮大棒 {slug_or_suppress} 未達 S")
        if not clutch_ok:
            reasons.append(f"關鍵 {secondary_a} 未達 A+")
        return {"verdict": "REROLL", "summary": "未達標：" + "、".join(reasons)}


def score_skill_effect(
    role: str,
    self_buff: dict[str, float],
    opp_debuff: dict[str, float],
    uptime: float = 1.0,
    cle_modifier: float = 1.0,
) -> dict[str, float]:
    """Disciplined skill value calculator combining:
    1) FMKorea pure-sim stat weights (Pitcher: STU 1.20 / MOV 1.15 / CTRL 0.20;
       Hitter: POW 1.10 / CON 0.90 / EYE 0.40 / PAT 0.20)
    2) Real-match activation uptime discount (e.g., Away 0.70 / Home 0.30, inning/order odds)
    3) CLE-specific roster fit modifier (e.g., low-VEL SP penalty for HOOT, LR1 vs LR2 fit).
    """
    p_weights = {"stu": 1.20, "mov": 1.15, "ctrl": 0.20}
    h_weights = {"pow": 1.10, "con": 0.90, "eye": 0.40, "pat": 0.20}

    if role == "pitcher":
        own_val = sum(self_buff.get(k, 0.0) * w for k, w in p_weights.items())
        opp_val = sum(abs(opp_debuff.get(k, 0.0)) * w for k, w in h_weights.items())
    else:
        own_val = sum(self_buff.get(k, 0.0) * w for k, w in h_weights.items())
        opp_val = sum(abs(opp_debuff.get(k, 0.0)) * w for k, w in p_weights.items())

    raw_net = own_val + opp_val
    effective = raw_net * max(0.0, min(1.0, uptime)) * cle_modifier
    return {
        "ownWeighted": round(own_val, 2),
        "oppDebuffWeighted": round(opp_val, 2),
        "rawNet": round(raw_net, 2),
        "effectiveScore": round(effective, 2),
    }


def check_red_lines(state: dict[str, Any], player: str, resource_type: str) -> list[str]:
    """Return any violated Meta_Brain v2.2 guardrails."""
    alerts: list[str] = []
    blocked = set()
    protected_aura = set()
    for rule in state["redLines"]:
        for p in rule.get("blockedPlayers", []):
            blocked.add(p)
        for p in rule.get("protectedAuraPlayers", []):
            protected_aura.add(p)

    high_tier_res = {"高級潛力重設券", "技改券", "界突卡", "重新分配訓練券"}
    if player in blocked and resource_type in high_tier_res:
        alerts.append(f"紅線攔截：{player} 屬於過渡／待轉移卡，嚴禁投入 {resource_type}！")

    if player in protected_aura and resource_type in {"整組洗技", "移出輪值", "移入長期保管", "技改券"}:
        alerts.append(
            f"唯一光環紅線攔截：{player} 持有全隊唯一『投手化學效應 (HOF)』光環！洗技必須鎖定化學效應，且不可無接班就移出輪值！"
        )

    if resource_type == "高級潛力重設券":
        rem = state["resources"]["premiumPotentialReset"]["value"] - 1
        min_keep = state["resources"]["premiumPotentialReset"].get("reserveMin", 1)
        if rem < min_keep:
            alerts.append(
                f"紅線攔截：高級潛力重設券消耗後僅剩 {rem} 張，違反至少留 {min_keep} 張（給 Rollie Fingers / Moment Holderman）規則！"
            )

    if resource_type == "重新分配訓練券":
        alerts.append("紅線攔截：重新分配訓練券目前全隊稽核皆達期望值，鎖定留存不花！")

    return alerts


def generate_summary(state: dict[str, Any]) -> str:
    deltas = compute_daily_deltas(state["season140History"])
    latest = deltas[-1]
    target_rating = state["meta"]["targets"]["rating"]
    rating_gap = target_rating - latest["rating"]
    est_rem_games = max(0, state["meta"]["targets"]["seasonGamesEstimate"] - latest["games"])

    dr_str = f"{latest['deltaRating']:+d}" if latest["deltaRating"] is not None else "開季起點"
    dk_str = f"{latest['deltaRank']:+d}" if latest["deltaRank"] is not None else "開季起點"
    season_lbl = state["meta"].get("seasonLabel", "第 141 季")

    lines = [
        f"=== CLE 戰情快報 ({season_lbl} | {state['meta']['updatedAt']} | {state['meta']['version']}) ===",
        f"最新節點：{latest['label']} ({latest['games']}G) | {latest['tier']} {latest['rating']}/{latest['ratingCap']} | TOP {latest['rank']}",
        f"單日 Δ ({latest['deltaGames']}G)：{latest['deltaWins']}-{latest['deltaLosses']} ({latest['deltaWinPct']}%) | 積分 {dr_str} | 排名 {dk_str}",
        f"推算單日投打：單日 OPS {latest['impliedDayOps']:.3f} / 單日 ERA {latest['impliedDayEra']:.2f}",
        f"距離目標：世界級 I ({target_rating}+) 尚差 {max(0, rating_gap)} 分｜估計剩餘 ~{est_rem_games} 場",
        "",
        "【核心格有空星（零風險筆記補滿）】",
    ]
    for p in state["potentials"]["pitchers"]:
        if p.get("coreEmpty", 0) > 0:
            lines.append(f"  * [投手核心空 {p['coreEmpty']} 格] {p['name']}: {p.get('coreNote') or p['advice']}")
    for h in state["potentials"]["hitters"]:
        if h.get("coreEmpty", 0) > 0:
            lines.append(f"  * [打者核心空 {h['coreEmpty']} 格] {h['name']}: {h.get('coreNote') or h['advice']}")

    lines.append("")
    lines.append("【T0 重設順位（一般券）】")
    for q in state["queues"]["potentialResetT0"]:
        mark = "[完成]" if q.get("done") else f"#{q['rank']}"
        lines.append(f"  {mark} {q['player']} ({q['ticket']}): {q['goal']}")

    branches = [b for b in state.get("deckScore690", {}).get("keyBranches", []) if b.get("status") != "已最優"]
    if branches:
        lines.append("")
        lines.append("【690P 組合分數實機優化建議】")
        for b in branches:
            lines.append(f"  * [{b['status']}] {b['node']}：{b['recommended']}")

    return "\n".join(lines)


def sync_html_state(html_path: Path, state_path: Path = STATE_PATH) -> None:
    """Replace the embedded INITIAL_STATE JSON block inside cle_war_room.html."""
    state_text = state_path.read_text(encoding="utf-8").strip()
    html = html_path.read_text(encoding="utf-8")
    start_marker = "/*__CLE_STATE_START__*/"
    end_marker = "/*__CLE_STATE_END__*/"
    if start_marker not in html or end_marker not in html:
        raise ValueError("Markers not found in HTML file.")
    before = html.split(start_marker, 1)[0]
    after = html.split(end_marker, 1)[1]
    updated = f"{before}{start_marker}\nconst INITIAL_STATE = {state_text};\n{end_marker}{after}"
    html_path.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    if len(sys.argv) >= 2 and sys.argv[1] == "sync" and len(sys.argv) == 3:
        sync_html_state(Path(sys.argv[2]))
        print(f"Synced {STATE_PATH} -> {sys.argv[2]}")
    else:
        print(generate_summary(data))
