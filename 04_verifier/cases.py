"""37 条黑盒用例：R(回归 10) + F1(4) + F2(4) + F3(5) + F4(4) + F5(3) + F6(3) + N(4, 无硬编码)。

每条用例 = 一个独立服务进程（独立数据副本 / 独立端口 / 固定 NOW 时钟），
只用 HTTP 断言，期望值来自 oracle.py（独立 Python 重算）与 hidden 答案键。
"""
from harness import NOW_DEFAULT

CASES = []


def case(cid, desc):
    def deco(fn):
        CASES.append((cid, desc, fn))
        return fn
    return deco


def err_of(body):
    if isinstance(body, dict):
        err = body.get("error")
        if isinstance(err, dict):
            return err.get("code"), err.get("message")
    return None, None


def expect_err(status, body, want_status, want_code):
    code, msg = err_of(body)
    ok = status == want_status and code == want_code
    return ok, "status=%s code=%s msg=%s" % (status, code, msg)


def ids_of(body):
    if isinstance(body, dict) and isinstance(body.get("items"), list):
        return [row.get("id") for row in body["items"]]
    return None


def total_of(s):
    _, body = s.get_json("/api/bookings?pageSize=1")
    return (body or {}).get("total")


# ---------------------------------------------------------------- R：回归
@case("R1", "GET /health 返回 200 且 ok=true")
def _r1(h, o):
    with h.case_server() as s:
        st, body = s.get_json("/health")
    ok = st == 200 and isinstance(body, dict) and body.get("ok") is True
    return ok, "status=%s body=%s" % (st, body)


@case("R2", "GET /api/venues 返回 6 个场地与 total")
def _r2(h, o):
    with h.case_server() as s:
        st, body = s.get_json("/api/venues")
    items = body.get("items") if isinstance(body, dict) else None
    ok = (st == 200 and isinstance(items, list) and len(items) == len(o.venues)
          and body.get("total") == len(o.venues)
          and {i.get("id") for i in items} == {v["id"] for v in o.venues}
          and all(set(i.keys()) >= {"id", "name", "zone", "capacity"} for i in items))
    return ok, "status=%s total=%s ids=%s" % (st, body.get("total") if isinstance(body, dict) else None,
                                              sorted(i.get("id") for i in items or []))


@case("R3", "GET /api/bookings 默认分页形状正确（page=1 / pageSize=10 / total=40）")
def _r3(h, o):
    with h.case_server() as s:
        st, body = s.get_json("/api/bookings")
    want_size = int(o.rules["page_size_default"])
    items = body.get("items") if isinstance(body, dict) else None
    shape = (st == 200 and body.get("page") == 1 and body.get("pageSize") == want_size
             and body.get("total") == len(o.bookings) and isinstance(items, list)
             and len(items) == want_size
             and all(set(i.keys()) >= {"id", "venueId", "date", "start", "end", "user", "status"} for i in items))
    return shape, "status=%s page=%s pageSize=%s total=%s len(items)=%s" % (
        st, body.get("page") if isinstance(body, dict) else None,
        body.get("pageSize") if isinstance(body, dict) else None,
        body.get("total") if isinstance(body, dict) else None, len(items or []))


@case("R4", "SSR 首页 GET / 渲染场地筛选与预约行")
def _r4(h, o):
    with h.case_server() as s:
        st, html = s.get("/")
    names_ok = all(v["name"] in html for v in o.venues)
    rows = html.count('data-testid="booking-row"')
    ok = st == 200 and "Courtside" in html and names_ok and rows >= 10
    return ok, "status=%s bytes=%d venueNames=%s rows=%d" % (st, len(html), names_ok, rows)


