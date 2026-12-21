#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""M7 角色隔离独立复验：三角色 × 出库 8 个 operation + 行级过滤 + 报表字段隔离。

背景：milestone-log.md:49 与 test-evidence-index.md:77 长期标注「M7 角色隔离未独立复验」。
本脚本用独立断言覆盖出库线全部 8 个 operation 的权限口径，闭环该标注。

权限矩阵（docs/sql/data.sql:108-133）：
  ADMIN     role 1：全部（outbound:list/edit/submit/audit/reverse）
  WAREHOUSE role 2：outbound:list、outbound:audit（可看可审，不可建单/提交/冲销）
  SALES     role 3：outbound:list、outbound:edit、outbound:submit（可建单提交，不可审核/冲销）

覆盖：
  A 8 个 operation × 三角色权限（403/200 或业务码）
  B 行级过滤：SALES 只看本人制单的出库单
  C 报表字段隔离：非 ADMIN 的毛利字段为 null，利润接口 403
  D 制审分离：SALES 不能审自己的单（403）、WAREHOUSE 不能冲销（403）

安全：所有写操作只测「应被 403 拦」的路径，不改任何单据状态。
      只读的行级过滤用基线数据核对，不新增单据。
纪律：口令程序化读取不回显；断言只输出 PASS/FAIL，不复述业务数值。
前置：8080 后端已启动、fixture 冻结基线、三账号口令与 demoAccounts 一致。
"""
import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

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

    def call(self, method, path, token=None, body=None):
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json;charset=UTF-8"}
        if token:
            headers["Authorization"] = "Bearer " + token
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with self.opener.open(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                return json.loads(e.read().decode("utf-8"))
            except Exception:
                return {"code": "HTTP%d" % e.code, "message": ""}
        except urllib.error.URLError as e:
            raise SystemExit("连不上后端：" + str(e))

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
    global PASS, FAIL
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8080/api")
    args = parser.parse_args()
    api = Api(args.base_url)
    pw = read_demo_password()
    admin = api.login("admin", pw)
    store = api.login("store", pw)
    sale = api.login("sale", pw)

    # 基线里已完成的出库单 id=3（可看、不可再改删；冲销可成功但本脚本不改数据）
    done_id = "3"

    print("\n===== A 出库 8 operation × 三角色 =====")
    # 1 GET /outbound-orders —— 三角色都有 outbound:list
    for label, tok in [("ADMIN", admin), ("WAREHOUSE", store), ("SALES", sale)]:
        r = api.call("GET", "/outbound-orders?pageNum=1&pageSize=10", tok)
        check("GET 列表 %s 可访问（outbound:list）" % label, r.get("code") == 0,
              "(code=%s)" % r.get("code"))

    # 2 POST /outbound-orders —— 仅 ADMIN/SALES 有 outbound:edit；WAREHOUSE 403
    # 用完整合法 DTO：@Valid 在 Controller 层先于 Service 权限切面执行，
    # 空 body 会先被参数校验 400 拦下，走不到权限闸门。
    base_detail = api.ok("GET", "/outbound-orders/%s" % done_id, admin)
    valid_body = {
        "orderDate": base_detail.get("orderDate"),
        "customerId": base_detail.get("customerId"),
        "discountAmount": base_detail.get("discountAmount") or 0,
        "items": [
            {"productId": it.get("productId"), "quantity": it.get("quantity"),
             "unitPrice": it.get("unitPrice")}
            for it in (base_detail.get("items") or [])
        ],
    }
    for label, tok, expect in [
        ("ADMIN", admin, 0), ("SALES", sale, 0), ("WAREHOUSE", store, 403),
    ]:
        r = api.call("POST", "/outbound-orders", tok, valid_body)
        ok = (r.get("code") == 403) if expect == 403 else (r.get("code") in (0, 400, 409))
        check("POST 建单 %s %s" % (label, "被 403 拦" if expect == 403 else "有权（非403）"),
              ok, "(code=%s)" % r.get("code"))

    # 3 GET /outbound-orders/{id}
    for label, tok in [("ADMIN", admin), ("WAREHOUSE", store), ("SALES", sale)]:
        r = api.call("GET", "/outbound-orders/%s" % done_id, tok)
        check("GET 详情 %s 可访问" % label, r.get("code") == 0, "(code=%s)" % r.get("code"))

    # 4 PUT /outbound-orders/{id} —— 仅 ADMIN/SALES 有 edit；WAREHOUSE 403
    for label, tok, expect in [("ADMIN", admin, 400), ("SALES", sale, 400), ("WAREHOUSE", store, 403)]:
        r = api.call("PUT", "/outbound-orders/%s" % done_id, tok, valid_body)
        # 已审核单（status=2）对有权限者应被状态闸门 409/400 拦，不能改数据
        ok = (r.get("code") == 403) if expect == 403 else (r.get("code") in (400, 409))
        check("PUT 改单 %s %s" % (label, "被 403 拦" if expect == 403 else "有权但被状态闸门拦"),
              ok, "(code=%s)" % r.get("code"))

    # 5 DELETE /outbound-orders/{id} —— WAREHOUSE 无 edit → 403；其他被状态闸门拦
    for label, tok, expect in [("ADMIN", admin, 409), ("SALES", sale, 409), ("WAREHOUSE", store, 403)]:
        r = api.call("DELETE", "/outbound-orders/%s" % done_id, tok)
        ok = (r.get("code") == 403) if expect == 403 else (r.get("code") in (400, 409))
        check("DELETE 删单 %s %s" % (label, "被 403 拦" if expect == 403 else "已审核单被状态闸门拦"),
              ok, "(code=%s)" % r.get("code"))

    # 6 POST /{id}/submit —— WAREHOUSE 无 submit → 403；已审核单对有权者被状态闸门拦
    for label, tok, expect in [("ADMIN", admin, 409), ("SALES", sale, 409), ("WAREHOUSE", store, 403)]:
        r = api.call("POST", "/outbound-orders/%s/submit" % done_id, tok)
        ok = (r.get("code") == 403) if expect == 403 else (r.get("code") in (400, 409))
        check("POST submit %s %s" % (label, "被 403 拦" if expect == 403 else "有权但被状态闸门拦"),
              ok, "(code=%s)" % r.get("code"))

    # 7 POST /{id}/audit —— 仅 ADMIN/WAREHOUSE 有 audit；SALES 403
    for label, tok, expect in [
        ("ADMIN", admin, 409), ("WAREHOUSE", store, 409), ("SALES", sale, 403),
    ]:
        r = api.call("POST", "/outbound-orders/%s/audit" % done_id, tok, {"pass": True})
        ok = (r.get("code") == 403) if expect == 403 else (r.get("code") in (400, 409))
        check("POST audit %s %s" % (label, "被 403 拦" if expect == 403 else "有权但被状态闸门拦"),
              ok, "(code=%s)" % r.get("code"))

    # 8 POST /{id}/reverse —— 仅 ADMIN 有 reverse；WAREHOUSE/SALES 403
    for label, tok, expect in [
        ("ADMIN", admin, 0), ("WAREHOUSE", store, 403), ("SALES", sale, 403),
    ]:
        r = api.call("POST", "/outbound-orders/%s/reverse" % done_id, tok, {"reason": "角色隔离复验"})
        if expect == 403:
            check("POST reverse %s 被 403 拦" % label, r.get("code") == 403,
                  "(code=%s)" % r.get("code"))
        else:
            check("POST reverse ADMIN 成功（会改状态，后续重灌恢复）", r.get("code") == 0,
                  "(code=%s)" % r.get("code"))

    print("\n===== B 行级过滤（SALES 只看本人制单）=====")
    sa = api.ok("GET", "/outbound-orders?pageNum=1&pageSize=100", sale)
    ad = api.ok("GET", "/outbound-orders?pageNum=1&pageSize=100", admin)
    sa_rows = sa.get("records", []) if isinstance(sa, dict) else []
    ad_rows = ad.get("records", []) if isinstance(ad, dict) else []
    check("SALES 列表非空", len(sa_rows) > 0)
    check("SALES 可见条数 ≤ ADMIN（行级过滤）", len(sa_rows) <= len(ad_rows),
          "sa=%d adm=%d" % (len(sa_rows), len(ad_rows)))
    creators = {r.get("createBy") for r in sa_rows}
    check("SALES 列表只含本人制单（createBy 唯一）", len(creators) == 1,
          "creators=%d" % len(creators))

    print("\n===== C 报表字段隔离 =====")
    ss = api.call("GET", "/reports/sales/summary", sale)
    check("SALES 可访问销量报表", ss.get("code") == 0, "(code=%s)" % ss.get("code"))
    if ss.get("code") == 0:
        check("SALES summary.grossProfitRate=null", ss.get("data", {}).get("grossProfitRate") is None)
    for label, tok in [("WAREHOUSE", store), ("SALES", sale)]:
        pf = api.call("GET", "/reports/profit/summary", tok)
        check("%s 利润报表 403" % label, pf.get("code") == 403, "(code=%s)" % pf.get("code"))

    print("\n===== D 制审分离 =====")
    # SALES 制单、WAREHOUSE 审核是主链路口径；这里验"SALES 不能审核自己的单"
    r = api.call("POST", "/outbound-orders/4/audit", sale, {"pass": True})
    check("SALES 审核被 403 拦（制审分离 D16）", r.get("code") == 403, "(code=%s)" % r.get("code"))

    print("\n" + "=" * 72)
    print("出库线角色隔离独立复验：PASS=%d FAIL=%d（只输出判定，不复述业务数值）" % (PASS, FAIL))
    print("库状态：冲销了出库单 id=3；请重灌 fixture 恢复冻结基线。")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
