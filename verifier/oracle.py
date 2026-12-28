"""独立 oracle：纯 Python 重算期望值（区间重叠、可取消性、排序与分页），不 import 候选代码。

数据真源取自 02_input/data/（种子 20261228 生成的 venues/bookings/rules），
并与 04_verifier/hidden/expected_conflicts.json（打包时生成的答案键）逐项比对；
两者不一致即视为交付包自身损坏，直接抛错。
"""
import json
import pathlib
from datetime import datetime, timedelta, timezone

NOW_DEFAULT = "2027-01-05T09:00:00+08:00"


def parse_hm(value):
    if not isinstance(value, str) or len(value) != 5 or value[2] != ":":
        raise ValueError("bad HH:MM: %r" % (value,))
    hh = int(value[:2])
    mm = int(value[3:])
    if hh > 23 or mm > 59:
        raise ValueError("bad HH:MM: %r" % (value,))
    return hh * 60 + mm


def to_hm(minutes):
    return "%02d:%02d" % (minutes // 60, minutes % 60)


def offset_tz(offset):
    sign = 1 if offset[0] == "+" else -1
    hh = int(offset[1:3])
    mm = int(offset[4:6])
    return timezone(sign * timedelta(hours=hh, minutes=mm))


def overlap(a_start, a_end, b_start, b_end):
    """半开区间重叠：端点相接不算重叠。"""
    return a_start < b_end and b_start < a_end


class Oracle:
    def __init__(self, pack_root, now_iso=NOW_DEFAULT):
        self.root = pathlib.Path(pack_root)
        data = self.root / "02_input" / "data"
        self.venues = json.loads((data / "venues.json").read_text(encoding="utf-8"))
        self.bookings = json.loads((data / "bookings.json").read_text(encoding="utf-8"))
        self.rules = json.loads((data / "rules.json").read_text(encoding="utf-8"))
        self.now_iso = now_iso
        self.hidden = json.loads(
            (self.root / "04_verifier" / "hidden" / "expected_conflicts.json").read_text(encoding="utf-8")
        )
        self._selfcheck()

    # ---------------- 时间与可取消性 ----------------
    def instant(self, date, hhmm, rules=None):
        rules = rules or self.rules
        return datetime.fromisoformat("%sT%s:00%s" % (date, hhmm, rules["timezone_offset"]))

    def now(self):
        return datetime.fromisoformat(self.now_iso)

    def can_cancel(self, booking, rules=None, now_iso=None):
        rules = rules or self.rules
        now = datetime.fromisoformat(now_iso or self.now_iso)
        deadline = self.instant(booking["date"], booking["start"], rules) - timedelta(
            minutes=int(rules["cancel_window_minutes"])
        )
        return now <= deadline

    def minutes_until_start(self, booking, rules=None, now_iso=None):
        rules = rules or self.rules
        now = datetime.fromisoformat(now_iso or self.now_iso)
        delta = self.instant(booking["date"], booking["start"], rules) - now
        return delta.total_seconds() / 60.0

    # ---------------- 行查找与排序分页 ----------------
    def find(self, booking_id):
        for row in self.bookings:
            if row["id"] == booking_id:
                return row
        raise KeyError(booking_id)

    def find_at(self, venue, date, start):
        hits = [r for r in self.bookings
                if r["venueId"] == venue and r["date"] == date and r["start"] == start]
        if len(hits) != 1:
            raise KeyError("anchor not unique: %s %s %s -> %d" % (venue, date, start, len(hits)))
        return hits[0]

    def rows(self, venue=None, date=None, status=None):
        rows = list(self.bookings)
        if venue:
            rows = [r for r in rows if r["venueId"] == venue]
        if date:
            rows = [r for r in rows if r["date"] == date]
        if status:
            rows = [r for r in rows if r["status"] == status]
        rows.sort(key=lambda r: (r["date"], parse_hm(r["start"]), r["id"]))
        return rows

    def ids(self, **filters):
        return [r["id"] for r in self.rows(**filters)]

    def effective_size(self, requested=None, rules=None):
        rules = rules or self.rules
        size = int(rules["page_size_default"]) if requested is None else int(requested)
        return max(1, min(size, int(rules["page_size_max"])))

    def page(self, page=1, page_size=None, rules=None, **filters):
        rows = self.rows(**filters)
        size = self.effective_size(page_size, rules)
        start = (page - 1) * size
        return {
            "ids": [r["id"] for r in rows[start:start + size]],
            "page": page,
            "pageSize": size,
            "total": len(rows),
        }

    def tie_groups(self):
        buckets = {}
        for row in self.bookings:
            buckets.setdefault((row["date"], row["start"]), []).append(row["id"])
        return {key: sorted(v) for key, v in buckets.items() if len(v) > 1}

    # ---------------- 冲突判定 ----------------
    def conflicts(self, venue, date, start, end, ignore_id=None):
        s = parse_hm(start)
        e = parse_hm(end)
        hits = []
        for row in self.bookings:
            if ignore_id and row["id"] == ignore_id:
                continue
            if row["status"] != "active" or row["venueId"] != venue or row["date"] != date:
                continue
            if overlap(s, e, parse_hm(row["start"]), parse_hm(row["end"])):
                hits.append(row["id"])
        return hits

    def slot_free(self, venue, date, start, end):
        return not self.conflicts(venue, date, start, end)

    # ---------------- 与答案键比对 ----------------
    def _selfcheck(self):
        problems = []
        if self.ids() != self.hidden["sorted_ids"]:
            problems.append("sorted_ids differs from hidden fixture")
        if self.ids(status="active") != self.hidden["active_ids"]:
            problems.append("active_ids differs from hidden fixture")
        if self.ids(status="cancelled") != self.hidden["cancelled_ids"]:
            problems.append("cancelled_ids differs from hidden fixture")
        for name, spec in self.hidden["page_slices"].items():
            got = self.page(page=spec["page"], page_size=spec["pageSize"],
                            venue=spec.get("venue"), date=spec.get("date"), status=spec.get("status"))
            if got["ids"] != spec["ids"] or got["pageSize"] != spec["effPageSize"] or got["total"] != spec["total"]:
                problems.append("page_slices[%s] mismatch: %s" % (name, got))
        for item in self.hidden["cancel_cases"]:
            booking = self.find(item["id"])
            got = self.can_cancel(booking)
            if got != item["canCancel"]:
                problems.append("cancel_cases[%s] mismatch: %s" % (item["id"], got))
        for item in self.hidden["overlap_pairs"]:
            got = overlap(parse_hm(item["a"][0]), parse_hm(item["a"][1]),
                          parse_hm(item["b"][0]), parse_hm(item["b"][1]))
            if got != item["overlap"]:
                problems.append("overlap_pairs[%s] mismatch" % item["label"])
        if problems:
            raise RuntimeError("oracle/hidden fixture disagreement: " + "; ".join(problems))
        self.fixture_ok = True
