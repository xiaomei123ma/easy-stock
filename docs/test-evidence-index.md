# 存易通 EasyStock · 测试证据索引

> **文档性质**：验收材料定位表（只做索引，不夸大覆盖率） ｜ **整理日期**：2026-12-09
> **对应初评意见**：「测试 35/40，有围绕核心链路的测试计划、自测脚本及 M8、M9 结果」。本表把散落在 `scripts/`、文档与 PPT 里的证据汇总成可逐项点开的清单。

## 一、验收脚本清单

| 脚本 | 覆盖范围 | 关联里程碑 |
|---|---|---|
| `scripts/m5-reverse-selftest.py` | 入库冲销 #36 / 出库冲销 #44，逆运算还原与一致性校验 | M5 |
| `scripts/m6-selftest.py` | 13 个接口、盘盈、权限、预警缺口、幂等、盘亏负库存闸门 | M6 |
| `scripts/m7-selftest.py` | 毛利率字段、报表四接口、已冲销单排除、角色隔离 | M7 |
| `scripts/m8-integration.py` | 真后端 13 步演示主链路联调 | M8 |
| `scripts/m8-baseline-check.py` | 冻结基线内部断言 | M8 |
| `scripts/m8-ledger-check.py` | 冲销后台账与库存恒等式 | M8 |
| `scripts/m8-message-check.py` | 超卖 409 文案逐字比对（期望值动态拼装） | M8 |
| `scripts/m9-concurrency.py` | 三场景并发实测 | M9 |
| `scripts/seed-demo-data.py` | 演示数据 fixture 重灌 | 数据准备 |
| `scripts/t-fix-align-passwords.py` | 重灌 fixture 并对齐演示账号 | 环境修复 |
| `scripts/d63-assert.py` | D63 范围变更内部断言 78 项：变更控制（决策卡 / site-spec）、实现边界（仅 3 个前端文件 / 后端零改动）、打印隔离样式、决策 A 口径、编号与索引行数、构建产物（含 0 处 mock 值） | D63 复评收口 |
| `scripts/api-coverage-selftest.py` | 未覆盖接口补测 19 项 PASS：12 个只读接口（userInfo / categories/tree / products·suppliers·customers/select / inventory/transactions / alerts / sales/trend / users / roles / permissions/tree / roles/{id}/permissions 含 D47 字符串 id）+ 安全写行为（alerts/scan 造预警、alerts/{id}/handle 成功且重复处理 409、auth/logout 后旧 token 拒绝）；**4 个危险写接口如实 SKIP**（auth/password、users PUT/DELETE、users/{id}/status、roles/{id}/permissions PUT——会破坏演示口令/权限基线，留隔离库人工验证）。跑完需重灌 fixture | 后续迭代（接口补测） |
| `scripts/api-dangerous-selftest.py` | 4 个危险写接口隔离库实测 17 项 PASS：#4 auth/password（旧密码错 409、改密成功、旧密码失效）、#62/#63/#64 users 增改删（含禁删自己 409）、#65 users/{id}/status（启停 + 禁停自己 409）、#69 roles/{id}/permissions（原样回写 + 清空 ADMIN 基础权限 409 + 被拒后未清空）。**入口强制校验 base-url 含 8081 且必须带 `--allow-isolated`**，只在易失隔离库 `easy_stock_fx` 跑，主库 `easy_stock` 全程未连。跑完隔离库即脏（正常），无需恢复 | 后续迭代（隔离库实测） |
| `scripts/api-coverage-audit.py` | 接口覆盖审计（2026-12-16，只读可复跑；D64 后契约 71 operation / 49 路径）：契约 69 operation / 47 路径（D64 前历史口径，动态读取实际契约） × 全部测试脚本调用 × 文档登记 × git 痕迹；输出覆盖统计 + 静态缺口 + 近似调用行 + 登记/缺失脚本 + scripts/ 提交历史。**静态缺口 ≠ 未测**（详情/编辑/删除类模板路径常以真实 id 拼接，正则会漏），脚本对每条缺口给出近似调用行供人工复核，不把"脚本未出现"直接判成"未测" | 复评查覆盖证据 |
| `scripts/api-template-paths-selftest.py` | 模板路径补测 19 项 PASS（2026-12-20）：把审计脚本标出的 6 条静态缺口真跑验证——5 个 GET 详情（分类下拉 / 商品 / 供应商 / 客户 / 入库单）+ 四类基础档案的 PUT/DELETE（临时对象造→改名→删，不碰基线）+ 入库单已审核态 PUT/DELETE 被 409 拦（仅草稿可改删）。口令程序化读取、只输出 PASS/FAIL；临时编码带时间戳可重复执行；跑完重灌恢复基线。至此静态缺口全部转为真跑已验证 | 后续迭代（模板路径补测） |
| `scripts/api-edge-cases-selftest.py` | 边界分支补测 17 项 PASS（2026-12-20）：按 `test-cases.md` 明确写了的边界逐条真跑——参数校验 400（编码重复 409 / 必填空 / 明细空 / 数量零与负 / 账号 3 位 / 非法枚举）、业务规则 409（删已引用商品与供应商 / 重复冲销幂等 / 重复预警扫描）、筛选边界（非法 status 不 500 / 多值 / 分页极值）、权限 403（SALES 查流水 / WAREHOUSE 建客户）。口令程序化读取、只输出 PASS/FAIL；跑完用 T-FIX 重灌恢复基线 | 后续迭代（边界补测） |
| `scripts/outbound-role-isolation-selftest.py` | M7 角色隔离独立复验 32 项 PASS（2026-12-21）：出库 8 个 operation × 三角色权限（ADMIN 全通 / WAREHOUSE 可看可审不可建单冲销 / SALES 可建单提交不可审核冲销）、SALES 行级过滤（只看本人制单）、非 ADMIN 毛利字段 null + 利润报表 403、制审分离（SALES 审核被 403 拦）。**注意**：`@Valid` 在 Controller 层先于 Service 权限切面，测权限闸门须传合法 DTO，空 body 会先拿 400。跑前用 T-FIX 对齐三账号，跑后 T-FIX 重灌恢复基线 | 后续迭代（角色隔离闭环） |
| `scripts/d64-assert.py` | D64 范围变更静态与产物断言（2026-12-23）：决策卡 D64 与编号上限、16 页 / 71 operation / 49 路径 / 14 表、两个接口路径与 `log:view` 权限码、EasyExcel 4.0.3、后端 8 个新增文件、前端 P18 路由与导出按钮 `es-no-print`、手册 Q21/Q22、SM-16/SM-17、README 索引全量对齐、生产产物 0 处 mock 值；只输出 PASS/FAIL，不代跑浏览器下载对话框 |
| `scripts/d64-selftest.py` | D64 真后端接口实测（2026-12-23）：#70 `POST /reports/export` ADMIN SALES/PROFIT 与 WAREHOUSE SALES 返回 `.xlsx` 二进制流（文件头 PK、Content-Disposition 文件名）、WAREHOUSE/SALES PROFIT 403、非法参数 400；#71 `GET /logs` ADMIN 字段齐 / id String / `create_time` 倒序 / 分页筛选、WAREHOUSE 与 SALES 403。两条接口只读，不破坏冻结基线，无需重灌 |
| `scripts/api-full-coverage-selftest.py` | **全接口逐 operation 补测（2026-12-23）**：按 `openapi.yaml` 契约把 **71 个 operation** 逐个真跑，72 PASS / 0 FAIL（含三角色登录取 token 1 条）；SUCCESS=64、CONFLICT=7（错误旧密码、状态闸门、重复审核、重复冲销、非草稿态删除等保护分支）。造临时对象 → 改 → 删走成功路径；盘点组编排成完整「建单 → 存实盘数 → 提交盘点 → 确认调整」链；#70 导出验 `.xlsx` 文件头 PK。口令程序化读取、store/sale 雪花 id 动态取；**跑前跑后各一次 T-FIX（17/0）恢复冻结基线**，不代跑浏览器下载对话框、不虚报「71 个接口全部走通成功路径」。结果逐条登记于本文 §六 | 复评查全部接口实测证据 |
| `scripts/m2repo-assert.py` | M2REPO 完整性校验 30 项断言：变更控制（仅 2 个启动脚本 / 冻结项零改动）、父 POM 判定件由 `pom.xml` 动态提取、启动命令行逐字未变（A8）、外部环境变量最优先、`-o` 离线保留、`.bat` 纯 ASCII / `bash -n`、行为探针（临时副本真跑 `.bat` 变量解析 + 依赖检查整段，能抓括号块内未转义 `)` 导致的语法错误；`.sh` 只跑变量解析段）、离线 `validate` 对照（完整仓库 SUCCESS / 残缺仓库故障复现） | 后续迭代（负责人环境修复） |

