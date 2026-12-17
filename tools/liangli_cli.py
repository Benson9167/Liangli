#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
量力（Liangli）零 Token AI/飞书双向遥控 CLI
直接原子读写 data/liangli_state.json，网页端 2 秒内自动同步刷新。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import core  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def cmd_status(as_json: bool = False) -> int:
    payload = core.get_payload()
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    state = payload["state"]
    m = payload["metrics"]
    cat = m["cat"]
    print(
        f"【量力 · {m['today_date']} (第{m['semester_week']}周)】{cat['label']} | "
        f"今日可用 {m['daily_cap_minutes']}m ({m['daily_cap_minutes']/60:.1f}h) "
        f"= 总精力 {m['base_cap_minutes']}m − 上课折算 {m['course_active_bandwidth_minutes']}m"
    )
    if m["course_total_count"] > 0:
        print(
            f"  今日课表：{m['course_total_count']} 节（原 {m['course_active_minutes']}m → "
            f"按「{m['course_load_label']} {m['course_load_pct']}%」折算仅占 {m['course_active_bandwidth_minutes']}m"
            f"｜已翘 {m['course_skipped_count']} 节释放 +{m['course_skipped_bandwidth_minutes']}m）"
        )
        for c in state.get("today_courses") or []:
            cmark = "[🏃已翘]" if c.get("skipped") else "[📖上课]"
            bw = int(c.get("bandwidth_minutes") or 0)
            print(f"    {cmark} {c['id']} | {c['start']}-{c['end']} {c['title']} (原{c['minutes']}m → 占{bw}m)")
    print(
        f"  负载：已排 {m['planned_minutes']}m / {m['daily_cap_minutes']}m ({m['planned_pct']}%)"
        f" | 剩余未完成 {m['undone_minutes']}m ({m['active_pct']}%)"
        f" | 已拿下 {m['done_count']}/{m['today_count']} 项 ({m['done_minutes']}m)"
    )
    today_tasks = sorted(
        [t for t in state["tasks"] if t["pool"] == "today"],
        key=lambda x: (bool(x["done"]), not bool(x["urgent"]), int(x.get("order") or 0)),
    )
    print("  今日执行台：")
    if not today_tasks:
        print("    （空）")
    for t in today_tasks:
        mark = "[✓]" if t["done"] else "[ ]"
        who = f"({t['done_by']}已勾)" if t["done"] else ""
        urg = "🚨急事 " if t["urgent"] else ""
        print(f"    {mark} {t['id']} | {urg}{t['title']} | {t['minutes']}m | {t['category']} {who}".rstrip())
    backlog_count = m["backlog_count"]
    print(f"  待办蓄水池：{backlog_count} 项（共 {m['backlog_minutes']}m）")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="量力（Liangli）人机双向同步 CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_st = sub.add_parser("status", help="查看今日负载与任务")
    p_st.add_argument("--json", action="store_true")

    p_add = sub.add_parser("add", help="新增任务")
    p_add.add_argument("title", help="任务标题")
    p_add.add_argument("--min", type=int, default=30, dest="minutes", help="预计耗时（分钟）")
    p_add.add_argument("--cat", default="学习复习", dest="category", help="分类标签")
    p_add.add_argument("--pool", choices=["today", "backlog"], default="today")
    p_add.add_argument("--urgent", action="store_true", help="急事红牌插队（可破上限）")
    p_add.add_argument("--auto-backlog", action="store_true", help="今日满载时自动转蓄水池")
    p_add.add_argument("--actor", choices=["user", "ai"], default="ai")
    p_add.add_argument("--note", default="")

    p_done = sub.add_parser("done", help="打勾完成")
    p_done.add_argument("target", help="任务 ID 或标题关键词")
    p_done.add_argument("--actor", choices=["user", "ai"], default="ai")

    p_undone = sub.add_parser("undone", help="取消打勾")
    p_undone.add_argument("target", help="任务 ID 或标题关键词")
    p_undone.add_argument("--actor", choices=["user", "ai"], default="ai")

    p_move = sub.add_parser("move", help="在今日池与蓄水池间挪动")
    p_move.add_argument("target", help="任务 ID 或标题关键词")
    p_move.add_argument("--to", choices=["today", "backlog"], required=True)
    p_move.add_argument("--urgent", action="store_true", dest="force_urgent")
    p_move.add_argument("--actor", choices=["user", "ai"], default="ai")

    p_cap = sub.add_parser("cap", help="修改全天总精力预算（分钟，扣上课折算后为今日可用带宽）")
    p_cap.add_argument("minutes", type=int)
    p_cap.add_argument("--actor", choices=["user", "ai"], default="ai")

    p_fac = sub.add_parser("factor", help="修改上课精力折算系数（如 0.3 玩手机 / 0.5 半听半摸 / 0.8 认真）")
    p_fac.add_argument("value", type=float)
    p_fac.add_argument("--actor", choices=["user", "ai"], default="ai")

    p_roll = sub.add_parser("rollover", help="结账归档今日已完成，未完成退回蓄水池")
    p_roll.add_argument("--actor", choices=["user", "ai"], default="ai")

    p_skip = sub.add_parser("skip", help="翘掉今日某节课（自动省出对应时长并入带宽）")
    p_skip.add_argument("target", help="课程 ID 或名称关键词（如 心理 / 高数）")
    p_skip.add_argument("--actor", choices=["user", "ai"], default="ai")

    p_att = sub.add_parser("attend", help="取消翘课，恢复去上该节课")
    p_att.add_argument("target", help="课程 ID 或名称关键词")
    p_att.add_argument("--actor", choices=["user", "ai"], default="ai")

    args = ap.parse_args()
    if args.cmd == "status":
        return cmd_status(args.json)
    if args.cmd == "add":
        res = core.add_task(
            title=args.title,
            minutes=args.minutes,
            category=args.category,
            pool=args.pool,
            urgent=args.urgent,
            actor=args.actor,
            note=args.note,
            auto_backlog=args.auto_backlog,
        )
    elif args.cmd == "done":
        res = core.toggle_task(args.target, done=True, actor=args.actor)
    elif args.cmd == "undone":
        res = core.toggle_task(args.target, done=False, actor=args.actor)
    elif args.cmd == "move":
        res = core.move_task(args.target, to_pool=args.to, actor=args.actor, force_urgent=args.force_urgent)
    elif args.cmd == "cap":
        res = core.update_settings(daily_cap_minutes=args.minutes, actor=args.actor)
    elif args.cmd == "factor":
        res = core.update_settings(course_load_factor=args.value, actor=args.actor)
    elif args.cmd == "rollover":
        res = core.rollover_day(actor=args.actor)
    elif args.cmd == "skip":
        res = core.toggle_skip_course(args.target, skipped=True, actor=args.actor)
    elif args.cmd == "attend":
        res = core.toggle_skip_course(args.target, skipped=False, actor=args.actor)
    else:
        return 2

    out = {k: v for k, v in res.items() if k != "state"}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
