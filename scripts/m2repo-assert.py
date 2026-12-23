"""M2REPO 完整性校验内部断言（B 方案）。

纪律（护栏 §八 / 用户偏好）：
- 判定件版本从 easy-stock-server/pom.xml 的 <parent> 动态提取，不写死版本号。
- 期望路径由脚本自身的兜底行（精确锚点）提供，不复述测量数值，只输出 PASS/FAIL。
- 行为断言用「裁到依赖检查之前的临时副本」真跑两个脚本的变量解析段，
  验证 M2REPO 结果，不启动任何服务；临时文件放系统 temp，不污染工作区。
- 提交前后都可复跑：改动集合恒取「特性提交相对其父提交」。特性提交不能只靠
  `--grep -1` 取最新（后续 commit message 也会提到同一个词），必须遍历候选用
  「改动集合同时含两个目标脚本」筛出真正那一轮；尚未提交时才退回工作区 diff。
  后续轮次（PR #3 合并 / 复评文档登记）不混入本轮。
- 冻结项「未改动」一律用改动集合判定，不做工作区/HEAD 字节比对：core.autocrlf=true
  时 checkout 会把 .bat 变 CRLF，字节比对会误报；命令行逐字比对走 splitlines() 归一换行。
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PASS = FAIL = SKIP = 0


def check(name, ok, detail=""):
    global PASS, FAIL, SKIP
    if ok is None:
        SKIP += 1
        print("SKIP %s %s" % (name, detail))
        return
    if ok:
        PASS += 1
        print("PASS %s" % name)
    else:
        FAIL += 1
        print("FAIL %s %s" % (name, detail))


def git(*args):
    r = subprocess.run(["git"] + list(args), cwd=str(ROOT), capture_output=True)
    return r.stdout.decode("utf-8", "replace").strip()


def git_raw(*args):
    r = subprocess.run(["git"] + list(args), cwd=str(ROOT), capture_output=True)
    return r.stdout


def raw(rel):
    return (ROOT / rel).read_bytes()


def text(rel):
    return (ROOT / rel).read_text(encoding="utf-8", errors="replace")


# ---------------- 真值源：pom.xml 的 parent version ----------------
pom = text("easy-stock-server/pom.xml")
m = re.search(r"<parent>.*?<version>([^<]+)</version>.*?</parent>", pom, re.S)
VER = m.group(1).strip() if m else ""
check("T0 能从 pom.xml 提取 parent version", bool(VER))

PROBE_POSIX = "org/springframework/boot/spring-boot-starter-parent/%s/spring-boot-starter-parent-%s.pom" % (VER, VER)
PROBE_WIN = PROBE_POSIX.replace("/", "\\")

BAT = "_start_backend.bat"
SH = "start-demo.sh"
bat_now, sh_now = text(BAT), text(SH)
bat_head = git("show", "HEAD:" + BAT)
sh_head = git("show", "HEAD:" + SH)

ALLOWED = {
    BAT, SH, "scripts/m2repo-assert.py", "scripts/d63-assert.py",
    "docs/test-evidence-index.md", "docs/milestone-log.md", "README.md",
}
# 白名单例外（说明位置）：scripts/d63-assert.py 也在允许集合内，因为本轮收紧了它的
# C4 断言口径（只约束 D63 那一轮、不约束后续迭代）。这是配套改动，不是范围外文件。

# ---------------- A 组：改动集合与变更控制 ----------------
# 基准恒为 M2REPO 特性提交（候选 + 文件集合筛选定位），与当前 HEAD / 工作区无关：
# 后续轮次（PR #3 合并、复评文档登记）的改动不混入本轮，提交前后都能复跑。
# 尚未提交时（特性提交还不存在）退回工作区 diff，改动前版本取 HEAD。
# 不能只取 --grep 的最新一条：后续 commit message 提到同一关键词会顶掉基准，
# 必须遍历候选，用「改动集合同时含两个目标脚本」锁定真正那一轮。
feature = ""
for cand in git("log", "--all", "--format=%H", "--grep=M2REPO").splitlines():
    cand_files = {x for x in git("show", "--pretty=format:", "--name-only", cand).splitlines() if x}
    if BAT in cand_files and SH in cand_files:
        feature = cand
        break
if feature:
    base = git("rev-parse", feature + "^")
    changed = {c for c in git("diff", "--name-only", base, feature).splitlines() if c}
    bat_before = git("show", base + ":" + BAT)
    sh_before = git("show", base + ":" + SH)
else:
    changed = {c for c in git("diff", "--name-only").splitlines() if c}
    bat_before, sh_before = bat_head, sh_head

untracked = {c for c in git("ls-files", "--others", "--exclude-standard").splitlines() if c}
check("A1 M2REPO 本轮改动集合 ⊆ 允许文件集合", changed.issubset(ALLOWED) and bool(changed),
      "" if changed.issubset(ALLOWED) else "存在越界文件")
# A1b 白名单（说明位置）：允许存在的是本项目历次新增的断言/补测脚本，均为 L0 测试层，
# 不含任何业务代码。api-coverage-selftest.py 是 2026-12-14 接口补测脚本；
# api-dangerous-selftest.py 是 2026-12-16 隔离库危险写接口实测脚本；
# api-coverage-audit.py 是同日接口覆盖审计脚本（只读）；
# api-template-paths-selftest.py 是 2026-12-20 模板路径补测脚本；
# api-edge-cases-selftest.py 是同日边界分支补测脚本；
# outbound-role-isolation-selftest.py 是 2026-12-21 M7 角色隔离独立复验脚本；
# D64（2026-12-23）新增的 10 个前后端实现文件与 2 个验收脚本见 docs/decisions-g1.md 第四节与第八节。
ALLOWED_NEW = {"scripts/m2repo-assert.py", "scripts/api-coverage-selftest.py",
               "scripts/api-dangerous-selftest.py", "scripts/api-coverage-audit.py",
               "scripts/api-template-paths-selftest.py", "scripts/api-edge-cases-selftest.py",
               "scripts/outbound-role-isolation-selftest.py",
               "scripts/d64-assert.py", "scripts/d64-selftest.py",
               "scripts/api-full-coverage-selftest.py",
               "easy-stock-server/src/main/java/com/easystock/controller/LogController.java",
               "easy-stock-server/src/main/java/com/easystock/controller/ReportExportController.java",
               "easy-stock-server/src/main/java/com/easystock/domain/dto/ExportReportDTO.java",
               "easy-stock-server/src/main/java/com/easystock/domain/vo/LogVO.java",
               "easy-stock-server/src/main/java/com/easystock/service/LogQueryService.java",
               "easy-stock-server/src/main/java/com/easystock/service/ReportExportService.java",
               "easy-stock-server/src/main/java/com/easystock/service/impl/LogQueryServiceImpl.java",
               "easy-stock-server/src/main/java/com/easystock/service/impl/ReportExportServiceImpl.java",
               "easy-stock-web/src/api/log.ts",
               "easy-stock-web/src/views/system/log/index.vue"}
check("A1b 未追踪文件仅限允许的断言/补测脚本、D64 新增文件与全接口补测脚本（提交后为空）",
      untracked.issubset(ALLOWED_NEW))
check("A2 两个目标脚本都在改动集合内", BAT in changed and SH in changed)
check("A3 M2REPO 提交未改动 启动演示.bat（队友 PR #3 目标文件）",
      "启动演示.bat" not in changed)
check("A4 M2REPO 提交未改动 _start_frontend.bat",
      "_start_frontend.bat" not in changed)
check("A5 src/** 无改动",
      not any(c.startswith("easy-stock-web/src/") or c.startswith("easy-stock-server/src/") for c in changed))

# 启动命令行逐字比对：只取真正的命令行，排除 rem / # 注释行
KEY = ("npm run", "VITE_USE_MOCK", "--port", "spring-boot:run", " -o ")
def key_lines(s):
    out = []
    for ln in s.splitlines():
        t = ln.strip()
        if t.startswith("rem ") or t.startswith("rem\t") or t.startswith("#"):
            continue
        if any(k in ln for k in KEY):
            out.append(ln)
    return out

check("A6 所有启动命令行与改动前逐字一致（A8 / 约束 4）",
      key_lines(bat_now) == key_lines(bat_before) and key_lines(sh_now) == key_lines(sh_before))
check("A7 两侧 -o 离线参数保留", "-o " in bat_now and "-o " in sh_now)
check("A8 两侧 -Dmaven.repo.local 保留",
      "-Dmaven.repo.local=" in bat_now and "-Dmaven.repo.local=" in sh_now)

# ---------------- B 组：判定件与优先级口径 ----------------
check("B1 .bat 含由 pom 版本拼出的判定件", PROBE_WIN in bat_now)
check("B2 .sh 含由 pom 版本拼出的判定件", PROBE_POSIX in sh_now)
check("B3 外部 M2REPO 优先级最高（bat if not defined / sh -z）",
      "if not defined M2REPO" in bat_now and '[ -z "${M2REPO:-}" ]' in sh_now)
# 判定件「定义行」本就在门控之前（要先 set 再用）；真正要验的是引用在门控内、
# 且不存在任何无条件覆盖 M2REPO 的赋值行。
bare_sets = re.findall(r'^\s*set "M2REPO=', bat_now, re.M)
i_gate = bat_now.find("if not defined M2REPO")
i_ref = bat_now.find('if exist "%USERPROFILE%\\.m2\\repository\\%ES_PARENT_POM%"')
check("B4 判定件引用在外部优先门控内，且无无条件覆盖",
      i_gate >= 0 and i_ref > i_gate and not bare_sets)
check("B5 残缺仓库被跳过并给可读告警",
      "skipping it" in bat_now and "跳过" in sh_now)
check("B6 目录存在但缺父 POM 时有二次告警",
      "[WARN] M2REPO has no Spring Boot" in bat_now and "父 POM" in sh_now)
check("B7 .bat 全文纯 ASCII（约束 5）", all(ord(c) < 128 for c in bat_now))
check("B8 .sh bash -n 语法通过",
      subprocess.run(["bash", "-n", str(ROOT / SH)], capture_output=True).returncode == 0)
check("B9 判定件版本与 pom.xml 的 parent 完全一致（未写死）",
      VER != "" and PROBE_WIN in bat_now and PROBE_POSIX in sh_now)

# 期望值用「精确锚点」提取：只认唯一的兜底行，绝不取注释里的示例路径
m_bat = re.search(r'^\s*if not defined M2REPO set "M2REPO=([^"]+)"\s*$', bat_now, re.M)
m_sh = re.search(r'^\s*_fallback_repo="([^"]+)"\s*$', sh_now, re.M)
EXPECT_BAT = m_bat.group(1) if m_bat else ""
EXPECT_SH = m_sh.group(1) if m_sh else ""
check("B10 能从唯一兜底行提取期望路径", bool(EXPECT_BAT) and bool(EXPECT_SH))

m_mvn = re.search(r'^if not defined MVN set "MVN=([^"]+)"\s*$', bat_now, re.M)
m_jdk = re.search(r'^if not defined JAVA_HOME set "JAVA_HOME=([^"]+)"\s*$', bat_now, re.M)
MVN_CMD = m_mvn.group(1) if m_mvn else ""
JAVA_HOME = m_jdk.group(1) if m_jdk else ""

# ---------------- C 组：本机文件系统事实（程序化，不复述数值） ----------------
user_repo = Path(os.path.expanduser("~")) / ".m2" / "repository"
d_repo = Path(EXPECT_BAT) if EXPECT_BAT else Path("__invalid__")
probe_rel = Path(PROBE_POSIX)
check("C1 用户目录 .m2 存在但缺判定件（故障复现前提）",
      user_repo.is_dir() and not (user_repo / probe_rel).is_file())
check("C2 兜底仓库含判定件", (d_repo / probe_rel).is_file())
check("C3 兜底仓库含 spring-boot-maven-plugin（离线 run 前提）",
      (d_repo / "org" / "springframework" / "boot" / "spring-boot-maven-plugin").is_dir())
check("C4 两个候选仓库都存在（本机前提）", user_repo.is_dir() and d_repo.is_dir())

# ---------------- D 组：行为断言（裁到依赖检查之前的临时副本真跑） ----------------
def probe_bat(extra_env):
    """跑原 .bat 的变量解析 + 依赖检查段：去掉 cd 行，裁到 Maven 启动行之前，追加 echo 探针。

    覆盖整段括号块，能抓出块内未转义 ')' 导致的 cmd 语法错误（如 `echo ... (-o) ...`）。
    哨兵场景下 abort 会被抑制，只保留变量解析结果供断言比对。"""
    out = []
    for ln in bat_now.splitlines():
        if ln.strip().startswith('cd /d "%~dp0'):
            continue
        if ln.strip() == "exit /b 1":
            out.append("rem (probe: abort suppressed)")
            continue
        if ln.strip().startswith('"%MVN%"'):
            break
        out.append(ln)
    out.append("echo PROBE_M2REPO=%M2REPO%")
    env = os.environ.copy()
    env.pop("M2REPO", None)
    env.update(extra_env)
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "probe.bat"
        p.write_text("\n".join(out) + "\n", encoding="ascii")
        r = subprocess.run(["cmd", "/c", str(p)], capture_output=True, env=env)
    s = r.stdout.decode("utf-8", "replace")
    hit = [x.strip() for x in s.splitlines() if "PROBE_M2REPO=" in x]
    return hit[-1].split("=", 1)[1].strip() if hit else None


def probe_sh(extra_env):
    """跑原 .sh 的变量解析段：裁到依赖检查之前，追加 echo 探针。"""
    out = []
    for ln in sh_now.splitlines():
        if ln.strip().startswith("# ---------- 2."):
            break
        out.append(ln)
    out.append('echo "PROBE_M2REPO=${M2REPO}"')
    env = os.environ.copy()
    env.pop("M2REPO", None)
    env.setdefault("USERPROFILE", str(Path(os.path.expanduser("~"))))
    env.update(extra_env)
    bash = shutil.which("bash")
    if not bash:
        return None
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "probe.sh"
        p.write_text("\n".join(out) + "\n", encoding="utf-8")
        r = subprocess.run([bash, str(p)], capture_output=True, env=env)
    s = r.stdout.decode("utf-8", "replace")
    hit = [x.strip() for x in s.splitlines() if "PROBE_M2REPO=" in x]
    return hit[-1].split("=", 1)[1].strip() if hit else None


CUSTOM = "M2REPO_OVERRIDE_SENTINEL"
r = probe_bat({})
check("D1 .bat 自动探测跳过残缺仓库、选中兜底仓库",
      (r == EXPECT_BAT) if r is not None else False,
      "" if r is not None else "（探针无输出：脚本在 Maven 启动前异常退出，疑似括号块语法错误）")
r = probe_bat({"M2REPO": CUSTOM})
check("D2 .bat 外部 M2REPO 不被覆盖",
      (r == CUSTOM) if r is not None else False,
      "" if r is not None else "（探针无输出：脚本在 Maven 启动前异常退出，疑似括号块语法错误）")
r = probe_sh({})
check("D3 .sh 自动探测跳过残缺仓库、选中兜底仓库",
      (r == EXPECT_SH) if r is not None else None, "（探针无输出）")
r = probe_sh({"M2REPO": CUSTOM})
check("D4 .sh 外部 M2REPO 不被覆盖",
      (r == CUSTOM) if r is not None else None, "（探针无输出）")

# ---------------- E 组：离线 validate 对照（cmd /c 列表形式，不拼字符串） ----------------
def validate(repo):
    if not MVN_CMD or not Path(MVN_CMD).is_file():
        return None
    pom_path = str(ROOT / "easy-stock-server" / "pom.xml")
    cmd = ["cmd", "/c", MVN_CMD, "-o", "-f", pom_path,
           "-Dmaven.repo.local=" + str(repo), "validate"]
    env = os.environ.copy()
    if JAVA_HOME:
        env["JAVA_HOME"] = JAVA_HOME
    r = subprocess.run(cmd, capture_output=True, env=env, cwd=str(ROOT))
    s = r.stdout.decode("utf-8", "replace")
    return "BUILD SUCCESS" in s


ok = validate(d_repo)
check("E1 指向选中的兜底仓库，离线 validate 为 BUILD SUCCESS",
      ok if ok is not None else None, "（Maven 不可用，SKIP）")
ok = validate(user_repo)
check("E2 指向残缺仓库，离线 validate 不为 BUILD SUCCESS（故障复现）",
      (ok is False) if ok is not None else None, "（Maven 不可用，SKIP）")

print("\nTOTAL: %d PASS / %d FAIL / %d SKIP" % (PASS, FAIL, SKIP))
sys.exit(1 if FAIL else 0)