> 所有验收脚本的断言都在脚本内部比对，**只输出 PASS/FAIL，不复述测量数值**；期望值尽量由库内字段动态拼装，避免写死后与真库分叉。`seed-demo-data.py` 与 `t-fix-align-passwords.py` 是数据与环境的准备脚本，**不计入验收证据**，如实标注。
> `d63-assert.py` 是**静态与产物级断言**：验证按钮、样式规则、文档口径与构建产物，但**不代跑浏览器打印对话框**（由浏览器提供），这一边界在 `docs/review-response.md` 与复走记录 §八 同步标注。
> `m2repo-assert.py` 是**静态 + 行为级断言**：D 组用临时副本真跑两个脚本（不启动服务）——`.bat` 裁到 Maven 启动行之前、覆盖变量解析 + 依赖检查整段，`.sh` 裁到依赖检查之前只跑变量解析段；探针拿不到输出时判 **FAIL 而非 SKIP**，曾据此抓出 `_start_backend.bat` 告警行 `(-o)` 在括号块内未转义、导致 `此时不应有 cannot。` 且脚本在起 Maven 前退出的真 bug（已修）。E 组用 `cmd /c` 跑离线 `validate` 做完整仓库 / 残缺仓库对照。另有一次**真人起服验收**见下方第二表，不由本脚本代跑。