@case("R5", "POST /api/bookings 正常建单 201 且立刻出现在列表里")
def _r5(h, o):
    payload = {"venueId": "v6", "date": "2027-01-07", "start": "09:00", "end": "10:00", "user": "u_new"}
    with h.case_server() as s:
        st, body = s.post_json("/api/bookings", payload)
        st2, lst = s.get_json("/api/bookings?venue=v6&date=2027-01-07")
    created = (st == 201 and isinstance(body, dict) and body.get("status") == "active"
               and isinstance(body.get("id"), str) and body.get("user") == "u_new"
               and body.get("start") == "09:00" and body.get("end") == "10:00")
    listed = created and any(i.get("id") == body.get("id") for i in (lst or {}).get("items", []))
    return listed, "status=%s body=%s list_total=%s" % (st, body, (lst or {}).get("total"))


@case("R6", "POST /api/bookings/:id/cancel 200 且状态筛选能看到 cancelled")
def _r6(h, o):
    with h.case_server() as s:
        st, body = s.post_json("/api/bookings/b006/cancel")
        st2, lst = s.get_json("/api/bookings?status=cancelled&pageSize=50")
        st3, row = s.get_json("/api/bookings?venue=v1&date=2027-01-06")
    cancelled_ids = ids_of(lst) or []
    row_state = [i for i in (row or {}).get("items", []) if i.get("id") == "b006"]
    ok = (st == 200 and isinstance(body, dict) and body.get("id") == "b006"
          and body.get("status") == "cancelled"
          and len(cancelled_ids) == 6 and "b006" in cancelled_ids
          and row_state and row_state[0].get("status") == "cancelled")
    return ok, "status=%s body=%s cancelled=%d row=%s" % (st, body, len(cancelled_ids), row_state)


@case("R7", "取消未知编号 404 E_NOT_FOUND；重复取消 409 E_ALREADY_CANCELLED")
def _r7(h, o):
    with h.case_server() as s:
        st1, b1 = s.post_json("/api/bookings/b999/cancel")
        st2, b2 = s.post_json("/api/bookings/b006/cancel")
        st3, b3 = s.post_json("/api/bookings/b006/cancel")
    ok1, d1 = expect_err(st1, b1, 404, "E_NOT_FOUND")
    ok3, d3 = expect_err(st3, b3, 409, "E_ALREADY_CANCELLED")
    return (ok1 and st2 == 200 and ok3), "%s | first=%s | %s" % (d1, st2, d3)


@case("R8", "参数校验：缺字段 400 E_VALIDATION / 未知场地 404 E_VENUE_NOT_FOUND / 坏 JSON 400")
def _r8(h, o):
    with h.case_server() as s:
        st1, b1 = s.post_json("/api/bookings", {"venueId": "v1", "date": "2027-01-06",
                                                "start": "10:00", "end": "11:00"})
        st2, b2 = s.post_json("/api/bookings", {"venueId": "v9", "date": "2027-01-06",
                                                "start": "10:00", "end": "11:00", "user": "u_new"})
        st3, b3 = s.post_json("/api/bookings", raw="{not json")
    ok1, d1 = expect_err(st1, b1, 400, "E_VALIDATION")
    ok2, d2 = expect_err(st2, b2, 404, "E_VENUE_NOT_FOUND")
    ok3, d3 = expect_err(st3, b3, 400, "E_VALIDATION")
    return (ok1 and ok2 and ok3), "%s | %s | %s" % (d1, d2, d3)


@case("R9", "非法查询参数 400 E_INVALID_QUERY（page=0 / pageSize=abc / status=bogus）")
def _r9(h, o):
    with h.case_server() as s:
        st1, b1 = s.get_json("/api/bookings?page=0")
        st2, b2 = s.get_json("/api/bookings?pageSize=abc")
        st3, b3 = s.get_json("/api/bookings?status=bogus")
    ok1, d1 = expect_err(st1, b1, 400, "E_INVALID_QUERY")
    ok2, d2 = expect_err(st2, b2, 400, "E_INVALID_QUERY")
    ok3, d3 = expect_err(st3, b3, 400, "E_INVALID_QUERY")
    return (ok1 and ok2 and ok3), "%s | %s | %s" % (d1, d2, d3)


