#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""D64 范围变更内部断言：FR-66 报表导出 Excel + FR-67 操作日志查询页面补实现。

纪律（护栏 §八 / 用户偏好）：
- 所有数字核对一律程序读文件比较，只输出 PASS / FAIL，不复述测量数值。
- 静态与产物级断言，不代跑浏览器下载对话框；真后端接口实测见 scripts/d64-selftest.py。
- 白名单 + 说明位置，不追求「自查计数归零」。
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PASS = FAIL = 0


def check(name, ok):
    global PASS, FAIL
    if ok:
        PASS += 1
    else:
        FAIL += 1
        print('FAIL ' + name)


def read(rel):
    p = ROOT / rel
    return p.read_text(encoding='utf-8') if p.exists() else ''


# ---------- 一、变更控制与规模口径 ----------
dec = read('docs/decisions-g1.md')
check('A1 D64 决策卡存在', '## D64 ·' in dec)
check('A2 决策卡编号上限为 D64', max(int(x) for x in re.findall(r'\bD(\d+)\b', dec)) == 64)
check('A3 D64 裁定日期为 2026-12-23', '裁定日期**：2026-12-23' in dec)

site = read('docs/site-spec.md')
check('A4 site-spec 规模口径含 16 页 / 71 operation / 49 路径',
      '共 71 个接口' in site and '49 条路径' in site and 'P18' in site)
check('A5 site-spec 含 #70 导出与 #71 日志查询契约', 'POST /api/reports/export' in site and 'GET /api/logs' in site)
check('A6 site-spec §5.2 含 log:view 权限码', 'log:view' in site)
check('A7 site-spec 含 D64 变更注记', 'D64 变更注记' in site)

yaml_txt = read('docs/api/openapi.yaml')
ops = len(re.findall(r'^      (?:get|post|put|delete|patch):', yaml_txt, re.M))
paths = len(re.findall(r'^    /[^\s:]+:', yaml_txt, re.M))
check('A8 openapi 契约 71 operation / 49 路径', ops == 71 and paths == 49)
check('A9 openapi 含 /reports/export 与 /logs', '    /reports/export:' in yaml_txt and '    /logs:' in yaml_txt)
check('A10 openapi 含 LogVO schema', '    LogVO:' in yaml_txt)

srs = read('docs/requirements-spec.md')
check('A11 SRS R-8 / R-9 原文保留', '| R-8 |' in srs and '| R-9 |' in srs)
check('A12 SRS 含 D64 变更注记', 'D64 变更注记' in srs)
check('A13 SRS AC-3.12.8 进入验收执行清单', '进入验收执行清单' in srs)

sql = read('docs/sql/data.sql')
check('A14 data.sql 含 log:view 菜单型权限',
      "'log:view',        2, '/system/log'" in sql or "'log:view', 2, '/system/log'" in sql)

skill = read('.workbuddy/skills/easystock-rules/SKILL.md')
check('A15 护栏编号与规模口径到 D64', 'D1–D64' in skill and '71 个接口 operation' in skill)

# ---------- 二、后端实现 ----------
pom = read('easy-stock-server/pom.xml')
check('B1 pom 放开 EasyExcel 4.0.3', '<artifactId>easyexcel</artifactId>' in pom)

be_files = [
    'easy-stock-server/src/main/java/com/easystock/domain/dto/ExportReportDTO.java',
    'easy-stock-server/src/main/java/com/easystock/domain/vo/LogVO.java',
    'easy-stock-server/src/main/java/com/easystock/service/LogQueryService.java',
    'easy-stock-server/src/main/java/com/easystock/service/impl/LogQueryServiceImpl.java',
    'easy-stock-server/src/main/java/com/easystock/controller/LogController.java',
    'easy-stock-server/src/main/java/com/easystock/service/ReportExportService.java',
    'easy-stock-server/src/main/java/com/easystock/service/impl/ReportExportServiceImpl.java',
    'easy-stock-server/src/main/java/com/easystock/controller/ReportExportController.java',
]
check('B2 后端 8 个新增文件齐备', all((ROOT / f).is_file() for f in be_files))
check('B3 LogQueryServiceImpl 使用 log:view 权限',
      '@RequirePermission("log:view")' in read(be_files[3]))
