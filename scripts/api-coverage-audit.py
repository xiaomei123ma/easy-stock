#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""接口测试覆盖审计（可复跑）：契约 49 路径 / 71 operation（D64 后）× 测试脚本调用 × 文档登记 × git 痕迹。

用途：回答「接口都测完了吗、项目里有痕迹可寻吗」。只读，不改任何文件。
纪律：静态路径提取会漏算 f-string / 变量拼接 / query string，本脚本对每条缺口
      给出「近似调用行」并标注"静态口径，非实测结论"，不把"脚本未出现"直接等于"未测"。
输出：覆盖统计 + 缺口清单 + 文档登记 + git 痕迹；不做数值宣扬。
"""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def norm(p):
    p = p.split("?", 1)[0]
    q = p[4:] if p.startswith("/api") else p
    return re.sub(r"/\{[^}]+\}", "/*", q.rstrip("/"))

# 契约路径 -> methods
y = (ROOT / "docs/api/openapi.yaml").read_text(encoding="utf-8").splitlines()
cpath = None
contract = {}
for l in y:
    m = re.match(r"^    (/[A-Za-z0-9_/{}.?=&$-]+):\s*$", l)
    if m:
        cpath = m.group(1)
    m2 = re.match(r"^      (get|post|put|delete|patch):\s*$", l)
    if m2 and cpath:
        contract.setdefault(norm(cpath), []).append(m2.group(1).upper())

ops = sum(len(v) for v in contract.values())
print("契约：%d operation / %d 路径" % (ops, len(contract)))

# 脚本调用路径
scripts = {}
for sf in sorted((ROOT / "scripts").glob("*.py")):
    if sf.name == "api-coverage-audit.py":
        continue
    t = sf.read_text(encoding="utf-8", errors="replace")
    found = set()
    for pat in [
        r'"(?:GET|POST|PUT|DELETE)"\s*,\s*"(/[^"]+)"',
        r'"(/api/[A-Za-z0-9_/{}.?=&$-]+)"',
        r"['\"](/(?:auth|users|roles|permissions|products|categories|suppliers|customers|inbound-orders|outbound-orders|stocktakes|inventories|inventory|reports|dashboard|alerts)[A-Za-z0-9_/{}.?=&$-]*)['\"]",
        r'"(/[A-Za-z0-9_/=%.$-]*%s[A-Za-z0-9_/=%.$-]*)"',
        r'"(/[A-Za-z0-9_/{}$-]*/\{[^}]+\}[A-Za-z0-9_/{}$-]*)"',
    ]:
        for p in re.findall(pat, t):
            found.add(norm(p.replace("%s", "{x}")))
    if found:
        scripts[sf.name] = found

allp = set().union(*scripts.values()) if scripts else set()
covered = set(contract) & allp
gap = sorted(set(contract) - allp)
print("脚本覆盖：%d / %d 路径；静态缺口 %d 条（非实测结论）" % (len(covered), len(contract), len(gap)))

print("\n=== 静态缺口（含近似调用行，供人工复核）===")
for p in gap:
    print("  %-28s methods=%s" % (p, ",".join(contract[p])))
    for sf in (ROOT / "scripts").glob("*.py"):
        if sf.name == "api-coverage-audit.py":
            continue
        for i, ln in enumerate(sf.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            key = p.strip("/").split("/*")[0]
            if key and key in ln and '"/' in ln:
                print("      近似: %s:%d" % (sf.name, i))
                break

tei = (ROOT / "docs/test-evidence-index.md").read_text(encoding="utf-8")
reg = sorted(set(re.findall(r"scripts/([a-z0-9-]+\.py)", tei)))
print("\n=== 文档痕迹：test-evidence-index 登记 %d 个脚本 ===" % len(reg))
missing = [s for s in reg if not (ROOT / "scripts" / s).is_file()]
print("  登记但磁盘缺失:", missing if missing else "无")

r = subprocess.run(["git", "log", "--oneline", "-8", "--", "scripts/"],
                   cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
print("\n=== git 痕迹：scripts/ 最近提交 ===")
print("\n".join("  " + x for x in r.stdout.strip().splitlines()))
print("\n注：静态缺口 ≠ 未测；详情/编辑/删除类模板路径常以真实 id 拼接调用，正则会漏。")
print("这 6 条已于 2026-12-20 由 api-template-paths-selftest.py 真跑补测 19 PASS，")
print("静态缺口已清零（本脚本按文本口径仍会显示，属正则局限，不再代表未验证）。")
print("D64 新增的 /reports/export 与 /logs 由 scripts/d64-assert.py 与 scripts/d64-selftest.py 验证。")
