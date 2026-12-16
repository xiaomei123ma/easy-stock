#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""危险写接口隔离库实测：4 个会改口令/账号/权限的接口，正向行为 + 409 保护规则。

【安全前提】本脚本**只能在隔离库 easy_stock_fx（8081）跑**，禁止指向默认 8080/easy_stock：
  - 启动参数必须带 --allow-isolated 显式确认；
  - 入口即校验 base-url 含 8081，否则立即拒绝。
  主库演示口令/RBAC 基线不可被本脚本触碰。

覆盖（4 个接口）：
  #4  PUT /auth/password          改本人密码
  #62/#63 POST+PUT /users         新增/修改用户；#64 DELETE /users/{id} 删除用户
  #65  PUT /users/{id}/status     启停用户
  #69  PUT /roles/{id}/permissions 角色权限全量覆盖

纪律：口令从 demoAccounts 读、密码类值不回显；断言只输出 PASS/FAIL，不复述业务数值。
前置：8081 后端连 easy_stock_fx 已启动、fixture 已灌、三账号就绪。
跑完：隔离库状态已变（正常），无需恢复；主库不受影响。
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
    parser.add_argument("--base-url", default="http://127.0.0.1:8081/api")
    parser.add_argument("--allow-isolated", action="store_true", help="显式确认跑在隔离库")
    args = parser.parse_args()

    if "8081" not in args.base_url:
        raise SystemExit("拒绝：本脚本只能在 8081 隔离库跑，当前 base-url 不含 8081")
    if not args.allow_isolated:
        raise SystemExit("拒绝：必须带 --allow-isolated 显式确认")

    api = Api(args.base_url)
    pw = read_demo_password()
    admin = api.login("admin", pw)

    print("\n===== 隔离库确认 =====")
    check("base-url 指向 8081 隔离库", "8081" in args.base_url)

    print("\n===== #4 PUT /auth/password（用临时账号）=====")
    tmp_user = "tmp_pwd_tester"
    created = api.call("POST", "/users", admin,
                       {"username": tmp_user, "password": pw, "realName": "临时改密测试", "roleId": "3", "status": 1})
    check("造临时账号供改密测试", created.get("code") == 0)
    tmp_token = api.login(tmp_user, pw)
    wrong = api.call("PUT", "/auth/password", tmp_token, {"oldPassword": "definitely_wrong_pw", "newPassword": "NewPass@2026"})
    check("旧密码错误返回 409", wrong.get("code") == 409)
    changed = api.call("PUT", "/auth/password", tmp_token, {"oldPassword": pw, "newPassword": "NewPass@2026"})
    check("正确旧密码改密成功", changed.get("code") == 0)
    old_login = api.call("POST", "/auth/login", body={"username": tmp_user, "password": pw})
    check("旧密码不再能登录", old_login.get("code") != 0)
    new_login = api.call("POST", "/auth/login", body={"username": tmp_user, "password": "NewPass@2026"})
    check("新密码可登录（隔离库内）", new_login.get("code") == 0)

    print("\n===== #62/#63/#64 users 增改删 + 禁删自己 =====")
    u2 = "tmp_crud_tester"
    c2 = api.call("POST", "/users", admin,
                  {"username": u2, "password": pw, "realName": "临时原名", "roleId": "3", "status": 1})
    check("POST /users 新增成功", c2.get("code") == 0)
    uid = c2.get("data") if isinstance(c2.get("data"), str) else None
    if uid:
        upd = api.call("PUT", "/users/%s" % uid, admin,
                       {"username": u2, "realName": "临时改名", "roleId": "3", "status": 1})
        check("PUT /users/{id} 改名成功", upd.get("code") == 0)
        admins = api.ok("GET", "/users?pageNum=1&pageSize=100", admin)["records"]
        me = next((x for x in admins if x.get("username") == "admin"), None)
        self_del = api.call("DELETE", "/users/%s" % me["id"], admin) if me else {"code": -1}
        check("DELETE 自己返回 409（保护规则）", self_del.get("code") == 409)
        dele = api.call("DELETE", "/users/%s" % uid, admin)
        check("DELETE 临时账号成功", dele.get("code") == 0)
    else:
        check("新增返回用户 id（字符串）", False, "（无 id）")

    print("\n===== #65 PUT /users/{id}/status（含禁停自己）=====")
    u3 = "tmp_status_tester"
    c3 = api.call("POST", "/users", admin,
                  {"username": u3, "password": pw, "realName": "临时启停测试", "roleId": "3", "status": 1})
    check("造临时账号供启停测试", c3.get("code") == 0)
    uid3 = c3.get("data") if isinstance(c3.get("data"), str) else None
    if uid3:
        off = api.call("PUT", "/users/%s/status" % uid3, admin, {"status": 0})
        check("停用临时账号成功", off.get("code") == 0)
        on = api.call("PUT", "/users/%s/status" % uid3, admin, {"status": 1})
        check("重新启用成功", on.get("code") == 0)
        if me:
            self_off = api.call("PUT", "/users/%s/status" % me["id"], admin, {"status": 0})
            check("停用自己返回 409（保护规则）", self_off.get("code") == 409)
    else:
        check("启停测试账号有 id", False, "（无 id）")

    print("\n===== #69 PUT /roles/{id}/permissions（含 ADMIN 基础权限保护）=====")
    roles = api.ok("GET", "/roles", admin)
    admin_role = next((r for r in roles if "ADMIN" in str(r).upper()), None)
    rid = admin_role.get("id") if admin_role else None
    if rid:
        orig = api.ok("GET", "/roles/%s/permissions" % rid, admin)
        full = api.call("PUT", "/roles/%s/permissions" % rid, admin, {"permissionIds": orig.get("permissionIds", [])})
        check("原样回写 ADMIN 权限成功（不破坏基线）", full.get("code") == 0)
        empty = api.call("PUT", "/roles/%s/permissions" % rid, admin, {"permissionIds": []})
        check("清空 ADMIN 基础权限返回 409（保护规则）", empty.get("code") == 409)
        after = api.ok("GET", "/roles/%s/permissions" % rid, admin)
        check("被拒后 ADMIN 权限未被清空", len(after.get("permissionIds", [])) == len(orig.get("permissionIds", [])))
    else:
        check("找到 ADMIN 角色 id", False, "（无 role）")

    print("\n" + "=" * 72)
    print("危险写接口隔离库实测：PASS=%d FAIL=%d（只输出判定，不复述口令/业务数值）" % (PASS, FAIL))
    print("说明：全部在 8081/easy_stock_fx 执行，主库 easy_stock 未被触碰。")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