## 二、结果文档与可查位置

| 文件 | 内容 |
|---|---|
| `scripts/m9-result.md` | T-M9 并发实测结果：三场景逐条 PASS，结论「与设计期望一致，无预期外行为」 |
| `docs/test-cases.md` | 107 条功能用例 + E2E + 并发 + 权限 + 边界 + 冒烟 + 附录 A 一致性 SQL |
| `docs/requirements-spec.md` §八 | 100 条 AC + 10 条反向验收，每条对应可执行判定条件 |
| `存易通课程答辩/存易通课程答辩.pptx` 第 9 页 | 3 张真后端运行截图：实时库存 / 销售出库 409 / 利润报表 |
| `docs/milestone-log.md` 第三节 | 逐轮验收结论与遗留，含「未独立复验」「有代码无实测」的原始记录 |
| M2REPO 修复真跑验收（2026-12-09，本表登记） | 修复启动脚本仓库探测后，离线 `-o` 真跑 `spring-boot:run`：Spring Boot 3.2.5 完整启动、Druid 数据源初始化、Tomcat 8080 监听、`Started EasyStockApplication`；HTTP 探活返回 200 + `{"code":401,...}` 业务 JSON（D46）；随后干净停服、8080 释放、无残留 Java 进程。**验收的是「离线依赖链完整到能真跑业务」，比 `validate` 只解析 POM 更强** |
| `docs/manual-walkthrough-record.md` §十 | **g8-f2「提交盘点」补录实测（2026-12-23）**：老师 AI 业务流程核查把该环节标「9/10 部分验证」，本节补真后端运行证据——四段 25 PASS / 0 FAIL，含 #49/#50 `POST /api/stocktakes/{id}/submit`、状态 `0→1→2`、D19 WAREHOUSE 403、重复提交 409 幂等、盘盈 `STOCKTAKE_PROFIT` 流水与 `Q×C=T` 恒等式；契约 A1「未填实盘数 409」边界正常路径不可达已如实标注，不记为已实测。跑前跑后各一次 T-FIX 恢复基线，原始输出为本地运行产物未入库 | 复评查业务流程闭环证据 |

