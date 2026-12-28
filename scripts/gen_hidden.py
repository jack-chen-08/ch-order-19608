#!/usr/bin/env python3
"""生成 verifier/hidden/expected_conflicts.json —— 判分器的答案键（隐藏夹具）。

数据真源：02_input/data/{venues,bookings,rules}.json（种子 20261228）。
答案键由独立脚本重算（不使用候选代码，也不使用 oracle.py），
oracle.py 在初始化时会逐项与它比对，任何不一致都会让判分器直接报错。
"""
import json
import pathlib
from datetime import datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "02_input" / "data"
OUT = ROOT / "04_verifier" / "hidden" / "expected_conflicts.json"
NOW = "2027-01-05T09:00:00+08:00"


def parse_hm(value):
    return int(value[:2]) * 60 + int(value[3:])


def overlap(a_start, a_end, b_start, b_end):
    return a_start < b_end and b_start < a_end


def tz(offset):
    sign = 1 if offset[0] == "+" else -1
    return timezone(sign * timedelta(hours=int(offset[1:3]), minutes=int(offset[4:6])))


def main():
    venues = json.loads((DATA / "venues.json").read_text(encoding="utf-8"))
    bookings = json.loads((DATA / "bookings.json").read_text(encoding="utf-8"))
    rules = json.loads((DATA / "rules.json").read_text(encoding="utf-8"))

    def sort_key(row):
        return (row["date"], parse_hm(row["start"]), row["id"])

    ordered = sorted(bookings, key=sort_key)

    def slice_ids(page, page_size, venue=None, date=None, status=None):
        rows = [r for r in ordered
                if (not venue or r["venueId"] == venue)
                and (not date or r["date"] == date)
                and (not status or r["status"] == status)]
        size = max(1, min(page_size, int(rules["page_size_max"])))
        begin = (page - 1) * size
        return {
            "page": page,
            "pageSize": page_size,
            "effPageSize": size,
            "venue": venue,
            "date": date,
            "status": status,
            "total": len(rows),
            "ids": [r["id"] for r in rows[begin:begin + size]],
        }

    page_slices = {
        "p1_size10": slice_ids(1, 10),
        "p2_size10": slice_ids(2, 10),
        "p4_size10": slice_ids(4, 10),
        "p2_size3": slice_ids(2, 3),
        "p1_size3": slice_ids(1, 3),
        "venue_v1_size5": slice_ids(1, 5, venue="v1"),
        "date_0105_size10": slice_ids(1, 10, date="2027-01-05"),
        "cancelled_size10": slice_ids(1, 10, status="cancelled"),
        "clamp_size200": slice_ids(1, 200),
    }

    tzinfo = tz(rules["timezone_offset"])
    now = datetime.fromisoformat(NOW)

    def can_cancel(row):
        start = datetime.fromisoformat("%sT%s:00%s" % (row["date"], row["start"], rules["timezone_offset"]))
        return now <= start - timedelta(minutes=int(rules["cancel_window_minutes"]))

    cancel_ids = ["b001", "b002", "b003", "b004", "b005", "b006", "b030"]
    by_id = {r["id"]: r for r in bookings}
    cancel_cases = []
    for bid in cancel_ids:
        row = by_id[bid]
        start = datetime.fromisoformat("%sT%s:00%s" % (row["date"], row["start"], rules["timezone_offset"]))
        cancel_cases.append({
            "id": bid,
            "venueId": row["venueId"],
            "date": row["date"],
            "start": row["start"],
            "minutesUntilStart": int((start - now).total_seconds() // 60),
            "canCancel": can_cancel(row),
        })

    overlap_pairs = []
    for label, a, b in [
        ("adjacent_touch", ["09:00", "10:00"], ["10:00", "11:00"]),
        ("adjacent_reverse", ["10:00", "11:00"], ["09:00", "10:00"]),
        ("partial", ["09:00", "10:00"], ["09:30", "10:30"]),
        ("contained", ["09:00", "11:00"], ["09:30", "10:00"]),
        ("identical", ["09:00", "10:00"], ["09:00", "10:00"]),
        ("gap", ["09:00", "10:00"], ["10:30", "11:00"]),
    ]:
        overlap_pairs.append({
            "label": label,
            "a": a,
            "b": b,
            "overlap": overlap(parse_hm(a[0]), parse_hm(a[1]), parse_hm(b[0]), parse_hm(b[1])),
        })

    tie_groups = {}
    for row in ordered:
        tie_groups.setdefault("%s %s" % (row["date"], row["start"]), []).append(row["id"])
    tie_groups = {k: sorted(v) for k, v in tie_groups.items() if len(v) > 1}

    payload = {
        "seed": 20261228,
        "now": NOW,
        "rulesFile": rules,
        "venueCount": len(venues),
        "venueNames": {v["id"]: v["name"] for v in venues},
        "bookingCount": len(bookings),
        "sorted_ids": [r["id"] for r in ordered],
        "active_ids": [r["id"] for r in ordered if r["status"] == "active"],
        "cancelled_ids": [r["id"] for r in ordered if r["status"] == "cancelled"],
        "tie_groups": tie_groups,
        "page_slices": page_slices,
        "cancel_cases": cancel_cases,
        "overlap_pairs": overlap_pairs,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("hidden fixture -> %s" % OUT)
    print("bookings=%d active=%d cancelled=%d venues=%d"
          % (len(bookings), len(payload["active_ids"]), len(payload["cancelled_ids"]), len(venues)))
    print("tie_groups=%s" % tie_groups)
    for name, spec in page_slices.items():
        print("slice %-18s page=%d size=%d eff=%d total=%d ids=%s"
              % (name, spec["page"], spec["pageSize"], spec["effPageSize"], spec["total"], spec["ids"]))
    for item in cancel_cases:
        print("cancel %s %s %s %s minutes=%d canCancel=%s"
              % (item["id"], item["venueId"], item["date"], item["start"], item["minutesUntilStart"], item["canCancel"]))
    print("overlap_pairs=%s" % [(i["label"], i["overlap"]) for i in overlap_pairs])


if __name__ == "__main__":
    main()
