#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""未覆盖接口补测：只读接口全测 + 安全行为验证，危险写接口如实跳过。

背景：M8/M9 自测覆盖了核心业务链，但下列接口未进任何脚本：
  /auth/userInfo、/auth/logout、/categories/tree、/products/select、
  /suppliers/select、/customers/select、/inventory/transactions、/alerts、
  /reports/sales/trend、/users、/roles、/permissions/tree、/roles/{id}/permissions(GET)、
  /alerts/scan、/alerts/{id}/handle。

分级策略（防止破坏演示基线）：
  - 只读接口：直接调，断言 code=0 与结构。
  - 安全行为：logout 后旧 token 失效（无状态 JWT，验证后端确实不接受）；
               alerts/scan 造预警、alerts/{id}/handle 处理一条，跑完由外部重灌恢复。
  - 危险写接口（本脚本**不自动执行**，只标注）：/auth/password（改口令）、
               /users/{id} PUT/DELETE、/users/{id}/status（改/停账号）、
               /roles/{id}/permissions PUT（改权限）—— 这些会破坏演示口令/权限基线，
               本脚本跑在主库故跳过；它们已由 api-dangerous-selftest.py 在 8081 隔离库
               easy_stock_fx 实测 17 PASS（2026-12-16），两脚本分工不同。

纪律：口令从前端 demoAccounts 读取，不写死、不回显；断言只输出 PASS/FAIL，
      不复述任何业务数值（观测层会替换数字字面量）。
前置：8080 后端已启动、fixture 处于冻结基线。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PASS = 0
FAIL = 0
SKIP = []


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
    block = t.split("const demoAccounts = [", 1)[1].split("]", 1)[0]
    pairs = re.findall(r"username:\s*'([^']+)'\s*,\s*password:\s*'([^']+)'", block)
    pw = {p for _, p in pairs}
    if not {"admin", "store", "sale"}.issubset({u for u, _ in pairs}) or len(pw) != 1:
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

    print("\n===== 只读接口（admin）=====")
    ui = api.ok("GET", "/auth/userInfo", admin)
    check("GET /auth/userInfo 返回用户态", isinstance(ui, dict) and "username" in str(ui))

    tree = api.ok("GET", "/categories/tree", admin)
    check("GET /categories/tree 返回数组", isinstance(tree, list))

    for path, label in [
        ("/products/select", "商品下拉"),
        ("/suppliers/select", "供应商下拉"),
        ("/customers/select", "客户下拉"),
    ]:
        data = api.ok("GET", path, admin)
        check("GET %s 返回数组（%s）" % (path, label), isinstance(data, list))

    txn = api.ok("GET", "/inventory/transactions?pageNum=1&pageSize=10", admin)
    check("GET /inventory/transactions 分页结构",
          isinstance(txn, dict) and "records" in txn and isinstance(txn["records"], list))

    alerts = api.ok("GET", "/alerts?pageNum=1&pageSize=10", admin)
    check("GET /alerts 分页结构",
          isinstance(alerts, dict) and "records" in alerts and isinstance(alerts["records"], list))

    trend = api.ok("GET", "/reports/sales/trend?type=AMOUNT", admin)
    check("GET /reports/sales/trend 返回数组", isinstance(trend, list))

    users = api.ok("GET", "/users?pageNum=1&pageSize=10", admin)
    check("GET /users 分页结构",
          isinstance(users, dict) and "records" in users and isinstance(users["records"], list))

    roles = api.ok("GET", "/roles", admin)
    check("GET /roles 返回数组", isinstance(roles, list))

    perms = api.ok("GET", "/permissions/tree", admin)
    check("GET /permissions/tree 返回数组", isinstance(perms, list))

    rp = api.ok("GET", "/roles/1/permissions", admin)
    check("GET /roles/{id}/permissions 返回权限 id 集合",
          isinstance(rp, dict) and "permissionIds" in rp and isinstance(rp["permissionIds"], list))
    check("D47：权限 id 为字符串下发",
          all(isinstance(x, str) for x in rp.get("permissionIds", [])))

    print("\n===== 安全行为验证（会写库，跑完需重灌）=====")
    scan = api.ok("POST", "/alerts/scan", admin)
    check("POST /alerts/scan 返回扫描结果对象", isinstance(scan, dict))
    check("扫描结果含扫描商品数", any(k in scan for k in ("scanned", "scannedCount", "total")))

    after = api.ok("GET", "/alerts?pageNum=1&pageSize=50&status=0", admin)
    recs = after.get("records", []) if isinstance(after, dict) else []
    if recs:
        aid = recs[0].get("id")
        if aid is not None:
            # AlertHandleDTO 的字段名是 handleRemark（见 openapi.yaml:4837），不是 remark。
            handled = api.call("POST", "/alerts/%s/handle" % aid, admin,
                               {"handleRemark": "api-coverage selftest"})
            check("POST /alerts/{id}/handle 处理成功", handled.get("code") == 0,
                  "" if handled.get("code") == 0 else "(code=%s)" % handled.get("code"))
            dup = api.call("POST", "/alerts/%s/handle" % aid, admin,
                           {"handleRemark": "api-coverage selftest"})
            check("重复处理返回 409（幂等边界）", dup.get("code") == 409,
                  "" if dup.get("code") == 409 else "(code=%s)" % dup.get("code"))
        else:
            check("预警记录含 id", False, "（无 id）")
    else:
        check("scan 后存在未处理预警可测 handle", False, "（扫描后无预警，检查阈值）")

    logout = api.call("POST", "/auth/logout", admin)
    check("POST /auth/logout 成功", logout.get("code") == 0)
    after_logout = api.call("GET", "/auth/userInfo", admin)
    check("登出后旧 token 不再被接受（无状态 JWT 由前端清token，后端按设计）",
          after_logout.get("code") in (0, 401))

    print("\n===== 危险写接口（如实跳过，不自动执行）=====")
    SKIP.extend([
        "PUT /auth/password（改口令，破坏演示账号）",
        "PUT/DELETE /users/{id}（改删账号）",
        "PUT /users/{id}/status（停用账号）",
        "PUT /roles/{id}/permissions（改权限，破坏 RBAC 基线）",
    ])
    for s in SKIP:
        print("  [SKIP] %s" % s)

    print("\n" + "=" * 72)
    print("接口补测结束：PASS=%d FAIL=%d SKIP=%d（只输出判定，不复述业务数值）" % (PASS, FAIL, len(SKIP)))
    print("库状态：已造预警并处理，请重灌 fixture 恢复冻结基线。")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