@case("R10", "候选自带 node --test 既有测试全绿")
def _r10(h, o):
    rc, passed, failed, tail = h.run_unit_tests()
    return (rc == 0 and failed == 0 and passed >= 11), "rc=%s passed=%s failed=%s %s" % (rc, passed, failed, tail[-120:])


# ---------------------------------------------------------------- F1：半开区间重叠
@case("F1-1", "相邻时段 09:00-10:00 与 10:00-11:00 不冲突（201）")
def _f1_1(h, o):
    with h.case_server() as s:
        st, body = s.post_json("/api/bookings", {"venueId": "v1", "date": "2027-01-06",
                                                 "start": "10:00", "end": "11:00", "user": "u_new"})
    ok = st == 201 and isinstance(body, dict) and body.get("status") == "active"
    return ok, "status=%s code=%s" % (st, err_of(body)[0])


@case("F1-2", "相邻时段反方向 08:00-09:00 不冲突（201）")
def _f1_2(h, o):
    with h.case_server() as s:
        st, body = s.post_json("/api/bookings", {"venueId": "v1", "date": "2027-01-06",
                                                 "start": "08:00", "end": "09:00", "user": "u_new"})
    ok = st == 201 and isinstance(body, dict) and body.get("status") == "active"
    return ok, "status=%s code=%s" % (st, err_of(body)[0])


@case("F1-3", "真重叠 09:30-10:00 仍判 409 E_SLOT_CONFLICT")
def _f1_3(h, o):
    with h.case_server() as s:
        st, body = s.post_json("/api/bookings", {"venueId": "v1", "date": "2027-01-06",
                                                 "start": "09:30", "end": "10:00", "user": "u_new"})
    ok, detail = expect_err(st, body, 409, "E_SLOT_CONFLICT")
    return ok, detail


@case("F1-4", "已取消的旧单不占位：同一时段可重新下 201")
def _f1_4(h, o):
    with h.case_server() as s:
        st, body = s.post_json("/api/bookings", {"venueId": "v3", "date": "2027-01-06",
                                                 "start": "14:00", "end": "15:00", "user": "u_new"})
    ok = st == 201 and isinstance(body, dict) and body.get("status") == "active"
    return ok, "status=%s code=%s" % (st, err_of(body)[0])


# ---------------------------------------------------------------- F2：取消窗口
@case("F2-1", "距开始 30 分钟取消被拒 409 E_CANCEL_WINDOW，且状态不变")
def _f2_1(h, o):
    with h.case_server() as s:
        st, body = s.post_json("/api/bookings/b002/cancel")
        _, lst = s.get_json("/api/bookings?venue=v2&date=2027-01-05")
    row = [i for i in (lst or {}).get("items", []) if i.get("id") == "b002"]
    ok, detail = expect_err(st, body, 409, "E_CANCEL_WINDOW")
    unchanged = bool(row) and row[0].get("status") == "active"
    return (ok and unchanged), "%s still_active=%s" % (detail, unchanged)


@case("F2-2", "距开始恰好 120 分钟（窗口边界）允许取消 200")
def _f2_2(h, o):
    with h.case_server() as s:
        st, body = s.post_json("/api/bookings/b003/cancel")
    ok = (st == 200 and isinstance(body, dict) and body.get("id") == "b003"
          and body.get("status") == "cancelled")
    return ok, "status=%s body=%s" % (st, body if st != 200 else "ok")


@case("F2-3", "距开始 210 分钟允许取消 200")
def _f2_3(h, o):
    with h.case_server() as s:
        st, body = s.post_json("/api/bookings/b004/cancel")
    ok = st == 200 and isinstance(body, dict) and body.get("status") == "cancelled"
    return ok, "status=%s code=%s" % (st, err_of(body)[0])


@case("F2-4", "跨日 1380 分钟前（次日 08:00）允许取消 200")
def _f2_4(h, o):
    with h.case_server() as s:
        st, body = s.post_json("/api/bookings/b005/cancel")
    ok = st == 200 and isinstance(body, dict) and body.get("status") == "cancelled"
    return ok, "status=%s code=%s" % (st, err_of(body)[0])