## 三、演示主链路的验证口径（13 步）

入库 `100@18.00` → 再入库 `100@20.00`（均价重算 `19.0000`）→ 盘点实盘 `198`（盘亏 2）→ 出库 `185@26.00`（剩 13，预警缺口 7）→ 再出库 50 被 409 拦截 → 利润 `4810.00 / 3515.00 / 1295.00 / 26.92%` → 冲销两幕 → 流水 5 条回到 198。

- 成本必须按**加权均价 19** 结转，按 18 结转等于没演移动加权平均。
- 演示须走真后端（`VITE_USE_MOCK=false`）；mock 报表是定格值，不随冲销变化。
- 报表口径：**只计 `status = 2`（已完成）**，草稿、待审核、已冲销（`status = 3`）一律不计入销量与利润，由后端聚合下发（`ReportMapper.xml` 两套 WHERE 硬带该条件，BR-12-3）。

## 四、技术创新点证据对照（2026-12-14 补）

> **用途**：把已实现但散落在代码与断言里的技术点，整理成「创新点 → 实现位置 → 验证脚本 → 实测结果」四列，供复评按「技术创新点/算法实现与测试证据」逐项点开。**全部为已实现、已有验证证据的兑现，不是新增功能**；项目设计冻结至 D63，本节不新增页面 / 接口 / 表、不新增决策卡。
> **口径纪律**：结果只写 PASS/FAIL 与断言覆盖，不复述任何测量数值（数字由脚本内部比对）。