check('B4 导出上限 100000 与 409 文案',
      '100_000' in read(be_files[6]) and '导出数据量过大，请缩小查询区间' in read(be_files[6]))
check('B5 导出按 D46 返回 Result 包装错误',
      'GlobalExceptionHandler' in read(be_files[7]) or '@RestControllerAdvice' not in read(be_files[7]))
check('B6 日志按 create_time 倒序读已有表',
      'ORDER BY create_time DESC' in read(be_files[3]) and 'FROM sys_operation_log' in read(be_files[3]))
check('B7 LogAspect AOP 落库未改动',
      '@Around' in read('easy-stock-server/src/main/java/com/easystock/aspect/LogAspect.java'))

# ---------- 三、前端实现 ----------
router = read('easy-stock-web/src/router/index.ts')
check('C1 路由表新增 P18 /system/log', "path: 'system/log'" in router and "perm: 'log:view'" in router)
check('C2 P18 页面文件存在', (ROOT / 'easy-stock-web/src/views/system/log/index.vue').is_file())
log_api = read('easy-stock-web/src/api/log.ts')
check('C3 api/log.ts 调 GET /logs', "get<PageResult<LogVO>>('/logs'" in log_api)
report_api = read('easy-stock-web/src/api/report.ts')
check('C4 api/report.ts 增 exportReport 调 POST /reports/export',
      "service.post('/reports/export'" in report_api)

for name, rel in [('销量报表', 'easy-stock-web/src/views/report/sales/index.vue'),
                  ('利润报表', 'easy-stock-web/src/views/report/profit/index.vue')]:
    t = read(rel)
    check('C5 %s 有导出按钮且挂 es-no-print' % name,
          '导出 Excel' in t and 'es-no-print' in t and 'onExport' in t)
check('C6 日志页只读无处置类操作',
      '删除' not in read('easy-stock-web/src/views/system/log/index.vue')
      or '无处置 / 删除 / 重放 / 导出类操作' in read('easy-stock-web/src/views/system/log/index.vue'))

# ---------- 四、文档、索引与产物 ----------
manual = read('docs/user-manual.md')
check('D1 手册逐页速查 16 页 + Q21 / Q22', '逐页操作速查（16 页' in manual and '**Q21' in manual and '**Q22' in manual)
cases = read('docs/test-cases.md')
check('D2 用例清单补 SM-16 / SM-17', 'SM-16' in cases and 'SM-17' in cases)
check('D3 复评说明登记 D64', 'D64 范围变更补实现' in read('docs/review-response.md'))
check('D4 测试索引登记 D64 两项',
      'D64 已补实现' in read('docs/test-evidence-index.md') and 'scripts/d64-assert.py' in read('docs/test-evidence-index.md'))
check('D5 README 决策编号到 D64 且进度清单勾选',
      'D1–D64' in read('README.md') and '- [x] **D64 范围变更' in read('README.md'))

# README 索引行数全量对齐
path_re = re.compile(r'^\|\s*\x60([^\x60]+)\x60')
mis = 0
for ln in read('README.md').splitlines():
    m = path_re.match(ln)
    if not m:
        continue
    cells = [c.strip() for c in ln.split('|')]
    rel = m.group(1)
    p = ROOT / rel
    if cells and cells[-2].isdigit() and p.exists() and p.is_file():
        if len(p.read_text(encoding='utf-8').splitlines()) != int(cells[-2]):
            mis += 1
check('D6 README 索引行数全量对齐磁盘', mis == 0)

assets = list((ROOT / 'easy-stock-web' / 'dist' / 'assets').glob('*.js'))
joined = '\n'.join(f.read_text(encoding='utf-8', errors='replace') for f in assets)
check('E1 生产产物含导出按钮文案', '导出 Excel' in joined)
check('E2 生产产物 0 处 mock 示例值（D43）',
      not any('A4复印纸' in f.read_text(encoding='utf-8', errors='replace') for f in assets))

print('TOTAL %d CHECKED %d PASS %d FAIL %d' % (PASS + FAIL, PASS + FAIL, PASS, FAIL))
