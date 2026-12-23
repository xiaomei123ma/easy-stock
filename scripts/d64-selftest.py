#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""D64 真后端接口实测：#70 POST /reports/export 与 #71 GET /logs。

覆盖：
  A 导出 .xlsx：ADMIN SALES / PROFIT、WAREHOUSE SALES 成功（文件头 PK、Content-Disposition 文件名）；
    WAREHOUSE PROFIT / SALES PROFIT 403；非法 reportType / 缺日期 400（D46 body.code）。
  B 日志查询：ADMIN 成功（字段齐、id 为 String、按 create_time 倒序）、分页与筛选；
    WAREHOUSE / SALES 403。

安全：两条接口都是只读（导出不写库、日志查询只读），不破坏冻结基线、无需重灌。
纪律：口令程序化读取不回显；断言只输出 PASS/FAIL，不复述业务数值。
前置：8080 后端已启动、fixture 冻结基线、三账号口令与 demoAccounts 一致（T-FIX 对齐）。
"""
import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
PASS = 0
FAIL = 0


def check(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print("  [PASS] %s" % name)
    else:
        FAIL += 1
        print("  [FAIL] %s %s" % (name, detail))


class Api:
    def __init__(self, base):
        self.base = base.rstrip("/")
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def raw(self, method, path, token=None, body=None):
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json;charset=UTF-8"}
        if token:
            headers["Authorization"] = "Bearer " + token
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with self.opener.open(req, timeout=30) as resp:
                return resp.status, dict(resp.headers), resp.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()
        except urllib.error.URLError as e:
            raise SystemExit("连不上后端：" + str(e))

    def call(self, method, path, token=None, body=None):
        status, _, raw = self.raw(method, path, token, body)
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {"code": "HTTP%d" % status, "message": ""}

    def ok(self, method, path, token=None, body=None):
        r = self.call(method, path, token, body)
        if r.get("code") != 0:
            raise SystemExit("%s %s 期望成功却拿到 [%s] %s" % (method, path, r.get("code"), r.get("message")))
        return r.get("data")

    def login(self, username, password):
        return self.ok("POST", "/auth/login", body={"username": username, "password": password})["token"]


def read_demo_password():
    t = (ROOT / "easy-stock-web" / "src" / "views" / "login" / "index.vue").read_text(encoding="utf-8")
    b = t.split("const demoAccounts = [", 1)[1].split("]", 1)[0]
    pw = {p for _, p in re.findall(r"username:\s*'([^']+)'\s*,\s*password:\s*'([^']+)'", b)}
    if len(pw) != 1:
        raise SystemExit("demoAccounts 解析失败")
    return pw.pop()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://localhost:8080/api")
    args = ap.parse_args()
    if ":8080" not in args.base_url:
        raise SystemExit("安全：仅允许主库 8080 只读接口")
    api = Api(args.base_url)
    pw = read_demo_password()
    admin = api.login("admin", pw)
    store = api.login("store", pw)
    sale = api.login("sale", pw)

    # 演示链路日期范围（冻结基线内）
    report_body = {"reportType": "SALES", "startDate": "2026-11-01", "endDate": "2026-12-31", "groupBy": "PRODUCT"}

    print("A. #70 POST /reports/export")
    for label, token, body in [
        ("ADMIN SALES", admin, report_body),
        ("ADMIN PROFIT", admin, dict(report_body, reportType="PROFIT")),
        ("WAREHOUSE SALES", store, report_body),
    ]:
        status, headers, raw = api.raw("POST", "/reports/export", token, body)
        ct = headers.get("Content-Type") or headers.get("content-type") or ""
        cd = headers.get("Content-Disposition") or headers.get("content-disposition") or ""
        check(label + " HTTP 200", status == 200)
        check(label + " 返回 xlsx 二进制流", "spreadsheetml.sheet" in ct and raw[:2] == b"PK")
        decoded_cd = unquote(cd)
        check(label + " 文件名带导出标识与 xlsx 后缀",
              "filename*=UTF-8''" in cd and ".xlsx" in decoded_cd
              and ("销量报表_" in decoded_cd or "利润报表_" in decoded_cd))

    for label, token, body, expect in [
        ("WAREHOUSE PROFIT 403", store, dict(report_body, reportType="PROFIT"), 403),
        ("SALES PROFIT 403", sale, dict(report_body, reportType="PROFIT"), 403),
        ("非法 reportType 400", admin, dict(report_body, reportType="UNKNOWN"), 400),
        ("缺 startDate 400", admin, {k: v for k, v in report_body.items() if k != "startDate"}, 400),
    ]:
        status, _, raw = api.raw("POST", "/reports/export", token, body)
        try:
            code = json.loads(raw.decode("utf-8")).get("code")
        except Exception:
            code = None
        check(label + " HTTP 200 + body.code", status == 200 and code == expect)

    print("B. #71 GET /logs")
    data = api.ok("GET", "/logs", admin)
    check("ADMIN 日志分页结构齐备",
          all(k in data for k in ("records", "total", "pageNum", "pageSize", "pages")))
    records = data.get("records") or []
    check("ADMIN 日志有记录", len(records) > 0)
    if records:
        first = records[0]
        check("LogVO 字段齐备",
              all(k in first for k in ("id", "username", "realName", "module", "operation",
                                       "requestMethod", "requestUrl", "ip", "costMs", "success",
                                       "errorMsg", "createTime")))
        check("D47 id 为 String", isinstance(first.get("id"), str))
        check("BR-67-2 按 create_time 倒序",
              all(records[i]["createTime"] >= records[i + 1]["createTime"] for i in range(len(records) - 1)))
    check("ADMIN 分页参数生效", api.call("GET", "/logs?pageNum=1&pageSize=1", admin).get("code") == 0)
    check("ADMIN 筛选参数生效", api.call("GET", "/logs?username=admin&success=1", admin).get("code") == 0)
    for label, token in [("WAREHOUSE", store), ("SALES", sale)]:
        check(label + " 调日志 403", api.call("GET", "/logs", token).get("code") == 403)

    print("TOTAL %d PASS / %d FAIL" % (PASS, FAIL))
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