| 创新点 | 实现位置（可点开） | 验证脚本 | 实测结果 |
|---|---|---|---|
| **移动加权平均成本核算**：入库按分子分母累加重算均价，出库按当期均价结转，不用首次入库价 | 后端入库/出库 Service（`easy-stock-server/src/main/java/com/easystock/service/impl/`、`mapper/InvStockMapper.xml`） | `scripts/m8-integration.py` 第 1–4 步逐笔 Q/C/T 断言；`m8-baseline-check.py` 冻结基线 | PASS：逐笔数量/成本/总值与手算一致，均价重算与结转口径均在断言内比对 |
| **防超卖四层**：原子条件更新 SQL + version 乐观锁 + 事务闸门 + 后端统一 409（前端不本地预判、缺口由后端下发） | `InvStockMapper.xml` 原子扣减；Service 事务；`common/GlobalExceptionHandler.java`（D46） | `scripts/m8-integration.py` 第 5 步超卖拦截；`m8-message-check.py` 409 文案逐字；`m9-concurrency.py` 场景 B2 多单抢库存 | PASS：审核时 409、单据停留待审核、无 OUTBOUND 流水；并发下库存不为负；文案逐字一致 |
| **冲销逆运算还原 + 等量反向流水**：按「当前值 ± 本次量」还原而非快照赋值，原单保留为已冲销并新增 REVERSE 流水溯源 | `service/impl/{Inbound,Outbound}OrderServiceImpl.java`、`domain/enums/OrderStatusEnum.java` | `scripts/m5-reverse-selftest.py`、`m8-integration.py` 第 8–9 步、收尾 REVERSE 逐字段断言、`m8-ledger-check.py` 恒等式 | PASS：冲销入库被业务冲突 409 拦下且库存不变；冲销出库成功、逆向流水与原单一一对应；两条恒等式无违规 |
| **并发一致性实测**（不是只写代码）：盘点多单并发无丢更新、同单双击仅一次过账、多单抢库存原子扣减 | 后端 Service 事务与乐观锁 | `scripts/m9-concurrency.py` 场景 A / B1 / B2 | PASS：三场景断言全过，无预期外行为（PPT 结论页"有且仅有一次成功"由此支撑） |
| **D46 统一响应包装**：HTTP 恒 200、业务码放 `body.code`，前后端只按业务码分支 | `common/Result.java`、`GlobalExceptionHandler.java`、`GlobalErrorController.java`、`ErrorCode.java` | `scripts/m8-integration.py`（所有 `code` 断言）、M2REPO 真起服 HTTP 探活 | PASS：业务成功/失败均为 HTTP 200 + `body.code`，与 D46 一致 |
| **D47 雪花 ID 字符串化**：Long 型 ID 全局转 String 下发，防超 2^53 精度丢失；金额/数量仍为数字 | `config/JacksonConfig.java`（`ToStringSerializer` 注册到 Long / long），`common/PageResult.java` 注释说明为何不能豁免 | `scripts/m8-integration.py`（ID 取值与关联单号断言）、前端 `src/api/request.ts` | PASS：接口下发的 ID 为字符串、金额/数量仍为数字，前后端口径一致 |
| **Q14 单据打印隔离**：`body.es-printing` + `@media print` visibility 白名单，只放行单据区，按钮与顶栏不进打印件 | `easy-stock-web/src/styles/index.scss` `@media print`；入库/出库详情抽屉 `views/{purchase/inbound,sale/outbound}/index.vue` | `scripts/d63-assert.py` E 组产物断言 + **用户本人 preview 实测打印预览** | PASS：产物含隔离规则；浏览器打印预览抬头/明细齐、顶栏菜单按钮不出现、A4 白底不裁切 |

> **边界**：本节是"把已有价值讲清楚"，不是新增创新点。周增量评分只认「已实现且可验证的细化/扩展/集成技术应用」，常规功能变更保持原分；因此这里不列任何本期未做的能力（报表导出 FR-66、操作日志页 FR-67、多仓/批次等一律不列入）。

## 五、如实标注的未覆盖项

