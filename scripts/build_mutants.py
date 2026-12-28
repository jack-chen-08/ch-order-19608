#!/usr/bin/env python3
"""从 03_reference 派生 6 个变异体（每个只回退一处修复）与 2 个等价实现。

用法（包根）：python3 scripts/build_mutants.py
输出：mutants/m1..m6、variants/alt_1、variants/alt_2
"""
import pathlib
import shutil
import sys

PACK = pathlib.Path(__file__).resolve().parent.parent
REF = PACK / "03_reference"
SKIP = {"node_modules", ".svelte-kit", "build", "__pycache__", ".git"}

DOMAIN = "src/lib/domain.js"
BOOKINGS = "src/lib/bookings.js"


def copy_ref(dst):
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(REF, dst, ignore=shutil.ignore_patterns(*SKIP))


def sub(path, old, new, count=1):
    text = path.read_text(encoding="utf-8")
    if text.count(old) < count:
        raise SystemExit("patch anchor missing in %s: %r" % (path, old[:60]))
    path.write_text(text.replace(old, new, count), encoding="utf-8")


# ---------------------------------------------------------------- 变异体
def m1_closed_interval(root):
    sub(root / DOMAIN,
        "  return aStart < bEnd && bStart < aEnd;",
        "  return aStart <= bEnd && bStart <= aEnd;")


def m2_cancel_window(root):
    sub(root / DOMAIN,
        "export function canCancel(booking, rules, nowIso) {\n"
        "  return Date.parse(nowIso) <= cancelDeadline(booking, rules);\n}",
        "export function canCancel(booking, rules, nowIso) {\n"
        "  const startMs = Date.parse(`${booking.date}T${booking.start}:00`);\n"
        "  return (startMs - Date.parse(nowIso)) / 60000 <= Number(rules.cancel_window_minutes);\n}")


def m3_no_validation(root):
    sub(root / BOOKINGS,
        "  const slot = Number(rules.slot_minutes);\n"
        "  if (s % slot !== 0 || e % slot !== 0) {\n"
        "    return fail(400, 'E_INVALID_SLOT', `start and end must align to ${slot} minutes`);\n"
        "  }\n", "")
    sub(root / BOOKINGS,
        "  const open = parseHM(rules.open_hour);\n"
        "  const close = parseHM(rules.close_hour);\n"
        "  if (s < open || e > close) {\n"
        "    return fail(400, 'E_OUT_OF_HOURS', `booking must stay within ${rules.open_hour}-${rules.close_hour}`);\n"
        "  }\n"
        "  if (e - s > Number(rules.max_duration_minutes)) {\n"
        "    return fail(400, 'E_DURATION_TOO_LONG', `duration must not exceed ${rules.max_duration_minutes} minutes`);\n"
        "  }\n", "")


def m4_paging(root):
    sub(root / DOMAIN,
        "    if (a.id === b.id) return 0;\n    return a.id < b.id ? -1 : 1;",
        "    return 0;")
    sub(root / DOMAIN,
        "  const upper = Number(rules.page_size_max);\n"
        "  const size = Math.max(1, Math.min(pageSize, upper));\n"
        "  const offset = (page - 1) * size;",
        "  const size = pageSize;\n  const offset = page * size;")


def m5_no_dedup(root):
    sub(root / BOOKINGS,
        "  if (sameSlot.some((b) => b.start === start && b.user === user)) {\n"
        "    return fail(409, 'E_DUPLICATE', `duplicate booking for ${user} at ${date} ${start}`);\n"
        "  }\n", "")


