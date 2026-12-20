#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""模板路径补测：把审计脚本标出的 6 条 {id} 路径从「静态待复核」变成「真跑已验证」。

覆盖（api-coverage-audit.py 的 6 条静态缺口）：
  /categories/select              GET
  /categories/{id}                PUT, DELETE
  /products/{id}                  GET, PUT, DELETE
  /suppliers/{id}                 GET, PUT, DELETE
  /customers/{id}                 GET, PUT, DELETE
  /inbound-orders/{id}            GET, PUT, DELETE

安全策略（主库 easy_stock，跑完必须重灌恢复基线）：
  - 只读 GET：用冻结基线里现成的 id（从列表接口取），不改数据。
  - 写 PUT/DELETE：一律造临时对象再改/删，不碰基线对象；
    入库单的 PUT/DELETE 测「仅草稿可改删」的业务拦截（用已完成的 id=3，应 409），
    不改任何单据状态。
  - 删除类只删自己造的临时对象。

纪律：口令从 demoAccounts 读、不回显；断言只输出 PASS/FAIL，不复述业务数值。
前置：8080 后端已启动、fixture 处于冻结基线。
"""
import argparse
import json
import time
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


def first_id(api, token, path):
    data = api.ok("GET", path, token)
    rows = data.get("records", []) if isinstance(data, dict) else data
    return rows[0].get("id") if rows else None


def main():
    global PASS, FAIL
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8080/api")
    args = parser.parse_args()
    api = Api(args.base_url)
    admin = api.login("admin", read_demo_password())
    # 临时对象编码加时间戳，保证脚本可重复执行（逻辑删除不释放唯一键）
    stamp = str(int(time.time()))[-6:]

    print("\n===== 纯读 GET（用基线现成 id）=====")
    opts = api.ok("GET", "/categories/select", admin)
    check("GET /categories/select 返回数组", isinstance(opts, list))

    # /categories 只有 POST（新增），分类列表走 /categories/tree（树形数组，非分页）
    cat_tree = api.ok("GET", "/categories/tree", admin)
    cat_id = cat_tree[0].get("id") if isinstance(cat_tree, list) and cat_tree else None
    prod_id = first_id(api, admin, "/products?pageNum=1&pageSize=10")
    sup_id = first_id(api, admin, "/suppliers?pageNum=1&pageSize=10")
    cust_id = first_id(api, admin, "/customers?pageNum=1&pageSize=10")
    in_id = first_id(api, admin, "/inbound-orders?pageNum=1&pageSize=10")

    for label, pid, path in [
        ("商品详情", prod_id, "/products/%s"),
        ("供应商详情", sup_id, "/suppliers/%s"),
        ("客户详情", cust_id, "/customers/%s"),
        ("入库单详情", in_id, "/inbound-orders/%s"),
    ]:
        if pid is not None:
            d = api.ok("GET", path % pid, admin)
            check("GET %s 返回对象（%s）" % (path % "{id}", label), isinstance(d, dict))
        else:
            check("GET %s 有可用 id（%s）" % (path, label), False, "（基线无数据）")

    print("\n===== 写操作 PUT/DELETE（临时对象，不碰基线）=====")
    # 分类：造临时 -> PUT 改名 -> DELETE
    if cat_id is not None:
        c = api.call("POST", "/categories", admin,
                     {"parentId": "0", "categoryCode": "TMP_A" + stamp, "categoryName": "审计临时分类" + stamp, "sort": 99, "status": 1})
        check("造临时分类供 PUT/DELETE", c.get("code") == 0)
        tmp = c.get("data") if isinstance(c.get("data"), str) else None
        if tmp:
            u = api.call("PUT", "/categories/%s" % tmp, admin,
                         {"parentId": "0", "categoryCode": "TMP_A" + stamp, "categoryName": "审计临时改名" + stamp, "sort": 99, "status": 1})
            check("PUT /categories/{id} 改名成功", u.get("code") == 0)
            d = api.call("DELETE", "/categories/%s" % tmp, admin)
            check("DELETE /categories/{id} 成功", d.get("code") == 0)
        else:
            check("临时分类返回 id", False, "（无 id）")
    else:
        check("分类 PUT/DELETE 前置 id", False)

    # 商品：造临时 -> PUT 改名 -> DELETE
    p = api.call("POST", "/products", admin,
                 {"productCode": "TMPP" + stamp, "productName": "审计临时商品" + stamp, "categoryId": cat_id,
                  "unit": "箱", "purchasePrice": 1, "salePrice": 2, "minStock": 0, "status": 1})
    check("造临时商品供 PUT/DELETE", p.get("code") == 0)
    ptmp = p.get("data") if isinstance(p.get("data"), str) else None
    if ptmp:
        u = api.call("PUT", "/products/%s" % ptmp, admin,
                     {"productCode": "TMPP" + stamp, "productName": "审计临时商品改名" + stamp, "categoryId": cat_id,
                      "unit": "箱", "purchasePrice": 1, "salePrice": 2, "minStock": 0, "status": 1})
        check("PUT /products/{id} 改名成功", u.get("code") == 0)
        d = api.call("DELETE", "/products/%s" % ptmp, admin)
        check("DELETE /products/{id} 成功", d.get("code") == 0)
    else:
        check("临时商品返回 id", False, "（无 id）")

    # 供应商：造临时 -> PUT 改名 -> DELETE
    s = api.call("POST", "/suppliers", admin,
                 {"supplierCode": "TMPS" + stamp, "supplierName": "审计临时供应商" + stamp, "status": 1})
    check("造临时供应商供 PUT/DELETE", s.get("code") == 0)
    stmp = s.get("data") if isinstance(s.get("data"), str) else None
    if stmp:
        u = api.call("PUT", "/suppliers/%s" % stmp, admin,
                     {"supplierCode": "TMPS" + stamp, "supplierName": "审计临时供应商改名" + stamp, "status": 1})
        check("PUT /suppliers/{id} 改名成功", u.get("code") == 0)
        d = api.call("DELETE", "/suppliers/%s" % stmp, admin)
        check("DELETE /suppliers/{id} 成功", d.get("code") == 0)
    else:
        check("临时供应商返回 id", False, "（无 id）")

    # 客户：造临时 -> PUT 改名 -> DELETE
    c = api.call("POST", "/customers", admin,
                 {"customerCode": "TMPC" + stamp, "customerName": "审计临时客户" + stamp, "status": 1})
    check("造临时客户供 PUT/DELETE", c.get("code") == 0)
    ctmp = c.get("data") if isinstance(c.get("data"), str) else None
    if ctmp:
        u = api.call("PUT", "/customers/%s" % ctmp, admin,
                     {"customerCode": "TMPC" + stamp, "customerName": "审计临时客户改名" + stamp, "status": 1})
        check("PUT /customers/{id} 改名成功", u.get("code") == 0)
        d = api.call("DELETE", "/customers/%s" % ctmp, admin)
        check("DELETE /customers/{id} 成功", d.get("code") == 0)
    else:
        check("临时客户返回 id", False, "（无 id）")

    # 入库单：GET 已验证；PUT/DELETE 测「仅草稿可改删」业务拦截（用已完成单，应 409，不改数据）
    done = api.call("GET", "/inbound-orders?pageNum=1&pageSize=20&status=2", admin)
    done_rows = done.get("data", {}).get("records", []) if isinstance(done.get("data"), dict) else []
    done_id = done_rows[0].get("id") if done_rows else None
    if done_id:
        # 必须用完整 InboundDTO 才能走到 assertDraft 状态闸门；
        # 只传 remark 会先被参数校验 400 拦下，测不到"仅草稿可改"。
        detail = api.ok("GET", "/inbound-orders/%s" % done_id, admin)
        body = {
            "orderDate": detail.get("orderDate"),
            "supplierId": detail.get("supplierId"),
            "discountAmount": detail.get("discountAmount") or 0,
            "remark": "审计测试",
            "items": [
                {"productId": it.get("productId"), "quantity": it.get("quantity"),
                 "unitPrice": it.get("unitPrice")}
                for it in (detail.get("items") or [])
            ],
        }
        u = api.call("PUT", "/inbound-orders/%s" % done_id, admin, body)
        check("PUT /inbound-orders/{id} 已审核单被 409 拦（仅草稿可改）", u.get("code") == 409,
              "" if u.get("code") == 409 else "(code=%s)" % u.get("code"))
        d = api.call("DELETE", "/inbound-orders/%s" % done_id, admin)
        check("DELETE /inbound-orders/{id} 已审核单被 409 拦（仅草稿可删）", d.get("code") == 409)
    else:
        check("入库单 PUT/DELETE 前置已完成单", False, "（无 id）")

    print("\n" + "=" * 72)
    print("模板路径补测：PASS=%d FAIL=%d（只输出判定，不复述业务数值）" % (PASS, FAIL))
    print("库状态：造过临时分类/商品/供应商/客户并已删；请重灌 fixture 恢复冻结基线。")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