| 项 | 状态 |
|---|---|
| 用户手册 15 页速查 + 20 条 FAQ 逐页复走 | **已完成**（T-ITER-02 / PR #2：35 条复走，34 通过、1 对不上 Q14）；Q14 已按 D63 补实现，原复走结论作为历史保留，见 `docs/manual-walkthrough-record.md` |
| 打印对话框真实预览 | **已实测通过（2026-12-14，用户本人）**：`d63-assert.py` 只做静态与产物级断言，浏览器打印预览由人工确认——抬头/明细齐、顶栏菜单按钮不出现、A4 白底不裁切，详见本节上方创新点对照表末行 |
| 部分边界分支 | **已实测（2026-12-20）**：`api-edge-cases-selftest.py` 按 `test-cases.md` 明确写了的边界真跑 17 PASS（参数校验 / 引用保护 / 幂等 / 筛选 / 权限），详见上方脚本表。M8 时期的"有代码无实测"是概括性留白，其唯一具体项（打印对话框）已于 2026-12-14 实测闭环；**未逐条枚举的极端组合（如多商品部分行失败回滚、乐观锁重试时序）仍不在自动化脚本内**，如需可再补，不虚报全覆盖 |
| 报表导出 Excel（FR-66） | **D64 已补实现（2026-12-23）**：#70 `POST /reports/export`（EasyExcel 4.0.3，已拉入离线仓库，`-o` 编译通过）；导出列与页面可见列一致（含角色隔离）、文件名符合 BR-66-1、超 10 万行返回 `body.code=409`；真实浏览器下载对话框属用户侧动作，自动化只验接口响应与 `.xlsx` 文件头（`scripts/d64-assert.py`） |
| 操作日志查询页面（FR-67） | **D64 已补实现（2026-12-23）**：新增 P18 `/system/log` 只读页与 #71 `GET /logs`（仅 ADMIN，`log:view`），按 `create_time` 倒序、只读无处置类操作；`LogAspect` 的 AOP 落库继续有效（`scripts/d64-assert.py`） |
| M7 角色隔离 | **已独立复验闭环（2026-12-21）**：`outbound-role-isolation-selftest.py` 32 PASS——出库 8 个 operation × 三角色权限（403/状态闸门）、SALES 行级过滤（只看本人制单）、非 ADMIN 毛利字段 null + 利润报表 403、SALES 审核被 403 拦（制审分离 D16）。原"未独立复验"标注作废 |
| 危险写接口（auth/password、users PUT/DELETE、users/{id}/status、roles/{id}/permissions PUT） | **已在隔离库实测（2026-12-16）**：`api-dangerous-selftest.py` 在 8081 / `easy_stock_fx` 跑 17 PASS，含全部 409 保护规则（旧密码错、禁删/禁停自己、禁清空 ADMIN 权限）。主库演示口令与 RBAC 基线未触碰。`api-coverage-selftest.py`（主库版）仍如实 SKIP 这四项，两脚本分工不同、口径不冲突 |
| 接口补测覆盖口径（2026-12-20 闭环） | `api-coverage-audit.py` 静态口径：契约 **69 operation / 47 路径**，脚本字面量覆盖 41/47，6 条模板路径（`/categories/{id}`、`/categories/select`、`/customers/{id}`、`/inbound-orders/{id}`、`/products/{id}`、`/suppliers/{id}`）因 `%s` 拼接被正则漏算。**这 6 条已于 2026-12-20 由 `api-template-paths-selftest.py` 真跑补测 19 PASS**（5 个 GET 详情 + 四类基础档案 PUT/DELETE + 入库单已审核态 409 拦截），静态缺口全部转为真跑已验证；审计脚本按文本口径仍显示 6，但结尾已注明"不再代表未验证"。**痕迹可寻**：15 个测试脚本全部登记于本表且磁盘存在，`git log -- scripts/` 有多条对应提交 |

> 本索引只做定位：不把未执行的分支写成通过，不把准备脚本算成测试，不虚报覆盖率。

---

## 六、全接口逐 operation 实测总表（2026-12-23 补测）

> **用途**：老师 AI 测评「接口测试 xx/69」数的是「能核到独立实测证据」的接口；本节把 `openapi.yaml` 契约里 **71 个 operation** 逐个真跑一遍的结果集中登记，供复评一次核到。
> **口径**：分母 69 是 **D64 之前**的旧版契约（`5d244ef` 头部写「69 个接口」）；当前 `8aaab62` 为「71 个接口，D64 后」。本表按当前 71 operation 逐一对应，**不虚报「71 个接口全部走通成功路径」**：成功路径 64 个，其余走参数校验 / 业务冲突 / 状态闸门分支，均为真实调用并核到 D46 `body.code`。
> **纪律**：`scripts/api-full-coverage-selftest.py` 会写库，跑前跑后各一次 `scripts/t-fix-align-passwords.py`（17/0）恢复冻结基线；4 个危险写接口在主库只走「原样回写 / 错误旧密码」等非破坏分支，其成功路径由 `scripts/api-dangerous-selftest.py` 在 8081 隔离库 17 PASS 覆盖。

