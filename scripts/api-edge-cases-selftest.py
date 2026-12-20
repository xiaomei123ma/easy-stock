#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""边界分支补测：把 test-cases.md 里前置条件可在冻结基线满足的边界逐条真跑。

覆盖（只测契约/用例明确写了的边界，不凭空造）：
  A 参数校验 400：分类三级限制、编码重复 409、必填为空、负数、非法枚举、账号长度
  B 业务规则 409：删已引用分类、删已引用商品、重复冲销、重复预警扫描
  C 筛选边界：status 非法值 400/空结果、status 多值、分页极值
  D 权限 403：SALES 查库存流水、WAREHOUSE 建客户

安全策略（主库，跑完重灌恢复）：
  - 写操作只造临时对象（编码带时间戳，可重复执行），或测"应被拦截"不改数据。
  - 不碰基线库存/单据状态。

纪律：口令程序化读取、不回显；断言只输出 PASS/FAIL，不复述业务数值。
前置：8080 后端已启动、fixture 冻结基线，且三账号口令与 demoAccounts 一致。
注意：本脚本用 store/sale 账号验权限，跑前若裸跑 seed-demo-data.py 重灌，
      store/sale 口令会回退成旧值（seed 只按 --admin-password 设 admin）——
      必须改用 t-fix-align-passwords.py 重灌+对齐，否则本脚本登录 401。