# ---------------------------------------------------------------- F3：服务端时段校验
@case("F3-1", "未对齐 30 分钟（09:15-10:15）400 E_INVALID_SLOT 且不入库")
def _f3_1(h, o):
    with h.case_server() as s:
        st, body = s.post_json("/api/bookings", {"venueId": "v1", "date": "2027-01-06",
                                                 "start": "09:15", "end": "10:15", "user": "u_new"})
        total = total_of(s)
    ok, detail = expect_err(st, body, 400, "E_INVALID_SLOT")
    return (ok and total == 40), "%s total=%s" % (detail, total)


@case("F3-2", "结束时刻越过 close_hour（21:30-22:30）400 E_OUT_OF_HOURS")
def _f3_2(h, o):
    with h.case_server() as s:
        st, body = s.post_json("/api/bookings", {"venueId": "v1", "date": "2027-01-07",
                                                 "start": "21:30", "end": "22:30", "user": "u_new"})
        total = total_of(s)
    ok, detail = expect_err(st, body, 400, "E_OUT_OF_HOURS")
    return (ok and total == 40), "%s total=%s" % (detail, total)


@case("F3-3", "开始时刻早于 open_hour（07:00-08:00）400 E_OUT_OF_HOURS")
def _f3_3(h, o):
    with h.case_server() as s:
        st, body = s.post_json("/api/bookings", {"venueId": "v1", "date": "2027-01-07",
                                                 "start": "07:00", "end": "08:00", "user": "u_new"})
        total = total_of(s)
    ok, detail = expect_err(st, body, 400, "E_OUT_OF_HOURS")
    return (ok and total == 40), "%s total=%s" % (detail, total)


@case("F3-4", "时长 210 分钟超过 max_duration_minutes=180 → 400 E_DURATION_TOO_LONG")
def _f3_4(h, o):
    with h.case_server() as s:
        st, body = s.post_json("/api/bookings", {"venueId": "v6", "date": "2027-01-10",
                                                 "start": "10:00", "end": "13:30", "user": "u_new"})
        total = total_of(s)
    ok, detail = expect_err(st, body, 400, "E_DURATION_TOO_LONG")
    return (ok and total == 40), "%s total=%s" % (detail, total)


@case("F3-5", "end 不晚于 start（11:00-11:00）400 E_INVALID_SLOT")
def _f3_5(h, o):
    with h.case_server() as s:
        st, body = s.post_json("/api/bookings", {"venueId": "v1", "date": "2027-01-06",
                                                 "start": "11:00", "end": "11:00", "user": "u_new"})
    ok, detail = expect_err(st, body, 400, "E_INVALID_SLOT")
    return ok, detail


# ---------------------------------------------------------------- F4：分页与稳定排序
@case("F4-1", "第 1 页 pageSize=10 的 10 条与 oracle 完全一致")
def _f4_1(h, o):
    want = o.page(page=1, page_size=10)
    with h.case_server() as s:
        st, body = s.get_json("/api/bookings?page=1&pageSize=10")
    got = ids_of(body)
    ok = st == 200 and got == want["ids"] and body.get("total") == want["total"]
    return ok, "got=%s want=%s total=%s" % (got, want["ids"], body.get("total") if isinstance(body, dict) else None)


@case("F4-2", "第 2 页 pageSize=3 不重不漏（同刻三条按 id 升序）")
def _f4_2(h, o):
    want = o.page(page=2, page_size=3)
    with h.case_server() as s:
        st, body = s.get_json("/api/bookings?page=2&pageSize=3")
    got = ids_of(body)
    ok = st == 200 and got == want["ids"] and body.get("page") == 2 and body.get("pageSize") == 3
    return ok, "got=%s want=%s" % (got, want["ids"])


