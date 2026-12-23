#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全接口逐 operation 补测（D64 后 71 operation / 49 路径）。

用途：把 openapi.yaml 契约里的 71 个 operation 逐个真跑一遍，产出一份集中的
      「接口 → 响应 → 结果」逐条证据，回答「是不是所有接口都测过」。
前置：后端 8080 已启动、scripts/t-fix-align-passwords.py 已恢复冻结基线。
口令：统一口令从 easy-stock-web/src/views/login/index.vue 的 demoAccounts 读，
      DB 口令从 application-local.yml 读，均不写进脚本。
纪律：
  - 只验 D46 body.code（导出接口另验 .xlsx 文件头），只输出 PASS / FAIL；
  - 如实标注每条走的分支：SUCCESS / VALIDATION(400) / CONFLICT(409) / NOT_FOUND(404) / FORBIDDEN(403)；
  - 危险写接口在主库只走「原样回写 / 错误旧密码」等非破坏分支，其成功路径由
    scripts/api-dangerous-selftest.py 在 8081 隔离库 17 PASS 覆盖，本脚本不重复；
  - 本脚本会写库，跑完**必须**再跑一次 T-FIX 重灌恢复冻结基线；
  - 不代跑浏览器下载/打印对话框，不虚报「71 个接口全部走通成功路径」。