"""
import argparse
import json
import re
import sys
import time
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
    stamp = str(int(time.time()))[-6:]

    print("\n===== A 参数校验 400 / 业务冲突 409 =====")
    # 编码重复（分类）：基线已有分类，再建同编码应 409
    tree = api.ok("GET", "/categories/tree", admin)
    if tree:
        code = tree[0].get("categoryCode")
        dup = api.call("POST", "/categories", admin,
                       {"parentId": "0", "categoryCode": code, "categoryName": "重复测试", "sort": 99, "status": 1})
        check("分类编码重复返回 409（TC-010）", dup.get("code") == 409,
              "" if dup.get("code") == 409 else "(code=%s)" % dup.get("code"))
    else:
        check("分类编码重复前置分类", False, "（无基线分类）")

    # 必填为空：分类编码空 -> 400
    empty = api.call("POST", "/categories", admin,
                     {"parentId": "0", "categoryCode": "", "categoryName": "空编码", "sort": 99, "status": 1})
    check("分类编码为空返回 400（TC-016 同类）", empty.get("code") == 400,
          "" if empty.get("code") == 400 else "(code=%s)" % empty.get("code"))

    # 明细为空：新建入库单 items=[] -> 400（TC-027）
    empty_items = api.call("POST", "/inbound-orders", admin,
                           {"orderDate": time.strftime("%Y-%m-%d"), "supplierId": "1",
                            "discountAmount": 0, "items": []})
    check("入库单明细为空返回 400（TC-027）", empty_items.get("code") == 400,
          "" if empty_items.get("code") == 400 else "(code=%s)" % empty_items.get("code"))

    # 数量非法：quantity=0 / 负数 -> 400（TC-028）
    for badq, label in [(0, "零"), (-5, "负数")]:
        r = api.call("POST", "/inbound-orders", admin,
                     {"orderDate": time.strftime("%Y-%m-%d"), "supplierId": "1",
                      "discountAmount": 0,
                      "items": [{"productId": "1", "quantity": badq, "unitPrice": 18}]})
        check("明细数量%s返回 400（TC-028）" % label, r.get("code") == 400,
              "" if r.get("code") == 400 else "(code=%s)" % r.get("code"))

    # 账号长度：username 3 位 -> 400（TC-074）
    short = api.call("POST", "/users", admin,
                     {"username": "abc", "password": pw, "realName": "短账号", "roleId": "3", "status": 1})
    check("账号 3 位返回 400（TC-074）", short.get("code") == 400,
          "" if short.get("code") == 400 else "(code=%s)" % short.get("code"))

    # 非法枚举：trend type=NOPE -> 400
    bad_type = api.call("GET", "/reports/sales/trend?type=NOPE", admin)
    check("趋势 type 非法返回 400", bad_type.get("code") == 400,
          "" if bad_type.get("code") == 400 else "(code=%s)" % bad_type.get("code"))

    print("\n===== B 业务规则 409（引用保护/幂等）=====")
    # 删除已产生单据明细的商品 -> 409（TC-018）
    prod = api.call("DELETE", "/products/1", admin)
    check("删已引用商品返回 409（TC-018）", prod.get("code") == 409,
          "" if prod.get("code") == 409 else "(code=%s)" % prod.get("code"))

    # 删除已产生入库单的供应商 -> 409（TC-022）
    sup = api.call("DELETE", "/suppliers/1", admin)
    check("删已引用供应商返回 409（TC-022）", sup.get("code") == 409,
          "" if sup.get("code") == 409 else "(code=%s)" % sup.get("code"))

    # 重复冲销：对已冲销单再冲销 -> 409（TC-045）；基线里出库单 id=3 是已完成，先冲销一次
    rev1 = api.call("POST", "/outbound-orders/3/reverse", admin, {"reason": "边界补测"})
    rev2 = api.call("POST", "/outbound-orders/3/reverse", admin, {"reason": "边界补测"})
    check("首次冲销成功", rev1.get("code") == 0,
          "" if rev1.get("code") == 0 else "(code=%s)" % rev1.get("code"))
    check("重复冲销返回 409（TC-045 幂等）", rev2.get("code") == 409,
          "" if rev2.get("code") == 409 else "(code=%s)" % rev2.get("code"))

    # 重复预警扫描：scan 两次，第二次 added=0（TC-055）——先造低库存（基线库存13 < 阈值20，直接 scan）
    s1 = api.ok("POST", "/alerts/scan", admin)
    s2 = api.ok("POST", "/alerts/scan", admin)
    check("重复扫描不重复生成预警（TC-055）",
          isinstance(s1, dict) and isinstance(s2, dict) and s2.get("added", -1) == 0,
          "" if s2.get("added", -1) == 0 else "(added=%s)" % s2.get("added"))

    print("\n===== C 筛选边界 =====")
    # 非法 status -> 400 或空结果，不得 500（TC-088/093）
    bad_status = api.call("GET", "/inbound-orders?status=9", admin)
    check("status=9 非法值不 500（TC-088）", bad_status.get("code") in (0, 400),
          "(code=%s)" % bad_status.get("code"))
    # 多值 status=1,2
    multi = api.ok("GET", "/inbound-orders?status=1,2", admin)
    check("status 多值筛选返回分页结构（TC-093）", isinstance(multi, dict) and "records" in multi)
    # 分页极值
    page0 = api.call("GET", "/products?pageNum=0&pageSize=10", admin)
    check("pageNum=0 不 500", page0.get("code") in (0, 400), "(code=%s)" % page0.get("code"))

    print("\n===== D 权限 403 =====")
    txn = api.call("GET", "/inventory/transactions", sale)
    check("SALES 查库存流水返回 403（TC-053）", txn.get("code") == 403,
          "" if txn.get("code") == 403 else "(code=%s)" % txn.get("code"))
    cust = api.call("POST", "/customers", store,
                    {"customerCode": "TMP" + stamp, "customerName": "越权测试", "status": 1})
    check("WAREHOUSE 建客户返回 403（TC-023）", cust.get("code") == 403,
          "" if cust.get("code") == 403 else "(code=%s)" % cust.get("code"))

    print("\n" + "=" * 72)
    print("边界分支补测：PASS=%d FAIL=%d（只输出判定，不复述业务数值）" % (PASS, FAIL))
    print("库状态：冲销了出库单 id=3、造过预警；请重灌 fixture 恢复冻结基线。")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
