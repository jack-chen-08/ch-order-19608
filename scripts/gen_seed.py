#!/usr/bin/env python3
"""固定种子生成 Courtside 合成数据（venues / bookings / rules）。

用法：python3 scripts/gen_seed.py
输出：02_input/data/{venues.json,bookings.json,rules.json}
      并镜像到 02_starter/data/ 与 03_reference/data/。

种子固定为 20261228，重复运行逐字节一致；无真实姓名/公司/手机号/邮箱/凭证。
"""
import json
import pathlib
import random

PACK = pathlib.Path(__file__).resolve().parent.parent
SEED = 20261228
TOTAL = 40

VENUES = [
    {"id": "v1", "name": "滨河体育馆一号场", "zone": "东区", "capacity": 24},
    {"id": "v2", "name": "滨河体育馆二号场", "zone": "东区", "capacity": 24},
    {"id": "v3", "name": "梧桐街区球场", "zone": "西区", "capacity": 12},
    {"id": "v4", "name": "青枫社区馆", "zone": "西区", "capacity": 18},
    {"id": "v5", "name": "江畔运动中心 A 场", "zone": "南区", "capacity": 30},
    {"id": "v6", "name": "江畔运动中心 B 场", "zone": "北区", "capacity": 30},
]

RULES = {
    "timezone_offset": "+08:00",
    "open_hour": "08:00",
    "close_hour": "22:00",
    "slot_minutes": 30,
    "max_duration_minutes": 180,
    "cancel_window_minutes": 120,
    "page_size_default": 10,
    "page_size_max": 50,
}

DATES = ["2027-01-%02d" % d for d in range(5, 13)]
USERS = ["u_lin", "u_zhou", "u_qiao", "u_yan", "u_shen", "u_luo", "u_wei", "u_fang"]

# (venueId, date, start, end, user, status, note)
ANCHORS = [
    ("v1", "2027-01-05", "08:00", "09:00", "u_lin", "active", None),
    ("v2", "2027-01-05", "09:30", "10:30", "u_zhou", "active", None),
    ("v3", "2027-01-05", "11:00", "12:00", "u_qiao", "active", None),
    ("v4", "2027-01-05", "12:30", "13:30", "u_yan", "active", None),
    ("v5", "2027-01-06", "08:00", "09:00", "u_lin", "active", None),
    ("v1", "2027-01-06", "09:00", "10:00", "u_zhou", "active", "自带球拍"),
    ("v3", "2027-01-06", "14:00", "15:00", "u_yan", "cancelled", None),
    ("v6", "2027-01-06", "16:00", "17:00", "u_qiao", "active", None),
    ("v1", "2027-01-07", "19:00", "20:00", "u_lin", "active", None),
    ("v2", "2027-01-08", "10:00", "11:30", "u_zhou", "active", None),
    ("v4", "2027-01-09", "15:00", "16:00", "u_yan", "active", None),
    ("v5", "2027-01-12", "09:00", "10:00", "u_qiao", "active", None),
]


def minutes(hhmm):
    return int(hhmm[:2]) * 60 + int(hhmm[3:5])


def hhmm(total):
    return "%02d:%02d" % (total // 60, total % 60)


def overlaps(a_start, a_end, b_start, b_end):
    return a_start < b_end and b_start < a_end


def build():
    rng = random.Random(SEED)
    rows = []
    occupied = {}

    def add(venue, date, start, end, user, status, note):
        rows.append({
            "venueId": venue, "date": date, "start": start, "end": end,
            "user": user, "status": status, **({"note": note} if note else {}),
        })
        if status == "active":
            occupied.setdefault((venue, date), []).append((minutes(start), minutes(end), user))

    for venue, date, start, end, user, status, note in ANCHORS:
        add(venue, date, start, end, user, status, note)

    while len(rows) < TOTAL:
        venue = rng.choice(VENUES)["id"]
        date = rng.choice(DATES)
        start = rng.randrange(8 * 60, 21 * 60 + 30, 30)
        dur = rng.choice([30, 60, 60, 90, 120])
        end = start + dur
        if end > 22 * 60:
            continue
        user = rng.choice(USERS)
        status = "cancelled" if rng.random() < 0.15 else "active"
        same_slot = occupied.setdefault((venue, date), [])
        if status == "active":
            if any(o[2] == user and o[0] == start for o in same_slot):
                continue
            if any(overlaps(start, end, o[0], o[1]) for o in same_slot):
                continue
        add(venue, date, hhmm(start), hhmm(end), user, status, None)

    for i, row in enumerate(rows, start=1):
        row["id"] = "b%03d" % i
    ordered = [{"id": r["id"], "venueId": r["venueId"], "date": r["date"], "start": r["start"],
                "end": r["end"], "user": r["user"], "status": r["status"],
                **({"note": r["note"]} if "note" in r else {})} for r in rows]
    # 文件顺序打乱：真实工单流也不是按 (date, start, id) 有序落盘的
    rng.shuffle(ordered)
    return ordered


def write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main():
    bookings = build()
    targets = [PACK / "02_input" / "data", PACK / "02_starter" / "data", PACK / "03_reference" / "data"]
    for target in targets:
        write(target / "venues.json", VENUES)
        write(target / "bookings.json", bookings)
        write(target / "rules.json", RULES)
    active = sum(1 for b in bookings if b["status"] == "active")
    print("venues=%d bookings=%d active=%d cancelled=%d"
          % (len(VENUES), len(bookings), active, len(bookings) - active))


if __name__ == "__main__":
    main()