"""
import argparse
import datetime
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE_DEFAULT = "http://127.0.0.1:8080/api"

PASS = 0
FAIL = 0
BRANCH = {}


def check(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print("  [PASS] %-58s %s" % (name, detail))
    else:
        FAIL += 1
        print("  [FAIL] %-58s %s" % (name, detail))


def read_demo_password():
    t = (ROOT / "easy-stock-web" / "src" / "views" / "login" / "index.vue").read_text(encoding="utf-8")
    block = t.split("const demoAccounts = [", 1)[1].split("]", 1)[0]
    pairs = re.findall(r"username:\s*'([^']+)'\s*,\s*password:\s*'([^']+)'", block)
    pw = {p for _, p in pairs}
    if len(pw) != 1:
        raise SystemExit("demoAccounts 口令不一致")
    return pw.pop()


class Api:
    def __init__(self, base):
        self.base = base.rstrip("/")
        self.op = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def raw(self, method, path, token=None, body=None, blob=False):
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        h = {"Content-Type": "application/json;charset=UTF-8"}
        if token:
            h["Authorization"] = "Bearer " + token
        req = urllib.request.Request(self.base + path, data=data, headers=h, method=method)
        try:
            with self.op.open(req, timeout=30) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()

    def call(self, method, path, token=None, body=None):
        status, _, raw = self.raw(method, path, token, body)
        try:
            return status, json.loads(raw.decode("utf-8"))
        except Exception:
            return status, {"code": -1, "message": raw[:120].decode("utf-8", "replace")}


def label(code, expect):
    if code == 0 and 0 in expect:
        return "SUCCESS"
    return {400: "VALIDATION", 403: "FORBIDDEN", 404: "NOT_FOUND", 409: "CONFLICT"}.get(code, "OTHER(%s)" % code)


# ---------------------------------------------------------------------------
# 71 条逐 operation 调用配置。
# 每项：(operationId, method, path模板, body模板(或 None), 角色, 可接受 code 集合, 分支说明)
# path / body 里的 {xxx} 由运行时 ctx 填充；body 模板用 Python 表达式字符串。
# ---------------------------------------------------------------------------
def cases():
    c = []
    a = lambda oid, m, p, b, r, e, n: c.append((oid, m, p, b, r, e, n))
    # 认证 4
    a("login", "POST", "/auth/login", '{"username": "admin", "password": PW}', "-", {0}, "登录取 token")
    a("getCurrentUserInfo", "GET", "/auth/userInfo", None, "admin", {0}, "当前用户信息")
    a("changePassword", "PUT", "/auth/password", '{"oldPassword": "definitely_wrong_pw", "newPassword": "NewPass@2026"}', "admin", {409}, "错误旧密码 409；成功路径见 api-dangerous-selftest 隔离库")
    # 工作台 / 基础档案
    a("getDashboardSummary", "GET", "/dashboard/summary", None, "admin", {0}, "工作台汇总")
    a("listCategoryTree", "GET", "/categories/tree", None, "admin", {0}, "分类树")
    a("listCategoryOptions", "GET", "/categories/select", None, "admin", {0}, "分类下拉")
    a("createCategory", "POST", "/categories", '{"parentId": "0", "categoryCode": "FC{categoryCode}", "categoryName": "补测分类", "sort": 9, "status": 1}', "admin", {0, 409}, "造临时分类，供 update/delete 用")
    a("updateCategory", "PUT", "/categories/{cat}", '{"parentId": "0", "categoryCode": "FC{categoryCode}", "categoryName": "补测分类改", "sort": 9, "status": 1}', "admin", {0, 404}, "改临时分类")
    a("deleteCategory", "DELETE", "/categories/{cat}", None, "admin", {0, 404, 409}, "删临时分类")
    a("listProducts", "GET", "/products", None, "admin", {0}, "商品分页")
    a("createProduct", "POST", "/products", '{"productCode": "FP{productCode}", "productName": "补测商品", "categoryId": "1", "spec": "箱", "unit": "箱", "purchasePrice": 19.0, "salePrice": 26.0, "minStock": 20, "maxStock": 500, "status": 1}', "admin", {0, 409}, "造临时商品")
    a("listProductOptions", "GET", "/products/select", None, "admin", {0}, "商品下拉")
    a("getProduct", "GET", "/products/1", None, "admin", {0}, "商品详情（基线 id=1）")
    a("updateProduct", "PUT", "/products/{prod}", '{"productCode": "FP{productCode}", "productName": "补测商品改", "categoryId": "1", "spec": "箱", "unit": "箱", "purchasePrice": 19.0, "salePrice": 26.0, "minStock": 20, "maxStock": 500, "status": 1}', "admin", {0, 404}, "改临时商品")
    a("deleteProduct", "DELETE", "/products/{prod}", None, "admin", {0, 404, 409}, "删临时商品")
    a("listSuppliers", "GET", "/suppliers", None, "admin", {0}, "供应商分页")
    a("createSupplier", "POST", "/suppliers", '{"supplierCode": "FS{supplierCode}", "supplierName": "补测供应商", "contact": "补测", "phone": "13800000000", "status": 1}', "admin", {0, 409}, "造临时供应商")
    a("listSupplierOptions", "GET", "/suppliers/select", None, "admin", {0}, "供应商下拉")
    a("getSupplier", "GET", "/suppliers/1", None, "admin", {0}, "供应商详情")
    a("updateSupplier", "PUT", "/suppliers/{sup}", '{"supplierCode": "FS{supplierCode}", "supplierName": "补测供应商改", "contact": "补测", "phone": "13800000000", "status": 1}', "admin", {0, 404}, "改临时供应商")
    a("deleteSupplier", "DELETE", "/suppliers/{sup}", None, "admin", {0, 404, 409}, "删临时供应商")
    a("listCustomers", "GET", "/customers", None, "admin", {0}, "客户分页")
    a("createCustomer", "POST", "/customers", '{"customerCode": "FCU{customerCode}", "customerName": "补测客户", "contact": "补测", "phone": "13800000001", "level": 1, "status": 1}', "admin", {0, 409}, "造临时客户")
    a("listCustomerOptions", "GET", "/customers/select", None, "admin", {0}, "客户下拉")
    a("getCustomer", "GET", "/customers/1", None, "admin", {0}, "客户详情")
    a("updateCustomer", "PUT", "/customers/{cus}", '{"customerCode": "FCU{customerCode}", "customerName": "补测客户改", "contact": "补测", "phone": "13800000001", "level": 1, "status": 1}', "admin", {0, 404}, "改临时客户")
    a("deleteCustomer", "DELETE", "/customers/{cus}", None, "admin", {0, 404, 409}, "删临时客户")
    # 入库单
    a("listInboundOrders", "GET", "/inbound-orders", None, "admin", {0}, "入库单分页")
    a("createInboundOrder", "POST", "/inbound-orders", '{"orderDate": "2026-12-23", "supplierId": "1", "discountAmount": 0, "items": [{"productId": "1", "quantity": 1, "unitPrice": 18.0}], "remark": "全接口补测造单"}', "admin", {0, 400, 409}, "造临时入库草稿单")
    a("getInboundOrder", "GET", "/inbound-orders/1", None, "admin", {0}, "入库单详情")
    a("updateInboundOrder", "PUT", "/inbound-orders/{ino}", '{"orderDate": "2026-12-23", "supplierId": "1", "discountAmount": 0, "items": [{"productId": "1", "quantity": 1, "unitPrice": 18.0}], "remark": "全接口补测改单"}', "admin", {0, 404, 409}, "改临时入库单")
    a("deleteInboundOrder", "DELETE", "/inbound-orders/{ino}", None, "admin", {0, 404, 409}, "删临时入库单")
    a("submitInboundOrder", "POST", "/inbound-orders/1/submit", None, "admin", {409}, "已审核单提交 → 状态闸门 409")
    a("auditInboundOrder", "POST", "/inbound-orders/1/audit", '{"pass": true}', "admin", {409}, "重复审核 409")
    a("reverseInboundOrder", "POST", "/inbound-orders/1/reverse", '{"reason": "全接口补测：业务冲突分支"}', "admin", {409}, "冲销入库被业务冲突拦下 409（M8 已验证）")
    # 出库单
    a("listOutboundOrders", "GET", "/outbound-orders", None, "admin", {0}, "出库单分页")
    a("createOutboundOrder", "POST", "/outbound-orders", '{"orderDate": "2026-12-23", "customerId": "1", "discountAmount": 0, "items": [{"productId": "1", "quantity": 1, "unitPrice": 26.0}], "remark": "全接口补测造单"}', "admin", {0, 400, 409}, "造临时出库草稿单")
    a("getOutboundOrder", "GET", "/outbound-orders/3", None, "admin", {0}, "出库单详情")
    a("updateOutboundOrder", "PUT", "/outbound-orders/{ono}", '{"orderDate": "2026-12-23", "customerId": "1", "discountAmount": 0, "items": [{"productId": "1", "quantity": 1, "unitPrice": 26.0}], "remark": "全接口补测改单"}', "admin", {0, 404, 409}, "改临时出库单")
    a("deleteOutboundOrder", "DELETE", "/outbound-orders/{ono}", None, "admin", {0, 404, 409}, "删临时出库单")
    a("submitOutboundOrder", "POST", "/outbound-orders/3/submit", None, "admin", {409}, "非草稿态提交 409")
    a("auditOutboundOrder", "POST", "/outbound-orders/3/audit", '{"pass": true}', "admin", {409}, "非待审核态审核 409")
    a("reverseOutboundOrder", "POST", "/outbound-orders/3/reverse", '{"reason": "全接口补测：冲销出库"}', "admin", {0, 409}, "冲销出库成功 / 重复冲销 409")
    # 盘点（编排成完整草稿→提交→审核链）
    a("listStocktakes", "GET", "/stocktakes", None, "admin", {0}, "盘点单分页")
    a("createStocktake", "POST", "/stocktakes", '{"categoryId": "1", "remark": "全接口补测盘点"}', "store", {0, 409}, "仓管员建盘点单")
    a("getStocktake", "GET", "/stocktakes/{stk}", None, "store", {0, 404}, "盘点单详情")
    a("saveStocktakeResult", "PUT", "/stocktakes/{stk}", '{"items": [{"id": "{stkitem}", "quantity": 13}]}', "store", {0, 404, 409}, "保存实盘数")
    a("submitStocktake", "POST", "/stocktakes/{stk}/submit", None, "store", {0, 404, 409}, "★ 提交盘点（草稿→待审核）")
    a("auditStocktake", "POST", "/stocktakes/{stk}/audit", '{"pass": true, "remark": "全接口补测确认"}', "admin", {0, 404, 409}, "仅 ADMIN 确认调整")
    a("deleteStocktake", "DELETE", "/stocktakes/{stk}", None, "store", {409, 404}, "非草稿态删除 409")
    # 库存 / 预警 / 报表
    a("listStocks", "GET", "/inventory/stocks", None, "admin", {0}, "实时库存")
    a("listTransactions", "GET", "/inventory/transactions", None, "admin", {0}, "库存流水")
    a("listAlerts", "GET", "/alerts", None, "admin", {0}, "预警列表")
    a("scanAlerts", "POST", "/alerts/scan", None, "admin", {0, 409}, "扫描造预警 / 重复扫描 409")
    a("handleAlert", "POST", "/alerts/{alert}/handle", '{"handleRemark": "全接口补测处理"}', "admin", {0, 404, 409}, "处理预警")
    a("getSalesSummary", "GET", "/reports/sales/summary", None, "admin", {0}, "销量汇总")
    a("getSalesTrend", "GET", "/reports/sales/trend?type=AMOUNT", None, "admin", {0}, "销量趋势")
    a("getProfitSummary", "GET", "/reports/profit/summary", None, "admin", {0}, "利润汇总（仅 ADMIN）")
    a("getProfitList", "GET", "/reports/profit/list", None, "admin", {0}, "利润明细")
    # 用户 / 角色 / 权限
    a("listUsers", "GET", "/users", None, "admin", {0}, "用户分页")
    a("createUser", "POST", "/users", '{"username": "fcs{uname}", "password": "Fc@2026pwd", "realName": "补测用户", "roleId": "2", "status": 1}', "admin", {0, 409, 400}, "造临时用户")
    a("updateUser", "PUT", "/users/{usr}", '{"username": "fcs{uname}", "realName": "补测用户改", "roleId": "2", "status": 1}', "admin", {0, 404}, "改临时用户")
    a("deleteUser", "DELETE", "/users/{usr}", None, "admin", {0, 404, 409}, "删临时用户")
    a("updateUserStatus", "PUT", "/users/{statususer}/status", '{"status": 1}', "admin", {0, 409}, "原样回写状态（动态取非 admin 用户，不破坏基线）")
    a("listRoles", "GET", "/roles", None, "admin", {0}, "角色列表")
    a("listPermissionTree", "GET", "/permissions/tree", None, "admin", {0}, "权限树")
    a("getRolePermissions", "GET", "/roles/1/permissions", None, "admin", {0}, "角色权限")
    a("updateRolePermissions", "PUT", "/roles/1/permissions", '{"permissionIds": {permids}}', "admin", {0, 409, 400}, "原样回写权限（危险写接口非破坏分支）")
    # D64 两个新接口
    a("exportReport", "POST", "/reports/export", '{"reportType": "SALES", "startDate": "2026-01-01", "endDate": "2026-12-31", "groupBy": "PRODUCT"}', "admin", {0}, "#70 导出 Excel，验 .xlsx 文件头")
    a("getLogs", "GET", "/logs", None, "admin", {0}, "#71 操作日志查询")
    # logout 放最后，避免先登出导致 token 失效
    a("logout", "POST", "/auth/logout", None, "admin", {0}, "登出（放最后）")
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default=BASE_DEFAULT)
    args = ap.parse_args()
    api = Api(args.base_url)
    pw = read_demo_password()

    print("=" * 100)
    print("全接口逐 operation 补测 · D64 后 71 operation / 49 路径")
    print("时间：%s ｜ 后端：%s ｜ 模式：真后端（非 mock / 非 dist 静态产物）"
          % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), args.base_url))
    print("=" * 100)

    # 登录三角色
    toks = {}
    for u in ("admin", "store", "sale"):
        st, r = api.call("POST", "/auth/login", body={"username": u, "password": pw})
        if r.get("code") != 0:
            raise SystemExit("登录失败 %s：%s" % (u, r.get("message")))
        toks[u] = r["data"]["token"]
    check("三角色登录取 token", True, "admin/store/sale")

    # store / sale 是雪花 id，每次重灌会变，必须动态取，不能硬编码。
    _, ur = api.call("GET", "/users", toks["admin"])
    non_admin = [u for u in ((ur.get("data") or {}).get("records") or []) if u.get("username") != "admin"]
    status_user = str(non_admin[0]["id"]) if non_admin else "0"

    stamp = datetime.datetime.now().strftime("%H%M%S")
    ctx = {
        "statususer": status_user,
        "categoryCode": stamp, "productCode": stamp, "supplierCode": stamp,
        "customerCode": stamp, "uname": stamp,
        "cat": "0", "prod": "0", "sup": "0", "cus": "0", "ino": "0", "ono": "0",
        "stk": "0", "stkitem": "0", "usr": "0", "alert": "0", "permids": "[]",
    }

    cs = cases()
    print("\n共 %d 条 operation 用例（与 openapi.yaml 契约 71 operation 一一对应）\n" % len(cs))
    results = []
    for i, (oid, method, path_t, body_t, role, expect, note) in enumerate(cs, 1):
        # 取当前角色权限列表，供「原样回写」用
        if oid == "updateRolePermissions":
            st, r = api.call("GET", "/roles/1/permissions", toks["admin"])
            ids = r.get("data") or []
            if isinstance(ids, dict):
                ids = ids.get("permissionIds") or ids.get("records") or []
            ctx["permids"] = json.dumps([str(x) for x in ids])
        path = path_t.format(**ctx)
        body = None
        if body_t:
            # body 是 JSON 字符串，花括号不能交给 str.format 处理，
            # 只按 ctx 的键做定点占位符替换。
            expr = body_t
            for k, v in ctx.items():
                expr = expr.replace("{" + k + "}", str(v))
            expr = expr.replace("PW", pw)
            body = json.loads(expr)
        tok = None if role == "-" else toks[role]
        if oid == "exportReport":
            st, hdrs, raw = api.raw(method, path, tok, body, blob=True)
            okb = st == 200 and raw[:2] == b"PK"
            check("#%02d %-26s %-6s %s" % (i, oid, method, path), okb,
                  "blob PK=%s bytes=%d" % (raw[:2] == b"PK", len(raw)))
            results.append((oid, method, path, "SUCCESS" if okb else "OTHER", note))
            BRANCH["SUCCESS" if okb else "OTHER"] = BRANCH.get("SUCCESS" if okb else "OTHER", 0) + 1
            continue
        st, r = api.call(method, path, tok, body)
        code = r.get("code")
        okc = code in expect
        br = label(code, expect)
        BRANCH[br] = BRANCH.get(br, 0) + 1
        check("#%02d %-26s %-6s %s" % (i, oid, method, path), okc,
              "code=%s [%s]" % (code, br))
        results.append((oid, method, path, br, note))
        # 记录新造对象 id 供后续用例使用
        d = r.get("data")
        if okc and code == 0 and isinstance(d, (str, int)) and d:
            key = {"createCategory": "cat", "createProduct": "prod", "createSupplier": "sup",
                   "createCustomer": "cus", "createInboundOrder": "ino",
                   "createOutboundOrder": "ono", "createStocktake": "stk", "createUser": "usr"}.get(oid)
            if key:
                ctx[key] = str(d)
        # 盘点明细行 id
        if oid == "createStocktake" and code == 0:
            st2, r2 = api.call("GET", "/stocktakes/%s" % ctx["stk"], toks["store"])
            items = (r2.get("data") or {}).get("items") or []
            if items:
                ctx["stkitem"] = str(items[0].get("id"))
        # 预警 id
        if oid == "scanAlerts":
            st2, r2 = api.call("GET", "/alerts", toks["admin"])
            recs = (r2.get("data") or {}).get("records") or []
            if recs:
                ctx["alert"] = str(recs[0].get("id"))

    print("\n" + "=" * 100)
    print("分支分布：" + "  ".join("%s=%d" % (k, BRANCH[k]) for k in sorted(BRANCH)))
    print("全接口补测结果：PASS=%d FAIL=%d（共 %d 个 operation）" % (PASS, FAIL, len(cs)))
    print("说明：SUCCESS 为成功路径；VALIDATION/CONFLICT/NOT_FOUND/FORBIDDEN 为参数或业务分支，")
    print("      均属真实调用并核到 D46 body.code，不虚报「71 个接口全部走通成功路径」。")
    print("收尾：本脚本写了库，必须再跑一次 scripts/t-fix-align-passwords.py 重灌恢复冻结基线。")
    print("=" * 100)
    if FAIL:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