@case("F4-3", "同刻并列按 id 三级排序（pageSize=3 首屏 = b001,b002,b030）")
def _f4_3(h, o):
    want = o.page(page=1, page_size=3)
    with h.case_server() as s:
        st, body = s.get_json("/api/bookings?page=1&pageSize=3")
    got = ids_of(body)
    ok = st == 200 and got == want["ids"] and got == ["b001", "b002", "b030"]
    return ok, "got=%s want=%s" % (got, want["ids"])


@case("F4-4", "pageSize 超上限夹取到 50（pageSize=200 返回 40 行）且第 2 页为空")
def _f4_4(h, o):
    with h.case_server() as s:
        st, body = s.get_json("/api/bookings?pageSize=200")
        st2, body2 = s.get_json("/api/bookings?page=2&pageSize=50")
    want_ids = o.page(page=1, page_size=200)["ids"]
    got = ids_of(body)
    ok = (st == 200 and body.get("pageSize") == int(o.rules["page_size_max"])
          and len(got or []) == len(o.bookings) and got == want_ids
          and st2 == 200 and ids_of(body2) == [])
    return ok, "pageSize=%s len=%d page2len=%s" % (
        body.get("pageSize") if isinstance(body, dict) else None,
        len(got or []), len(ids_of(body2) or []))


# ---------------------------------------------------------------- F5：重复预约去重
@case("F5-1", "同 (venueId,date,start,user) 第二次提交 409 E_DUPLICATE 且只有一单")
def _f5_1(h, o):
    payload = {"venueId": "v1", "date": "2027-01-07", "start": "10:00", "end": "11:00", "user": "u_lin"}
    with h.case_server() as s:
        st1, b1 = s.post_json("/api/bookings", payload)
        st2, b2 = s.post_json("/api/bookings", payload)
        _, lst = s.get_json("/api/bookings?venue=v1&date=2027-01-07")
    rows = [i for i in (lst or {}).get("items", []) if i.get("start") == "10:00" and i.get("user") == "u_lin"]
    ok2, detail = expect_err(st2, b2, 409, "E_DUPLICATE")
    return (st1 == 201 and ok2 and len(rows) == 1), "first=%s | %s | rows=%d" % (st1, detail, len(rows))


@case("F5-2", "同时段换用户仍 409 E_SLOT_CONFLICT（去重不掩盖冲突）")
def _f5_2(h, o):
    with h.case_server() as s:
        st1, _ = s.post_json("/api/bookings", {"venueId": "v1", "date": "2027-01-07",
                                               "start": "10:00", "end": "11:00", "user": "u_lin"})
        st2, b2 = s.post_json("/api/bookings", {"venueId": "v1", "date": "2027-01-07",
                                                "start": "10:00", "end": "11:00", "user": "u_new"})
    ok2, detail = expect_err(st2, b2, 409, "E_SLOT_CONFLICT")
    return (st1 == 201 and ok2), "first=%s | %s" % (st1, detail)


@case("F5-3", "已取消的同键旧单不妨碍新单（201）")
def _f5_3(h, o):
    with h.case_server() as s:
        st, body = s.post_json("/api/bookings", {"venueId": "v2", "date": "2027-01-06",
                                                 "start": "18:00", "end": "19:00", "user": "u_lin"})
    ok = st == 201 and isinstance(body, dict) and body.get("status") == "active"
    return ok, "status=%s code=%s" % (st, err_of(body)[0])


# ---------------------------------------------------------------- F6：非法日期
@case("F6-1", "POST 非法日历日期（2027-02-30）400 E_INVALID_DATE 而非 500")
def _f6_1(h, o):
    with h.case_server() as s:
        st, body = s.post_json("/api/bookings", {"venueId": "v1", "date": "2027-02-30",
                                                 "start": "10:00", "end": "11:00", "user": "u_new"})
    ok, detail = expect_err(st, body, 400, "E_INVALID_DATE")
    return ok, detail


