#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
量力（Liangli）核心数据与规则引擎
- 唯一数据真相源：data/liangli_state.json（原子写入，并发安全）
- 每日带宽硬上限 + 满载熔断 + 急事红牌插队 + 挪位腾空 + 人机双向打勾同步
"""
from __future__ import annotations

import datetime as dt
import json
import os
import threading
import uuid
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

TZ_CN = dt.timezone(dt.timedelta(hours=8))
APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
STATE_PATH = DATA_DIR / "liangli_state.json"

_LOCK = threading.RLock()

DEFAULT_PRESETS = [
    {"id": "light", "label": "轻装日", "minutes": 270, "emoji": "🌿"},
    {"id": "normal", "label": "常规日", "minutes": 330, "emoji": "☀️"},
    {"id": "sprint", "label": "冲刺/周末", "minutes": 390, "emoji": "⚡"},
]

DEFAULT_COURSE_LOAD_FACTOR = 0.30
DEFAULT_COURSE_LOAD_MODES = [
    {
        "id": "chill",
        "label": "玩手机为主",
        "factor": 0.30,
        "emoji": "📱",
        "desc": "水课/划水为主，仅按 30% 折算耗电",
    },
    {
        "id": "normal",
        "label": "半听半摸",
        "factor": 0.50,
        "emoji": "🎧",
        "desc": "适度听讲，按 50% 折算耗电",
    },
    {
        "id": "hardcore",
        "label": "认真硬啃",
        "factor": 0.80,
        "emoji": "🧠",
        "desc": "高强度专业/高数课，按 80% 折算耗电",
    },
]

DEFAULT_CATEGORIES = [
    "学习复习",
    "个人项目",
    "内容创作",
    "日常事务",
    "外部协作",
    "运动健康",
    "其他",
]

# 示例学期第 1 周周一（可在 data/liangli_state.json 中自定义课表与开学周）
DEFAULT_SEMESTER_START = "2026-08-31"

DEFAULT_WEEKLY_SCHEDULE: list[dict[str, Any]] = [
    # 周一 (1)
    {
        "id": "c_mon_py",
        "weekday": 1,
        "start": "14:00",
        "end": "17:00",
        "minutes": 180,
        "title": "Python 程序设计",
        "location": "实验楼 B-305",
        "teacher": "",
        "weeks": list(range(2, 18)),
    },
    # 周二 (2) - 满课示例
    {
        "id": "c_tue_math",
        "weekday": 2,
        "start": "08:30",
        "end": "09:55",
        "minutes": 85,
        "title": "高等数学",
        "location": "教学楼 A-201",
        "teacher": "",
        "weeks": list(range(2, 18)),
    },
    {
        "id": "c_tue_ds",
        "weekday": 2,
        "start": "10:10",
        "end": "11:35",
        "minutes": 85,
        "title": "数据结构与算法",
        "location": "实验楼 B-204",
        "teacher": "",
        "weeks": list(range(2, 18)),
    },
    {
        "id": "c_tue_eng",
        "weekday": 2,
        "start": "14:00",
        "end": "15:25",
        "minutes": 85,
        "title": "大学英语",
        "location": "教学楼 A-308",
        "teacher": "",
        "weeks": list(range(2, 18)),
    },
    {
        "id": "c_tue_phy",
        "weekday": 2,
        "start": "15:40",
        "end": "17:00",
        "minutes": 80,
        "title": "大学物理",
        "location": "教学楼 C-102",
        "teacher": "",
        "weeks": list(range(2, 18)),
    },
    # 周三 (3)
    {
        "id": "c_wed_pe",
        "weekday": 3,
        "start": "10:10",
        "end": "11:35",
        "minutes": 85,
        "title": "体育选修",
        "location": "体育馆",
        "teacher": "",
        "weeks": list(range(2, 18)),
    },
    # 周四 (4)
    {
        "id": "c_thu_math",
        "weekday": 4,
        "start": "08:30",
        "end": "09:55",
        "minutes": 85,
        "title": "高等数学",
        "location": "教学楼 A-201",
        "teacher": "",
        "weeks": list(range(2, 18)),
    },
    {
        "id": "c_thu_eng",
        "weekday": 4,
        "start": "10:10",
        "end": "11:35",
        "minutes": 85,
        "title": "大学英语",
        "location": "教学楼 A-308",
        "teacher": "",
        "weeks": list(range(2, 18)),
    },
    {
        "id": "c_thu_psy",
        "weekday": 4,
        "start": "14:00",
        "end": "15:25",
        "minutes": 85,
        "title": "大学生心理健康教育",
        "location": "教学楼 A-105",
        "teacher": "",
        "weeks": list(range(2, 18)),
    },
    {
        "id": "c_thu_cs",
        "weekday": 4,
        "start": "15:40",
        "end": "17:00",
        "minutes": 80,
        "title": "计算机导论",
        "location": "实验楼 B-305",
        "teacher": "",
        "weeks": list(range(2, 18)),
    },
    # 周五 (5)
    {
        "id": "c_fri_career",
        "weekday": 5,
        "start": "08:30",
        "end": "09:55",
        "minutes": 85,
        "title": "职业生涯规划",
        "location": "教学楼 A-402",
        "teacher": "",
        "weeks": list(range(2, 10)),
    },
    {
        "id": "c_fri_eng",
        "weekday": 5,
        "start": "10:10",
        "end": "11:35",
        "minutes": 85,
        "title": "大学英语",
        "location": "教学楼 A-308",
        "teacher": "",
        "weeks": list(range(2, 18)),
    },
]


def _copy_default_schedule() -> list[dict[str, Any]]:
    return [dict(item, weeks=list(item["weeks"])) for item in DEFAULT_WEEKLY_SCHEDULE]


def calc_semester_week(date_str: str, semester_start: str = DEFAULT_SEMESTER_START) -> int:
    try:
        d = dt.date.fromisoformat(date_str)
        s = dt.date.fromisoformat(semester_start)
        delta = (d - s).days
        return (delta // 7) + 1 if delta >= 0 else 0
    except Exception:
        return 0


def build_courses_for_date(
    date_str: str,
    weekly_schedule: list[dict[str, Any]],
    semester_start: str = DEFAULT_SEMESTER_START,
) -> list[dict[str, Any]]:
    try:
        d = dt.date.fromisoformat(date_str)
    except Exception:
        d = now_cn().date()
    weekday = d.isoweekday()  # 1=周一 .. 7=周日
    week_no = calc_semester_week(d.isoformat(), semester_start)
    out: list[dict[str, Any]] = []
    for item in weekly_schedule:
        if int(item.get("weekday") or 0) != weekday:
            continue
        weeks = item.get("weeks")
        if weeks and week_no > 0 and week_no not in weeks:
            continue
        out.append(
            {
                "id": str(item.get("id") or f"c_{uuid.uuid4().hex[:6]}"),
                "title": str(item.get("title") or "未命名课程"),
                "start": str(item.get("start") or "08:30"),
                "end": str(item.get("end") or "09:55"),
                "minutes": max(15, min(360, int(item.get("minutes") or 85))),
                "location": str(item.get("location") or ""),
                "teacher": str(item.get("teacher") or ""),
                "skipped": False,
                "skipped_at": None,
                "custom": False,
                "load_factor": None,
            }
        )
    out.sort(key=lambda x: x.get("start", ""))
    return out


def _clamp_factor(val: Any, default: float = DEFAULT_COURSE_LOAD_FACTOR) -> float:
    try:
        f = float(val)
    except Exception:
        return default
    return round(max(0.0, min(1.0, f)), 2)


def calc_course_bandwidth(minutes: int, factor: float) -> int:
    """将原始上课分钟数按精力折算系数换算为实际带宽占用（5m 步长取整，轻耗电不虚胖）。"""
    mins = max(0, int(minutes or 0))
    f = _clamp_factor(factor)
    if mins <= 0 or f <= 0.0:
        return 0
    return max(5, int(round((mins * f) / 5.0)) * 5)


def describe_load_factor(factor: float) -> str:
    f = _clamp_factor(factor)
    for m in DEFAULT_COURSE_LOAD_MODES:
        if abs(float(m["factor"]) - f) < 0.03:
            return str(m["label"])
    if f <= 0.05:
        return "几乎不耗电"
    if f <= 0.38:
        return "玩手机轻耗电"
    if f <= 0.62:
        return "半听半摸"
    return "认真听讲"


def _sync_effective_cap(state: dict[str, Any]) -> None:
    """保持 daily_cap_minutes == max(60, 全天总精力 base_cap_minutes - 未翘课程折算带宽占用)。"""
    base = max(90, min(720, int(state.get("base_cap_minutes") or 330)))
    state["base_cap_minutes"] = base
    global_factor = _clamp_factor(state.get("course_load_factor", DEFAULT_COURSE_LOAD_FACTOR))
    state["course_load_factor"] = global_factor

    active_bw = 0
    for c in state.get("today_courses") or []:
        c_factor = (
            _clamp_factor(c["load_factor"], global_factor)
            if c.get("load_factor") is not None
            else global_factor
        )
        bw = calc_course_bandwidth(int(c.get("minutes") or 0), c_factor)
        c["effective_load_factor"] = c_factor
        c["bandwidth_minutes"] = bw
        if not c.get("skipped"):
            active_bw += bw

    state["daily_cap_minutes"] = max(60, base - active_bw)


def now_cn() -> dt.datetime:
    return dt.datetime.now(TZ_CN)


def now_iso() -> str:
    return now_cn().isoformat(timespec="seconds")


def today_str() -> str:
    return now_cn().date().isoformat()


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    with NamedTemporaryFile(
        "w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
    ) as fh:
        tmp = Path(fh.name)
        fh.write(text)
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def _append_log(state: dict[str, Any], actor: str, action: str, summary: str) -> None:
    log = state.setdefault("activity_log", [])
    log.insert(
        0,
        {
            "at": now_iso(),
            "actor": actor,
            "action": action,
            "summary": summary,
        },
    )
    if len(log) > 60:
        del log[60:]


def _default_state() -> dict[str, Any]:
    td = today_str()
    sched = _copy_default_schedule()
    courses = build_courses_for_date(td, sched, DEFAULT_SEMESTER_START)
    state = {
        "version": 3,
        "app_name": "量力",
        "today_date": td,
        "base_cap_minutes": 330,
        "daily_cap_minutes": 330,
        "course_load_factor": DEFAULT_COURSE_LOAD_FACTOR,
        "course_load_modes": [dict(m) for m in DEFAULT_COURSE_LOAD_MODES],
        "theme": "warm",
        "presets": [dict(p) for p in DEFAULT_PRESETS],
        "categories": list(DEFAULT_CATEGORIES),
        "semester_start": DEFAULT_SEMESTER_START,
        "weekly_schedule": sched,
        "today_courses_date": td,
        "today_courses": courses,
        "tasks": [],
        "history": [],
        "activity_log": [],
        "updated_at": now_iso(),
    }
    _sync_effective_cap(state)
    return state


def load_state() -> dict[str, Any]:
    with _LOCK:
        if not STATE_PATH.is_file():
            state = _default_state()
            _atomic_write_json(STATE_PATH, state)
            return state
        try:
            raw = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("invalid root")
        except Exception:
            raw = _default_state()
        migrated = False
        old_ver = int(raw.get("version") or 1)
        if old_ver < 3:
            raw["version"] = 3
            raw["course_load_factor"] = _clamp_factor(
                raw.get("course_load_factor", DEFAULT_COURSE_LOAD_FACTOR)
            )
            raw["course_load_modes"] = [dict(m) for m in DEFAULT_COURSE_LOAD_MODES]
            # 平滑迁移旧版纯任务上限(120/240/300)到新版全天总精力预算(270/330/390)
            old_base = int(raw.get("base_cap_minutes") or raw.get("daily_cap_minutes") or 240)
            if old_base <= 150:
                raw["base_cap_minutes"] = 270
            elif old_base <= 255:
                raw["base_cap_minutes"] = 330
            elif old_base <= 315:
                raw["base_cap_minutes"] = 390
            else:
                raw["base_cap_minutes"] = min(720, old_base + 90)
            raw["presets"] = [dict(p) for p in DEFAULT_PRESETS]
            migrated = True

        raw.setdefault("app_name", "量力")
        raw.setdefault("today_date", today_str())
        if "base_cap_minutes" not in raw:
            raw["base_cap_minutes"] = 330
            migrated = True
        raw.setdefault("daily_cap_minutes", raw["base_cap_minutes"])
        if "course_load_factor" not in raw:
            raw["course_load_factor"] = DEFAULT_COURSE_LOAD_FACTOR
            migrated = True
        if "course_load_modes" not in raw or not isinstance(raw["course_load_modes"], list):
            raw["course_load_modes"] = [dict(m) for m in DEFAULT_COURSE_LOAD_MODES]
            migrated = True
        raw.setdefault("theme", "warm")
        raw.setdefault("presets", [dict(p) for p in DEFAULT_PRESETS])
        raw.setdefault("categories", list(DEFAULT_CATEGORIES))
        if "semester_start" not in raw:
            raw["semester_start"] = DEFAULT_SEMESTER_START
            migrated = True
        if "weekly_schedule" not in raw or not isinstance(raw["weekly_schedule"], list):
            raw["weekly_schedule"] = _copy_default_schedule()
            migrated = True

        # 若从未生成今日课表或已切到新日期，按当天日期自动载入对应周次的课表
        td = raw.get("today_date") or today_str()
        if raw.get("today_courses_date") != td or not isinstance(raw.get("today_courses"), list):
            raw["today_courses"] = build_courses_for_date(
                td, raw["weekly_schedule"], raw.get("semester_start") or DEFAULT_SEMESTER_START
            )
            raw["today_courses_date"] = td
            migrated = True

        raw.setdefault("tasks", [])
        raw.setdefault("history", [])
        raw.setdefault("activity_log", [])
        raw.setdefault("updated_at", now_iso())
        _sync_effective_cap(raw)
        if migrated:
            _atomic_write_json(STATE_PATH, raw)
        return raw


def save_state(state: dict[str, Any]) -> dict[str, Any]:
    with _LOCK:
        _sync_effective_cap(state)
        state["updated_at"] = now_iso()
        _atomic_write_json(STATE_PATH, state)
        return state


def compute_metrics(state: dict[str, Any]) -> dict[str, Any]:
    _sync_effective_cap(state)
    courses = state.get("today_courses") or []
    global_factor = _clamp_factor(state.get("course_load_factor", DEFAULT_COURSE_LOAD_FACTOR))
    course_total_count = len(courses)
    course_skipped_list = [c for c in courses if c.get("skipped")]
    course_active_list = [c for c in courses if not c.get("skipped")]
    course_skipped_count = len(course_skipped_list)
    course_total_minutes = sum(int(c.get("minutes") or 0) for c in courses)
    course_skipped_minutes = sum(int(c.get("minutes") or 0) for c in course_skipped_list)
    course_active_minutes = max(0, course_total_minutes - course_skipped_minutes)

    course_total_bw = sum(int(c.get("bandwidth_minutes") or 0) for c in courses)
    course_active_bw = sum(int(c.get("bandwidth_minutes") or 0) for c in course_active_list)
    course_skipped_bw = sum(int(c.get("bandwidth_minutes") or 0) for c in course_skipped_list)
    course_saved_by_discount = max(0, course_active_minutes - course_active_bw)

    base_cap = max(90, int(state.get("base_cap_minutes") or 330))
    cap = max(60, base_cap - course_active_bw)

    td = state.get("today_date") or today_str()
    semester_week = calc_semester_week(td, state.get("semester_start") or DEFAULT_SEMESTER_START)

    tasks = state.get("tasks") or []
    today_tasks = [t for t in tasks if t.get("pool") == "today"]
    backlog_tasks = [t for t in tasks if t.get("pool") != "today"]

    planned_minutes = sum(int(t.get("minutes") or 0) for t in today_tasks)
    done_tasks = [t for t in today_tasks if t.get("done")]
    undone_tasks = [t for t in today_tasks if not t.get("done")]
    urgent_undone = [t for t in undone_tasks if t.get("urgent")]

    done_minutes = sum(int(t.get("minutes") or 0) for t in done_tasks)
    undone_minutes = sum(int(t.get("minutes") or 0) for t in undone_tasks)
    ai_done_count = sum(1 for t in done_tasks if t.get("done_by") == "ai")
    user_done_count = sum(1 for t in done_tasks if t.get("done_by") == "user")

    planned_pct = round((planned_minutes / cap) * 100, 1) if cap else 0.0
    active_pct = round((undone_minutes / cap) * 100, 1) if cap else 0.0
    done_pct = (
        round((done_minutes / planned_minutes) * 100, 1)
        if planned_minutes > 0
        else 0.0
    )
    remaining_cap_minutes = cap - planned_minutes
    is_full = planned_minutes >= cap
    is_overloaded = planned_minutes > cap

    # 小猫 7 档状态机
    if urgent_undone:
        cat_state = "firefight"
        cat_label = "红灯炸毛救火猫"
        cat_mood = f"有 {len(urgent_undone)} 条急事红牌在亮灯，先把火灭了，别再硬接闲活！"
    elif today_tasks and not undone_tasks:
        cat_state = "boss"
        cat_label = "墨镜收工大佬猫"
        cat_mood = f"今日 {len(done_tasks)} 项 / {done_minutes/60:.1f}h 全部拿下！太牛逼了，直接收工！"
    elif not today_tasks:
        cat_state = "chill"
        cat_label = "躺平晒太阳猫"
        cat_mood = f"今日带宽空空如也，还有 {cap/60:.1f}h 精力，从右侧挑几件最值钱的排进来吧~"
    elif active_pct >= 100:
        cat_state = "melted"
        cat_label = "摊成猫饼拒接猫"
        cat_mood = "未完成负载拉爆 100% 啦！今日熔断锁死，新活请自觉去蓄水池排队~"
    elif active_pct >= 75:
        cat_state = "tired"
        cat_label = "叼咖啡黑眼圈猫"
        cat_mood = f"剩余 {undone_minutes} 分钟硬仗，先啃完最顺手的一条打勾回血！"
    elif active_pct >= 45:
        cat_state = "working"
        cat_label = "认真冒小汗猫"
        cat_mood = f"火力全开推进中，还剩 {len(undone_tasks)} 项（{undone_minutes}m），每勾一条都能回血！"
    else:
        cat_state = "focus"
        cat_label = "戴耳机开干猫"
        if is_full:
            cat_mood = f"今日额度已排满，但只剩最后 {undone_minutes} 分钟收尾，冲完直接变大佬猫！"
        else:
            cat_mood = f"节奏非常舒服，今日已拿下 {len(done_tasks)} 项，还剩 {max(0, remaining_cap_minutes)} 分钟余量。"

    # 推荐可挪回蓄水池腾位的「最不急今日未完成任务」
    bump_candidates = [
        {
            "id": t["id"],
            "title": t["title"],
            "minutes": int(t.get("minutes") or 0),
            "category": t.get("category") or "其他",
        }
        for t in sorted(
            [x for x in undone_tasks if not x.get("urgent")],
            key=lambda x: (-int(x.get("order") or 0), -int(x.get("minutes") or 0)),
        )
    ]

    return {
        "today_date": td,
        "semester_week": semester_week,
        "base_cap_minutes": base_cap,
        "daily_cap_minutes": cap,
        "course_load_factor": global_factor,
        "course_load_pct": int(round(global_factor * 100)),
        "course_load_label": describe_load_factor(global_factor),
        "course_total_count": course_total_count,
        "course_skipped_count": course_skipped_count,
        "course_active_count": course_total_count - course_skipped_count,
        "course_total_minutes": course_total_minutes,
        "course_active_minutes": course_active_minutes,
        "course_skipped_minutes": course_skipped_minutes,
        "course_total_bandwidth_minutes": course_total_bw,
        "course_active_bandwidth_minutes": course_active_bw,
        "course_skipped_bandwidth_minutes": course_skipped_bw,
        "course_saved_by_discount_minutes": course_saved_by_discount,
        "planned_minutes": planned_minutes,
        "done_minutes": done_minutes,
        "undone_minutes": undone_minutes,
        "remaining_cap_minutes": remaining_cap_minutes,
        "planned_pct": planned_pct,
        "active_pct": active_pct,
        "done_pct": done_pct,
        "today_count": len(today_tasks),
        "done_count": len(done_tasks),
        "undone_count": len(undone_tasks),
        "urgent_undone_count": len(urgent_undone),
        "backlog_count": len(backlog_tasks),
        "backlog_minutes": sum(int(t.get("minutes") or 0) for t in backlog_tasks),
        "ai_done_count": ai_done_count,
        "user_done_count": user_done_count,
        "is_full": is_full,
        "is_overloaded": is_overloaded,
        "cat": {
            "state": cat_state,
            "label": cat_label,
            "mood": cat_mood,
        },
        "bump_candidates": bump_candidates[:4],
    }


def get_payload() -> dict[str, Any]:
    state = load_state()
    return {
        "ok": True,
        "state": state,
        "metrics": compute_metrics(state),
    }


def _next_order(state: dict[str, Any], pool: str) -> int:
    orders = [int(t.get("order") or 0) for t in state.get("tasks") or [] if t.get("pool") == pool]
    return (max(orders) + 1) if orders else 1


def add_task(
    title: str,
    minutes: int = 30,
    category: str = "学习复习",
    pool: str = "today",
    urgent: bool = False,
    actor: str = "user",
    note: str = "",
    auto_backlog: bool = False,
) -> dict[str, Any]:
    with _LOCK:
        title = (title or "").strip()
        if not title:
            return {"ok": False, "code": "EMPTY_TITLE", "error": "任务名称不能为空"}
        minutes = max(5, min(600, int(minutes or 30)))
        pool = "today" if pool == "today" else "backlog"
        urgent = bool(urgent)
        actor = "ai" if actor == "ai" else "user"

        state = load_state()
        metrics = compute_metrics(state)
        cap = metrics["daily_cap_minutes"]
        planned = metrics["planned_minutes"]

        # 每日带宽硬上限 + 满载熔断校验（非急事不允许挤爆今日池）
        routed_to_backlog = False
        if pool == "today" and not urgent and (planned + minutes > cap):
            if auto_backlog:
                pool = "backlog"
                routed_to_backlog = True
            else:
                return {
                    "ok": False,
                    "code": "CAPACITY_FULL",
                    "error": f"今日带宽已满（已排 {planned}m / 上限 {cap}m，余量 {max(0, cap - planned)}m 装不下 {minutes}m 任务），已触发防堆爆熔断！",
                    "metrics": metrics,
                }

        task = {
            "id": f"t_{uuid.uuid4().hex[:8]}",
            "title": title,
            "minutes": minutes,
            "category": (category or "其他").strip(),
            "pool": pool,
            "urgent": urgent,
            "done": False,
            "done_by": None,
            "done_at": None,
            "created_by": actor,
            "created_at": now_iso(),
            "note": (note or "").strip(),
            "order": _next_order(state, pool),
        }
        if category and category not in state["categories"]:
            state["categories"].append(category)

        # 急事置顶到今日最前
        if pool == "today" and urgent:
            for existing in state["tasks"]:
                if existing.get("pool") == "today":
                    existing["order"] = int(existing.get("order") or 0) + 1
            task["order"] = 1

        state["tasks"].append(task)
        actor_label = "AI" if actor == "ai" else "我"
        if urgent and pool == "today":
            _append_log(state, actor, "urgent_add", f"{actor_label} 红牌急事插队「{title}」({minutes}m)")
        elif routed_to_backlog:
            _append_log(state, actor, "auto_backlog", f"今日已满，{actor_label} 自动转入蓄水池「{title}」({minutes}m)")
        else:
            pool_cn = "今日池" if pool == "today" else "蓄水池"
            _append_log(state, actor, "add", f"{actor_label} 新增至{pool_cn}「{title}」({minutes}m)")

        save_state(state)
        new_metrics = compute_metrics(state)
        return {
            "ok": True,
            "task": task,
            "routed_to_backlog": routed_to_backlog,
            "need_bump_prompt": bool(urgent and pool == "today" and new_metrics["is_overloaded"] and new_metrics["bump_candidates"]),
            "state": state,
            "metrics": new_metrics,
        }


def find_task(state: dict[str, Any], id_or_kw: str) -> dict[str, Any] | None:
    key = (id_or_kw or "").strip()
    if not key:
        return None
    for t in state.get("tasks") or []:
        if t.get("id") == key:
            return t
    low = key.lower()
    for t in state.get("tasks") or []:
        if low in (t.get("title") or "").lower():
            return t
    return None


def toggle_task(
    id_or_kw: str,
    done: bool | None = None,
    actor: str = "user",
) -> dict[str, Any]:
    with _LOCK:
        state = load_state()
        task = find_task(state, id_or_kw)
        if not task:
            return {"ok": False, "code": "NOT_FOUND", "error": f"找不到任务：{id_or_kw}"}
        actor = "ai" if actor == "ai" else "user"
        new_done = (not bool(task.get("done"))) if done is None else bool(done)
        task["done"] = new_done
        if new_done:
            task["done_by"] = actor
            task["done_at"] = now_iso()
            actor_label = "AI" if actor == "ai" else "我"
            _append_log(state, actor, "done", f"{actor_label} 打勾完成「{task['title']}」(+{task['minutes']}m)")
        else:
            task["done_by"] = None
            task["done_at"] = None
            actor_label = "AI" if actor == "ai" else "我"
            _append_log(state, actor, "undone", f"{actor_label} 恢复待办「{task['title']}」")
        save_state(state)
        return {
            "ok": True,
            "task": task,
            "state": state,
            "metrics": compute_metrics(state),
        }


def move_task(
    id_or_kw: str,
    to_pool: str,
    actor: str = "user",
    force_urgent: bool = False,
) -> dict[str, Any]:
    with _LOCK:
        state = load_state()
        task = find_task(state, id_or_kw)
        if not task:
            return {"ok": False, "code": "NOT_FOUND", "error": f"找不到任务：{id_or_kw}"}
        to_pool = "today" if to_pool == "today" else "backlog"
        actor = "ai" if actor == "ai" else "user"
        if task.get("pool") == to_pool:
            return {"ok": True, "task": task, "state": state, "metrics": compute_metrics(state)}

        if force_urgent:
            task["urgent"] = True

        if to_pool == "today" and not task.get("urgent"):
            metrics = compute_metrics(state)
            cap = metrics["daily_cap_minutes"]
            planned = metrics["planned_minutes"]
            mins = int(task.get("minutes") or 0)
            if planned + mins > cap:
                return {
                    "ok": False,
                    "code": "CAPACITY_FULL",
                    "error": f"排进今天会超载（当前 {planned}m + 本项 {mins}m > 上限 {cap}m），熔断器已拦下！可先挪走今天一条，或勾选「急事红牌」。",
                    "metrics": metrics,
                }

        task["pool"] = to_pool
        if to_pool == "today" and task.get("urgent"):
            for existing in state["tasks"]:
                if existing.get("pool") == "today" and existing["id"] != task["id"]:
                    existing["order"] = int(existing.get("order") or 0) + 1
            task["order"] = 1
        else:
            task["order"] = _next_order(state, to_pool)

        actor_label = "AI" if actor == "ai" else "我"
        if to_pool == "today":
            _append_log(state, actor, "move_today", f"{actor_label} 排进今天「{task['title']}」({task['minutes']}m)")
        else:
            _append_log(state, actor, "move_backlog", f"{actor_label} 挪回蓄水池「{task['title']}」腾出 {task['minutes']}m")

        save_state(state)
        new_metrics = compute_metrics(state)
        return {
            "ok": True,
            "task": task,
            "need_bump_prompt": bool(
                to_pool == "today"
                and task.get("urgent")
                and new_metrics["is_overloaded"]
                and new_metrics["bump_candidates"]
            ),
            "state": state,
            "metrics": new_metrics,
        }


def edit_task(
    id_or_kw: str,
    *,
    title: str | None = None,
    minutes: int | None = None,
    category: str | None = None,
    urgent: bool | None = None,
    note: str | None = None,
    actor: str = "user",
) -> dict[str, Any]:
    with _LOCK:
        state = load_state()
        task = find_task(state, id_or_kw)
        if not task:
            return {"ok": False, "code": "NOT_FOUND", "error": f"找不到任务：{id_or_kw}"}

        new_urgent = task["urgent"] if urgent is None else bool(urgent)
        new_minutes = task["minutes"] if minutes is None else max(5, min(600, int(minutes)))

        # 若在今日池调大耗时且非急事，仍受硬上限熔断保护
        if task.get("pool") == "today" and not new_urgent and new_minutes > int(task.get("minutes") or 0):
            metrics = compute_metrics(state)
            delta = new_minutes - int(task.get("minutes") or 0)
            if metrics["planned_minutes"] + delta > metrics["daily_cap_minutes"]:
                return {
                    "ok": False,
                    "code": "CAPACITY_FULL",
                    "error": f"调大耗时后将超出今日上限（{metrics['planned_minutes'] + delta}m > {metrics['daily_cap_minutes']}m），已拦下！",
                    "metrics": metrics,
                }

        if title is not None and title.strip():
            task["title"] = title.strip()
        task["minutes"] = new_minutes
        if category is not None and category.strip():
            task["category"] = category.strip()
            if task["category"] not in state["categories"]:
                state["categories"].append(task["category"])
        task["urgent"] = new_urgent
        if note is not None:
            task["note"] = note.strip()

        actor_label = "AI" if actor == "ai" else "我"
        _append_log(state, actor, "edit", f"{actor_label} 更新「{task['title']}」({task['minutes']}m)")
        save_state(state)
        return {"ok": True, "task": task, "state": state, "metrics": compute_metrics(state)}


def delete_task(id_or_kw: str, actor: str = "user") -> dict[str, Any]:
    with _LOCK:
        state = load_state()
        task = find_task(state, id_or_kw)
        if not task:
            return {"ok": False, "code": "NOT_FOUND", "error": f"找不到任务：{id_or_kw}"}
        state["tasks"] = [t for t in state["tasks"] if t["id"] != task["id"]]
        actor_label = "AI" if actor == "ai" else "我"
        _append_log(state, actor, "delete", f"{actor_label} 删除「{task['title']}」")
        save_state(state)
        return {"ok": True, "deleted": task, "state": state, "metrics": compute_metrics(state)}


def update_settings(
    *,
    daily_cap_minutes: int | None = None,
    course_load_factor: float | None = None,
    theme: str | None = None,
    actor: str = "user",
) -> dict[str, Any]:
    with _LOCK:
        state = load_state()
        if daily_cap_minutes is not None:
            base_cap = max(90, min(720, int(daily_cap_minutes)))
            state["base_cap_minutes"] = base_cap
            _sync_effective_cap(state)
            eff = state["daily_cap_minutes"]
            active_bw = sum(
                int(c.get("bandwidth_minutes") or 0)
                for c in (state.get("today_courses") or [])
                if not c.get("skipped")
            )
            sub_txt = f"（扣上课折算 {active_bw}m → 今日可用 {eff}m）" if active_bw > 0 else f"（今日可用 {eff}m）"
            _append_log(state, actor, "cap", f"调整全天总精力预算为 {base_cap}m{sub_txt}")
        if course_load_factor is not None:
            f = _clamp_factor(course_load_factor)
            state["course_load_factor"] = f
            # 切换全局模式时，同步清除单课自定义覆盖，让界面反馈干脆利落
            for c in state.get("today_courses") or []:
                c["load_factor"] = None
            _sync_effective_cap(state)
            active_bw = sum(
                int(c.get("bandwidth_minutes") or 0)
                for c in (state.get("today_courses") or [])
                if not c.get("skipped")
            )
            lbl = describe_load_factor(f)
            _append_log(
                state,
                actor,
                "course_factor",
                f"上课耗电切为「{lbl} {int(round(f * 100))}%」（上课仅占 {active_bw}m → 今日可用 {state['daily_cap_minutes']}m）",
            )
        if theme in ("warm", "dark"):
            state["theme"] = theme
        save_state(state)
        return {"ok": True, "state": state, "metrics": compute_metrics(state)}


def set_course_load_factor(
    id_or_kw: str,
    factor: float | None = None,
    actor: str = "user",
) -> dict[str, Any]:
    """单独调节某节课的耗电系数（传 None 恢复跟随全局）。"""
    with _LOCK:
        state = load_state()
        course = find_course(state, id_or_kw)
        if not course:
            return {"ok": False, "code": "NOT_FOUND", "error": f"今天课表里找不到课程：{id_or_kw}"}
        course["load_factor"] = None if factor is None else _clamp_factor(factor)
        _sync_effective_cap(state)
        bw = int(course.get("bandwidth_minutes") or 0)
        eff_f = float(course.get("effective_load_factor") or state.get("course_load_factor", DEFAULT_COURSE_LOAD_FACTOR))
        actor_label = "AI" if actor == "ai" else "我"
        _append_log(
            state,
            actor,
            "course_factor",
            f"{actor_label} 将「{course['title']}」耗电设为 {int(round(eff_f * 100))}%（占 {bw}m）",
        )
        save_state(state)
        return {"ok": True, "course": course, "state": state, "metrics": compute_metrics(state)}


def find_course(state: dict[str, Any], id_or_kw: str) -> dict[str, Any] | None:
    key = (id_or_kw or "").strip()
    if not key:
        return None
    for c in state.get("today_courses") or []:
        if c.get("id") == key:
            return c
    low = key.lower()
    for c in state.get("today_courses") or []:
        if low in (c.get("title") or "").lower():
            return c
    return None


def toggle_skip_course(
    id_or_kw: str,
    skipped: bool | None = None,
    actor: str = "user",
) -> dict[str, Any]:
    """一键翘课 / 取消翘课：翘课后把这节课的时间从上课占用里省掉，自动加进今日可用带宽。"""
    with _LOCK:
        state = load_state()
        course = find_course(state, id_or_kw)
        if not course:
            return {"ok": False, "code": "NOT_FOUND", "error": f"今天课表里找不到课程：{id_or_kw}"}
        actor = "ai" if actor == "ai" else "user"
        new_skip = (not bool(course.get("skipped"))) if skipped is None else bool(skipped)
        course["skipped"] = new_skip
        course["skipped_at"] = now_iso() if new_skip else None
        _sync_effective_cap(state)
        mins = int(course.get("minutes") or 0)
        bw = int(course.get("bandwidth_minutes") or 0)
        actor_label = "AI" if actor == "ai" else "我"
        if new_skip:
            _append_log(
                state,
                actor,
                "skip_course",
                f"{actor_label} 翘掉「{course['title']}」({course['start']}–{course['end']})，释放折算带宽 +{bw}m（原课长 {mins}m）",
            )
        else:
            _append_log(
                state,
                actor,
                "attend_course",
                f"{actor_label} 恢复去上「{course['title']}」，扣回折算占用 {bw}m（原课长 {mins}m）",
            )
        save_state(state)
        return {
            "ok": True,
            "course": course,
            "state": state,
            "metrics": compute_metrics(state),
        }


def add_today_course(
    title: str,
    minutes: int = 85,
    start: str = "14:00",
    end: str = "15:25",
    location: str = "",
    teacher: str = "",
    actor: str = "user",
) -> dict[str, Any]:
    with _LOCK:
        title = (title or "").strip()
        if not title:
            return {"ok": False, "code": "EMPTY_TITLE", "error": "课程名称不能为空"}
        mins = max(15, min(360, int(minutes or 85)))
        actor = "ai" if actor == "ai" else "user"
        state = load_state()
        course = {
            "id": f"c_tmp_{uuid.uuid4().hex[:6]}",
            "title": title,
            "start": (start or "14:00").strip(),
            "end": (end or "15:25").strip(),
            "minutes": mins,
            "location": (location or "临时加课").strip(),
            "teacher": (teacher or "").strip(),
            "skipped": False,
            "skipped_at": None,
            "custom": True,
            "load_factor": None,
        }
        courses = state.setdefault("today_courses", [])
        courses.append(course)
        courses.sort(key=lambda x: x.get("start", ""))
        actor_label = "AI" if actor == "ai" else "我"
        _append_log(state, actor, "add_course", f"{actor_label} 临时加课「{title}」({mins}m)")
        save_state(state)
        return {"ok": True, "course": course, "state": state, "metrics": compute_metrics(state)}


def delete_today_course(id_or_kw: str, actor: str = "user") -> dict[str, Any]:
    with _LOCK:
        state = load_state()
        course = find_course(state, id_or_kw)
        if not course:
            return {"ok": False, "code": "NOT_FOUND", "error": f"找不到课程：{id_or_kw}"}
        state["today_courses"] = [c for c in (state.get("today_courses") or []) if c["id"] != course["id"]]
        actor_label = "AI" if actor == "ai" else "我"
        _append_log(state, actor, "delete_course", f"{actor_label} 移除了今日课程「{course['title']}」")
        save_state(state)
        return {"ok": True, "deleted": course, "state": state, "metrics": compute_metrics(state)}


def rollover_day(actor: str = "user") -> dict[str, Any]:
    """归档今日已完成项到 history，未完成项自动安全退回蓄水池，按新日期刷新今日课表！"""
    with _LOCK:
        state = load_state()
        metrics = compute_metrics(state)
        done_tasks = [t for t in state["tasks"] if t.get("pool") == "today" and t.get("done")]
        undone_today = [t for t in state["tasks"] if t.get("pool") == "today" and not t.get("done")]
        skipped_courses = [c for c in (state.get("today_courses") or []) if c.get("skipped")]

        if done_tasks or skipped_courses:
            state["history"].insert(
                0,
                {
                    "date": state.get("today_date") or today_str(),
                    "cap_minutes": metrics["daily_cap_minutes"],
                    "base_cap_minutes": metrics["base_cap_minutes"],
                    "saved_course_minutes": metrics["course_skipped_minutes"],
                    "saved_course_bandwidth_minutes": metrics["course_skipped_bandwidth_minutes"],
                    "course_load_factor": metrics["course_load_factor"],
                    "skipped_courses": [c["title"] for c in skipped_courses],
                    "done_count": len(done_tasks),
                    "done_minutes": sum(int(t.get("minutes") or 0) for t in done_tasks),
                    "items": [
                        {
                            "title": t["title"],
                            "minutes": t["minutes"],
                            "category": t.get("category", ""),
                            "done_by": t.get("done_by", "user"),
                        }
                        for t in done_tasks
                    ],
                },
            )
            state["history"] = state["history"][:30]

        kept: list[dict[str, Any]] = []
        next_ord = _next_order(state, "backlog")
        for t in state["tasks"]:
            if t.get("pool") == "today" and t.get("done"):
                continue
            if t.get("pool") == "today":
                t["pool"] = "backlog"
                t["urgent"] = False
                t["order"] = next_ord
                next_ord += 1
            kept.append(t)

        new_td = today_str()
        state["tasks"] = kept
        state["today_date"] = new_td
        state["today_courses_date"] = new_td
        state["today_courses"] = build_courses_for_date(
            new_td,
            state.get("weekly_schedule") or _copy_default_schedule(),
            state.get("semester_start") or DEFAULT_SEMESTER_START,
        )
        _append_log(
            state,
            actor,
            "rollover",
            f"收工结账：归档 {len(done_tasks)} 项（{metrics['done_minutes']}m），{len(undone_today)} 项未完成安全退回蓄水池，课表已刷新",
        )
        save_state(state)
        return {"ok": True, "state": state, "metrics": compute_metrics(state)}