def m6_error_500(root):
    sub(root / BOOKINGS,
        "  try {\n    dayBounds(date);\n  } catch (err) {\n"
        "    return fail(400, 'E_INVALID_DATE', `date is not a real calendar date: ${date}`);\n  }\n",
        "  dayBounds(date);\n")
    sub(root / BOOKINGS,
        "  if (date) {\n    try {\n      dayBounds(date);\n    } catch (err) {\n"
        "      return fail(400, 'E_INVALID_DATE', `date is not a real calendar date: ${date}`);\n"
        "    }\n  }\n",
        "  if (date) {\n    dayBounds(date);\n  }\n")
    sub(root / BOOKINGS,
        "  let error = '';\n"
        "  if (date) {\n"
        "    try {\n"
        "      dayBounds(date);\n"
        "    } catch (err) {\n"
        "      error = 'E_INVALID_DATE';\n"
        "    }\n"
        "  }\n",
        "  dayBounds(date);\n")
    sub(root / BOOKINGS,
        "  if (error) {\n    rows = [];\n  } else if (date) {\n    rows = rows.filter((b) => b.date === date);\n  }\n",
        "  if (date) rows = rows.filter((b) => b.date === date);\n")
    sub(root / BOOKINGS, "    error,\n", "    error: '',\n")


MUTANTS = [
    ("m1_closed_interval", "F1 重叠判定退回闭区间（相邻时段误判冲突）", m1_closed_interval),
    ("m2_cancel_window", "F2 取消窗口退回无时区、无窗口的分钟比较", m2_cancel_window),
    ("m3_no_validation", "F3 去掉服务端整点对齐 / 营业时段 / 时长上限校验", m3_no_validation),
    ("m4_paging", "F4 分页退回 0 基偏移 + 无上限夹取 + 排序无 id 兜底", m4_paging),
    ("m5_no_dedup", "F5 去掉同场地同开始同用户的重复预约拒绝", m5_no_dedup),
    ("m6_error_500", "F6 去掉 dayBounds 的 try/catch（非法日期变 500、SSR 无错误文本）", m6_error_500),
]


# ---------------------------------------------------------------- 等价实现
ALT1_DOMAIN = """// alt_1 领域层：与参考解写法不同、语义一致。
// 重叠用「交集长度 > 0」判据；可取消性用「剩余分钟 >= 窗口」判据；
// 排序用拼接键比较；分页用 filter 下标取窗口。

export function parseHM(value) {
  if (typeof value !== 'string' || value.length !== 5 || value[2] !== ':') return NaN;
  const hh = Number(value.slice(0, 2));
  const mm = Number(value.slice(3, 5));
  if (!Number.isInteger(hh) || !Number.isInteger(mm) || hh > 23 || mm > 59) return NaN;
  return hh * 60 + mm;
}

export function toHM(minutes) {
  return String(Math.floor(minutes / 60)).padStart(2, '0') + ':' +
    String(minutes % 60).padStart(2, '0');
}

export function dayBounds(date) {
  const ok = typeof date === 'string' && /^\\d{4}-\\d{2}-\\d{2}$/.test(date);
  if (!ok) throw new RangeError('invalid date: ' + date);
  const [y, m, d] = date.split('-').map(Number);
  const probe = new Date(Date.UTC(y, m - 1, d));
  if (probe.getUTCFullYear() !== y || probe.getUTCMonth() !== m - 1 || probe.getUTCDate() !== d) {
    throw new RangeError('invalid date: ' + date);
  }
  return { date, epochDay: Math.trunc(probe.getTime() / 86400000) };
}

export function slotInstant(date, hhmm, offset) {
  return Date.parse(date + 'T' + hhmm + ':00' + offset);
}

export function overlaps(aStart, aEnd, bStart, bEnd) {
  const lo = Math.max(aStart, bStart);
  const hi = Math.min(aEnd, bEnd);
  return hi - lo > 0;
}

export function cancelDeadline(booking, rules) {
  return slotInstant(booking.date, booking.start, rules.timezone_offset) -
    Number(rules.cancel_window_minutes) * 60000;
}

export function canCancel(booking, rules, nowIso) {
  const minutesLeft = (slotInstant(booking.date, booking.start, rules.timezone_offset) -
    Date.parse(nowIso)) / 60000;
  return minutesLeft >= Number(rules.cancel_window_minutes);
}

export function sortBookings(rows) {
  const key = (row) => row.date + '|' + String(parseHM(row.start)).padStart(4, '0') + '|' + row.id;
  return rows.slice().sort((a, b) => (key(a) < key(b) ? -1 : key(a) > key(b) ? 1 : 0));
}

export function paginate(rows, page, pageSize, rules) {
  const cap = Number(rules.page_size_max);
  const size = pageSize > cap ? cap : (pageSize < 1 ? 1 : pageSize);
  const from = (page - 1) * size;
  return { items: rows.filter((_row, i) => i >= from && i < from + size), page, pageSize: size };
}
"""