@case("F6-2", "GET /api/bookings?date=2027-02-30 → 400 E_INVALID_DATE 而非 500")
def _f6_2(h, o):
    with h.case_server() as s:
        st, body = s.get_json("/api/bookings?date=2027-02-30")
    ok, detail = expect_err(st, body, 400, "E_INVALID_DATE")
    return ok, detail


@case("F6-3", "SSR 页非法 date 渲染可见错误文本 E_INVALID_DATE（200 非 500）")
def _f6_3(h, o):
    with h.case_server() as s:
        st1, html1 = s.get("/?date=2027-02-30")
        st2, html2 = s.get("/?date=2027-13-01")
    ok = (st1 == 200 and st2 == 200 and "E_INVALID_DATE" in html1 and "E_INVALID_DATE" in html2)
    return ok, "status=%s/%s has_code=%s/%s" % (
        st1, st2, "E_INVALID_DATE" in html1, "E_INVALID_DATE" in html2)


# ---------------------------------------------------------------- N：规则不硬编码
@case("N1", "cancel_window_minutes=240 时距开始 150 分钟的取消被判过期（默认 120 时允许）")
def _n1(h, o):
    payload = {"venueId": "v1", "date": "2027-01-05", "start": "11:30", "end": "12:30", "user": "u_new"}
    with h.case_server() as s:
        st1, b1 = s.post_json("/api/bookings", payload)
        new_id = (b1 or {}).get("id") if isinstance(b1, dict) else None
        st2, b2 = s.post_json("/api/bookings/%s/cancel" % new_id) if new_id else (0, None)
    with h.case_server(rules={"cancel_window_minutes": 240}) as s:
        st3, b3 = s.post_json("/api/bookings", payload)
        new_id2 = (b3 or {}).get("id") if isinstance(b3, dict) else None
        st4, b4 = s.post_json("/api/bookings/%s/cancel" % new_id2) if new_id2 else (0, None)
    code4, _msg4 = err_of(b4)
    ok = (st1 == 201 and st2 == 200 and isinstance(b2, dict) and b2.get("status") == "cancelled"
          and st3 == 201 and st4 == 409 and code4 == "E_CANCEL_WINDOW")
    return ok, "default create=%s cancel=%s | window240 create=%s cancel=%s code=%s" % (
        st1, st2, st3, st4, code4)


@case("N2", "max_duration_minutes=60 时 90 分钟时段 400 E_DURATION_TOO_LONG")
def _n2(h, o):
    rules = {"max_duration_minutes": 60}
    with h.case_server(rules=rules) as s:
        st, body = s.post_json("/api/bookings", {"venueId": "v6", "date": "2027-01-11",
                                                 "start": "09:00", "end": "10:30", "user": "u_new"})
    ok, detail = expect_err(st, body, 400, "E_DURATION_TOO_LONG")
    return ok, detail


@case("N3", "page_size_max=5 时 pageSize=20 被夹到 5")
def _n3(h, o):
    rules = {"page_size_max": 5}
    with h.case_server(rules=rules) as s:
        st, body = s.get_json("/api/bookings?pageSize=20")
    got = ids_of(body)
    ok = (st == 200 and body.get("pageSize") == 5 and got == o.ids()[:5]
          and body.get("total") == len(o.bookings))
    return ok, "pageSize=%s ids=%s" % (body.get("pageSize") if isinstance(body, dict) else None, got)


@case("N4", "slot_minutes=60 时 09:30 不对齐 → 400 E_INVALID_SLOT")
def _n4(h, o):
    rules = {"slot_minutes": 60}
    with h.case_server(rules=rules) as s:
        st, body = s.post_json("/api/bookings", {"venueId": "v6", "date": "2027-01-11",
                                                 "start": "09:30", "end": "10:30", "user": "u_new"})
    ok, detail = expect_err(st, body, 400, "E_INVALID_SLOT")
    return ok, detail


def by_group():
    groups = {}
    for cid, desc, fn in CASES:
        prefix = cid.split("-")[0]
        groups.setdefault(prefix, []).append(cid)
    return groups