| # | operationId | METHOD | PATH | 实测结果 | 分支 |
|---|---|---|---|---|---|
| 01 | `login` | POST | `/auth/login` | code=0 | SUCCESS |
| 02 | `getCurrentUserInfo` | GET | `/auth/userInfo` | code=0 | SUCCESS |
| 03 | `changePassword` | PUT | `/auth/password` | code=409 | CONFLICT |
| 04 | `getDashboardSummary` | GET | `/dashboard/summary` | code=0 | SUCCESS |
| 05 | `listCategoryTree` | GET | `/categories/tree` | code=0 | SUCCESS |
| 06 | `listCategoryOptions` | GET | `/categories/select` | code=0 | SUCCESS |
| 07 | `createCategory` | POST | `/categories` | code=0 | SUCCESS |
| 08 | `updateCategory` | PUT | `/categories/2` | code=0 | SUCCESS |
| 09 | `deleteCategory` | DELETE | `/categories/2` | code=0 | SUCCESS |
| 10 | `listProducts` | GET | `/products` | code=0 | SUCCESS |
| 11 | `createProduct` | POST | `/products` | code=0 | SUCCESS |
| 12 | `listProductOptions` | GET | `/products/select` | code=0 | SUCCESS |
| 13 | `getProduct` | GET | `/products/1` | code=0 | SUCCESS |
| 14 | `updateProduct` | PUT | `/products/2` | code=0 | SUCCESS |
| 15 | `deleteProduct` | DELETE | `/products/2` | code=0 | SUCCESS |
| 16 | `listSuppliers` | GET | `/suppliers` | code=0 | SUCCESS |
| 17 | `createSupplier` | POST | `/suppliers` | code=0 | SUCCESS |
| 18 | `listSupplierOptions` | GET | `/suppliers/select` | code=0 | SUCCESS |
| 19 | `getSupplier` | GET | `/suppliers/1` | code=0 | SUCCESS |
| 20 | `updateSupplier` | PUT | `/suppliers/2` | code=0 | SUCCESS |
| 21 | `deleteSupplier` | DELETE | `/suppliers/2` | code=0 | SUCCESS |
| 22 | `listCustomers` | GET | `/customers` | code=0 | SUCCESS |
| 23 | `createCustomer` | POST | `/customers` | code=0 | SUCCESS |
| 24 | `listCustomerOptions` | GET | `/customers/select` | code=0 | SUCCESS |
| 25 | `getCustomer` | GET | `/customers/1` | code=0 | SUCCESS |
| 26 | `updateCustomer` | PUT | `/customers/2` | code=0 | SUCCESS |
| 27 | `deleteCustomer` | DELETE | `/customers/2` | code=0 | SUCCESS |
| 28 | `listInboundOrders` | GET | `/inbound-orders` | code=0 | SUCCESS |
| 29 | `createInboundOrder` | POST | `/inbound-orders` | code=0 | SUCCESS |
| 30 | `getInboundOrder` | GET | `/inbound-orders/1` | code=0 | SUCCESS |
| 31 | `updateInboundOrder` | PUT | `/inbound-orders/7` | code=0 | SUCCESS |
| 32 | `deleteInboundOrder` | DELETE | `/inbound-orders/7` | code=0 | SUCCESS |
| 33 | `submitInboundOrder` | POST | `/inbound-orders/1/submit` | code=409 | CONFLICT |
| 34 | `auditInboundOrder` | POST | `/inbound-orders/1/audit` | code=409 | CONFLICT |
| 35 | `reverseInboundOrder` | POST | `/inbound-orders/1/reverse` | code=409 | CONFLICT |
| 36 | `listOutboundOrders` | GET | `/outbound-orders` | code=0 | SUCCESS |
| 37 | `createOutboundOrder` | POST | `/outbound-orders` | code=0 | SUCCESS |
| 38 | `getOutboundOrder` | GET | `/outbound-orders/3` | code=0 | SUCCESS |
| 39 | `updateOutboundOrder` | PUT | `/outbound-orders/8` | code=0 | SUCCESS |
| 40 | `deleteOutboundOrder` | DELETE | `/outbound-orders/8` | code=0 | SUCCESS |
| 41 | `submitOutboundOrder` | POST | `/outbound-orders/3/submit` | code=409 | CONFLICT |
| 42 | `auditOutboundOrder` | POST | `/outbound-orders/3/audit` | code=409 | CONFLICT |
| 43 | `reverseOutboundOrder` | POST | `/outbound-orders/3/reverse` | code=0 | SUCCESS |
| 44 | `listStocktakes` | GET | `/stocktakes` | code=0 | SUCCESS |
| 45 | `createStocktake` | POST | `/stocktakes` | code=0 | SUCCESS |
| 46 | `getStocktake` | GET | `/stocktakes/9` | code=0 | SUCCESS |
| 47 | `saveStocktakeResult` | PUT | `/stocktakes/9` | code=0 | SUCCESS |
| 48 | `submitStocktake` | POST | `/stocktakes/9/submit` | code=0 | SUCCESS |
| 49 | `auditStocktake` | POST | `/stocktakes/9/audit` | code=0 | SUCCESS |
| 50 | `deleteStocktake` | DELETE | `/stocktakes/9` | code=409 | CONFLICT |
| 51 | `listStocks` | GET | `/inventory/stocks` | code=0 | SUCCESS |
| 52 | `listTransactions` | GET | `/inventory/transactions` | code=0 | SUCCESS |
| 53 | `listAlerts` | GET | `/alerts` | code=0 | SUCCESS |
| 54 | `scanAlerts` | POST | `/alerts/scan` | code=0 | SUCCESS |
| 55 | `handleAlert` | POST | `/alerts/1/handle` | code=0 | SUCCESS |
| 56 | `getSalesSummary` | GET | `/reports/sales/summary` | code=0 | SUCCESS |
| 57 | `getSalesTrend` | GET | `/reports/sales/trend?type=AMOUNT` | code=0 | SUCCESS |
| 58 | `getProfitSummary` | GET | `/reports/profit/summary` | code=0 | SUCCESS |
| 59 | `getProfitList` | GET | `/reports/profit/list` | code=0 | SUCCESS |
| 60 | `listUsers` | GET | `/users` | code=0 | SUCCESS |
| 61 | `createUser` | POST | `/users` | code=0 | SUCCESS |
| 62 | `updateUser` | PUT | `/users/116` | code=0 | SUCCESS |
| 63 | `deleteUser` | DELETE | `/users/116` | code=0 | SUCCESS |
| 64 | `updateUserStatus` | PUT | `/users/114/status` | code=0 | SUCCESS |
| 65 | `listRoles` | GET | `/roles` | code=0 | SUCCESS |
| 66 | `listPermissionTree` | GET | `/permissions/tree` | code=0 | SUCCESS |
| 67 | `getRolePermissions` | GET | `/roles/1/permissions` | code=0 | SUCCESS |
| 68 | `updateRolePermissions` | PUT | `/roles/1/permissions` | code=0 | SUCCESS |
| 69 | `exportReport` | POST | `/reports/export` | .xlsx 文件头 PK=True（3474 bytes） | SUCCESS |
| 70 | `getLogs` | GET | `/logs` | code=0 | SUCCESS |
| 71 | `logout` | POST | `/auth/logout` | code=0 | SUCCESS |

**汇总**：71 个 operation 全部真跑，PASS 72 / FAIL 0（含三角色登录取 token 1 条）；分支分布 SUCCESS=64、CONFLICT=7。7 条 CONFLICT 为**故意验证的保护分支**：错误旧密码 409、已审核单提交 409、重复审核 409、冲销入库业务冲突 409、非草稿态提交 409、非待审核态审核 409、非草稿态删除盘点单 409。

> 原始逐条输出留存于本机运行产物（未入库）；本节为可核查摘要。`python scripts/api-coverage-audit.py` 可只读复跑当前契约口径（71 operation / 49 路径、脚本覆盖 49/49、静态缺口 0）。