ALT2_DOMAIN = """// alt_2 领域层：表驱动与区间扫描写法。

function minutes(text) {
  const m = /^(\\d{2}):(\\d{2})$/.exec(String(text || ''));
  if (!m) return null;
  const hh = parseInt(m[1], 10);
  const mm = parseInt(m[2], 10);
  if (hh > 23 || mm > 59) return null;
  return hh * 60 + mm;
}

export const parseHM = (value) => {
  const v = minutes(value);
  return v === null ? NaN : v;
};

export function toHM(minutesValue) {
  const hh = Math.floor(minutesValue / 60);
  const mm = minutesValue % 60;
  return (hh < 10 ? '0' : '') + hh + ':' + (mm < 10 ? '0' : '') + mm;
}

export function dayBounds(date) {
  if (!/^\\d{4}-\\d{2}-\\d{2}$/.test(String(date || ''))) throw new RangeError('invalid date: ' + date);
  const utc = new Date(date + 'T00:00:00Z');
  if (Number.isNaN(utc.getTime()) || utc.toISOString().slice(0, 10) !== date) {
    throw new RangeError('invalid date: ' + date);
  }
  return { date, epochDay: Math.floor(utc.getTime() / 86400000) };
}

export function slotInstant(date, hhmm, offset) {
  return new Date(date + 'T' + hhmm + ':00' + offset).getTime();
}

export function overlaps(aStart, aEnd, bStart, bEnd) {
  const cases = [[aStart, aEnd, bStart, bEnd], [bStart, bEnd, aStart, aEnd]];
  return cases.some(([s1, e1, s2, e2]) => s1 < e2 && s2 < e1);
}

export function cancelDeadline(booking, rules) {
  const windowMs = 60000 * Number(rules.cancel_window_minutes);
  return new Date(slotInstant(booking.date, booking.start, rules.timezone_offset) - windowMs).getTime();
}

export function canCancel(booking, rules, nowIso) {
  return new Date(nowIso).getTime() <= cancelDeadline(booking, rules);
}

export function sortBookings(rows) {
  return [...rows].sort((left, right) => {
    if (left.date !== right.date) return left.date.localeCompare(right.date);
    const diff = parseHM(left.start) - parseHM(right.start);
    if (diff) return diff;
    return left.id.localeCompare(right.id);
  });
}

export function paginate(rows, page, pageSize, rules) {
  const cap = Number(rules.page_size_max);
  const size = Math.min(pageSize, cap);
  const safeSize = size >= 1 ? size : 1;
  const offset = (page - 1) * safeSize;
  const items = [];
  for (let i = offset; i < offset + safeSize && i < rows.length; i += 1) items.push(rows[i]);
  return { items, page, pageSize: safeSize };
}
"""


def main():
    mutants = PACK / "mutants"
    variants = PACK / "variants"
    mutants.mkdir(exist_ok=True)
    variants.mkdir(exist_ok=True)
    for name, _desc, fn in MUTANTS:
        dst = mutants / name
        copy_ref(dst)
        fn(dst)
        print("mutant", name)
    for alt, domain_src in (("alt_1", ALT1_DOMAIN), ("alt_2", ALT2_DOMAIN)):
        dst = variants / alt
        copy_ref(dst)
        (dst / DOMAIN).write_text(domain_src, encoding="utf-8")
        print("variant", alt)
    print("mutants=%d variants=%d" % (len(MUTANTS), 2))


if __name__ == "__main__":
    main()
    sys.exit(0)
