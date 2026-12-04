# 福大智联-beta冲刺

| 项目 | 内容 |
| --- | --- |
| 这个作业属于哪个课程 | [待填写：班级博客园链接] |
| 这个作业要求在哪里 | [待填写：本次作业要求链接] |
| 这个作业的目标 | 补齐领域 Agent 多步任务与可观测性；量化领域定制效果；补齐自动化测试与发布部署；完成产品发布会展示 |
| 团队名称 | 福大智联 |
| 团队成员-学号 | 黄俊翔 102402125、王泽炜 102302113、陈韦融 102402121、黄炜杰 102402126、金若曦 102402127、越长智 102402143、洪豊幀 102402124、王世豪 102402134（学号需按班级名单二次核对）、谭段昊 102402133、邱福铭 102402132、王伟浩 102402135、陈封 102402119、邓杰 102402122 |

- 仓库链接：<https://github.com/H3HN/kaoyan-english-agent>
- 当前版本：`v1.1.0-beta`
- 冲刺周期：2026-12-04 起至发布会当日
- 编写说明：文中测试数字为 2026-12-04 本机实测；截图与录屏位置均为占位，发布前由团队实拍回填。

---

## 一、Alpha 冲刺后仍存在的问题与 Beta 解决过程

Alpha 交付时，仓库最新提交停在 `3d0b1de`（2026-11-10），alpha 结束后到 beta 启动前没有新提交，仓库 0 个 tag、0 个 release。重新盘点后，我们把问题归成 6 类（P1–P6），逐项给出探索思路与解决过程。

### 1.1 问题总览

| 编号 | 问题 | 具体表现 | Beta 解决结果 |
| --- | --- | --- | --- |
| P1 | Agent 只有意图路由，没有完整领域任务 | 对话能回答单点问题，无法一次完成「诊断→选题→取证→结论」 | 新增 `server/agent_task.py`，固定 5 步任务执行器 |
| P2 | Agent 执行过程不可观测 | `agent_runs` 表 0 行，`/api/agent/runs` 固定 410，后台只能看聚合 | 新增 `agent_tasks` 表、3 个查询接口与任务回放页 |
| P3 | 领域定制前后没有差异证据 | 只能口头说明做过领域提示词 | 新增 `server/agent_compare.py`，四项指标由代码统计 |
| P4 | 关键模块缺任务级测试 | 原有 152 项集中在接口与数据层 | 新增 3 个测试文件；全量 213 项（累计新增 61 个用例） |
| P5 | 无版本发布、无部署 | 0 tag、0 release，无静态托管 | 补静态托管代码、`start-local.bat`、部署说明与 `v1.0.0-beta` 发布 |
| P6 | 演示素材与体验脚本缺失 | 无固定体验路径、无截图清单 | 产出 PPT、演讲稿、3 分钟现场体验脚本 |

### 1.2 P1：从「能回答」到「能完成一个任务」

**探索思路。** 先看现有实现：`server/workflows.py` 的 chat 是 8 个 if-elif 分支，每个分支只处理一个意图；`server/tools.py` 提供 4 个确定性工具。两者都可用，但缺少一个把「多个工具按领域流程串起来」的执行层。

**方案选择。** 没有引入 LangChain 等框架，原因是现有工具层已经是纯函数 + SQLite，引入框架只会增加依赖与不可控性。我们选择把领域流程固化成可枚举的 5 个步骤：

1. `diagnose`：调用 `get_report`，读取累计题量、正确率、薄弱题型与到期词；
2. `select`：按规则选出 1 篇已发布真题、1 个最长句、第 1 道题、1 组词（优先到期词）；
3. `evidence`：对选中句子同时调用 `check_syllabus_vocab` 与 `search_past_exams`，取得释义、出处与真题切片；
4. `compose`：组装 5 个板块；LLM 只能润色文字，引用与工具轨迹由后端产生；
5. `persist`：把完整步骤写入 `agent_tasks`。

**解决过程。** 第一版实现跑真实库副本时暴露了一个真实缺陷：`persist` 步骤失败时，返回结果仍然是 `succeeded`，且落库的步骤少了 `persist` 自己。定位后发现状态是在落库前就定死的。我们把收尾逻辑统一到 `_finalize()`：先构造 `persist` 步骤、再连同完整步骤一起落库、成功后回写耗时，失败则把任务状态改为 `degraded` 并记录原因。修复后，POST 返回的步骤与 GET 回放的步骤完全一致。

**验收证据（真实库副本，`force=true`）：**

```
STATUS: succeeded | LLM: False | STEPS: 5
diagnose   get_report                               ok  1ms  累计 20 题，正确率 70%，薄弱题型 3 类，到期词 7 个
select     select_material                          ok  1ms  选定 2026 英语一 Text 1：1 个长难句、第 21 题、5 个词
evidence   search_past_exams+check_syllabus_vocab   ok  1ms  检索 19 个实词，命中 14 个大纲词；检索到 3 条真题切片，绑定当前句共 4 条
compose    compose_study_result                     ok  1ms  组装 5 个板块，引用 4 条
persist    persist_task                             ok  1ms  任务已落库，共 5 步
```

同一天重复请求（`force=false`）返回 `reused=true` 且 `task_id` 相同，不再重复生成。

### 1.3 P2：把执行过程变成可回放的数据

**探索思路。** `agent_runs` 是工作流级日志，没有「步骤」概念；`/api/agent/runs` 已按团队约定停用并返回 410，且被 `test_api_optimizations.py` 锁定。我们不能破坏这个契约。

**解决过程。** 新增独立的 `agent_tasks` 表（`id / task_type / status / input_json / steps_json / result_json / llm_used / reason / created_at / finished_at`），保留 `/api/agent/runs` 的 410 契约不动，新增：

- `POST /api/agent/tasks`：创建并执行任务；
- `GET /api/agent/tasks?status=&limit=`：任务列表与状态筛选；
- `GET /api/agent/tasks/{task_id}`：单任务步骤回放。

前端新增 `/agent` 任务台：顶部四个指标卡（任务状态、步骤、工具调用、引用条数），中部步骤时间线（步骤名 / 工具 / 耗时 / 状态 / 摘要），底部展示任务结果、引用出处与最近任务，并支持按状态筛选与点击引用展开原文。

### 1.4 P3：领域定制前后，用代码而不是感觉来对比

**探索思路。** 如果让模型自己评价「领域版更好」，结论不可信。必须固定同一输入、两组提示词、同一输出契约，四项指标全部由 Python 统计。

**解决过程。** 在 `server/prompts.py` 新增 `COMPARE_PROMPTS`（generic / domain 两组，各适配 sentence 与 option）与 `COMPARE_REQUIREMENT`；在 `server/llm.py` 新增公开函数 `complete_json`，对比模块统一通过它调用模型；新增 `server/agent_compare.py`：

| 指标 | 统计口径 |
| --- | --- |
| `term_hits` | 输出文本命中 21 个考研领域术语的次数 |
| `structure_score` | 必需 JSON 字段的非空比例（0–100） |
| `citation_count` | 匹配 `[出处：…]` 或「第 X 段第 X 句」的条数 |
| `json_valid` | 输出能否解析为 JSON 对象 |

接口 `POST /api/agent/compare` 入参 `kind=sentence|option` 与 `id`。无 `LLM_API_KEY` 时返回 `status=skipped` 并说明原因，**不产出任何估算指标**；有 Key 时才真实调用两组提示词。

**验证方式。** 四个指标都是独立纯函数，各有一条单测固定口径：`_count_terms`、`_structure_score`、`_citation_count`、`_parse_json`。例如输入 `{"main":"主干","clauses":["定语从句"],...,"note":"[出处：…] 第2段第1句"}` 时，`term_hits=3`、`structure_score=40`、`citation_count=2`。另一条用例让领域组补齐 5 个字段，`structure_score` 从 20 提升到 100，delta 为 80。

### 1.5 P4：把任务级行为写进测试

原有 152 项测试覆盖接口、数据、迁移、审计，但对「任务步骤顺序、工具选择、失败降级」没有断言。Beta 新增：

| 文件 | 用例数 | 覆盖点 |
| --- | --- | --- |
| `server/tests/test_agent_task.py` | 16 | 五步顺序、每步工具名、落库回放、同日幂等、force 新建、空库降级、诊断失败、组装失败、列表筛选 |
| `server/tests/test_agent_compare.py` | 15 | 四项指标纯函数、部分结构分、JSON 围栏解析、无 Key skipped、生成失败 failed、delta 计算、非法 kind |
| `server/tests/test_agent_api.py` | 11 | 三个任务接口契约、状态筛选、404/422、X-Request-ID、compare skipped、410 契约保留 |

补测试时也踩到真实约束：`question_bank.import_batch` 要求一个 Text 必须完整包含 21–25 五道题，最初夹具只造 1 题，导入直接失败。我们按真实题库规则补全五题，而不是放宽校验逻辑。

### 1.6 P5：把「只能本机跑」改造成可交付的单进程服务

**探索思路。** 项目没有 Dockerfile / nginx / 静态托管。部署方案比较三种：局域网直连（0 元、现场最稳）、cloudflared 临时隧道（0 元、依赖外网）、云服务器 + FastAPI 静态托管（约 10–30 元/月、长期可用）。

**解决过程。** 在 `server/app.py` 末尾加入条件式静态托管：检测到 `web/dist` 存在时，`/assets` 挂 `StaticFiles`，非 `/api` 的深链接回落 `index.html`；不存在时保持原有 JSON 根路由，不影响后端独立运行。新增 `start-local.bat`（单进程 8000，自动打印局域网地址）与 `docs/beta-sprint/02-部署与上线.md`（构建、启动、验证清单、已知限制）。

**构建与启动验证：** `cd web && npm run build` 通过（`tsc -b` 无类型错误，Vite 转换 1971 个模块）；`start-local.bat` 启动后 `/api/health` 返回 200，`/` 与 `/agent` 均返回 SPA HTML，静态 JS 返回 200。

### 1.7 P6：演示素材

按发布会要求整理 13 页 PPT 结构与逐页演讲稿，并设计两位随机同学的 3 分钟体验脚本：一位跑 Agent 任务并点开引用，一位做一道真题看陷阱归因，主持人现场指向 `tool_trace` 回答「为什么不是模型编的」。

---

## 二、特色功能：领域 Agent 的实际应用

### 2.1 代表性领域任务

「考研英语每日学习任务」不是单轮问答，而是一次完成：

> 读取学习报告 → 找出薄弱题型与到期词 → 选定 1 篇真题/1 个长难句/1 道题 → 词库取证 → 真题取证 → 组装今日任务 → 落库归档。

学生打开 `/agent` 点一次按钮，就能拿到一份带出处、可执行、可回放的学习任务。

### 2.2 与软件系统的集成

| 集成点 | 实现 |
| --- | --- |
| 工具层 | 复用 `check_syllabus_vocab`、`search_past_exams`、`get_report`，不重写检索逻辑 |
| 数据层 | 任务步骤写入 `agent_tasks`；学习状态来自 `practice_records`、`user_vocab_book` |
| API 层 | `POST /api/agent/tasks`、`GET /api/agent/tasks`、`GET /api/agent/tasks/{id}` |
| 前端 | `/agent` 任务台 + 左侧导航 + 全局快捷面板「跑一次学习任务」 |
| 模型层 | `llm.polish_chat` 只润色 `compose` 的文字；`tool_trace`、`citations` 永远由后端产生 |

### 2.3 领域定制前后

对比接口固定同一材料与同一 JSON 契约：

- 通用组使用 `COMPARE_PROMPTS["generic"]`，明确「不掌握考研大纲、真题出处或命题规律」；
- 领域组使用 `COMPARE_PROMPTS["domain"]`，要求按「找主干→剥离从句→划分修饰→组合精译→语法点与生词」输出，并强制标注出处。

四项指标由 `agent_compare.py` 统计，避免模型自评。**对比接口四项实测指标：`[待实测回填：配置真实 Key 后 sentence 与 option 各一组，填入 term_hits / structure_score / citation_count / json_valid 两组数值]`。**

### 2.4 实际运行效果

- 真实库副本执行一次任务：5 步全部 `ok`，耗时各 1ms 级，引用 4 条，输出 5 个板块。
- 同日第二次请求：`reused=true`，不重复执行。
- 空库场景：`status=degraded`，`select` 失败、后续 3 步 `skipped`、`persist` 成功，接口返回 200 而不是 500。
- 无 Key 场景：`llm_used=false`，使用确定性模板，功能不中断。

### 2.5 截图与录屏位置（发布前实拍回填）

| 编号 | 文件 | 页面与动作 |
| --- | --- | --- |
| 图 1 | `assets/beta-01-dashboard.png` | 首页工作台全貌 |
| 图 2 | `assets/beta-02-agent-entry.png` | `/agent` 顶部「生成今日学习任务」按钮与双 Tab |
| 图 3 | `assets/beta-03-agent-timeline.png` | SSE 五步时间线 + 三张行动卡 |
| 图 4 | `assets/beta-04-agent-citations.png` | 引用列表点击展开的真题原文 |
| 图 5 | `assets/beta-05-options-trap.png` | 阅读真题选错后的陷阱类型与定位句 |
| 图 6 | `assets/beta-06-compare.png` | 「领域增强对比」Tab 双栏 + 四项指标 |
| 图 7 | `assets/beta-07-admin-monitor.png` | 后台「Agent 任务」卡片与最近任务列表 |
| 录屏 | `assets/beta-demo-1min.mp4` | 1 分钟完整演示：首页 → 跑任务 → 时间线 → 展开引用 |

### 2.6 P1/P2 产品化精修（v1.1.0-beta）

- **学情驱动智能选题与换题**：`_select()` 读取 `plan_settings.exam_type`，按「未做过且命中薄弱题型 → 未做过 → 已做过」三级排序；`force=true` 时读取最近 3 条 `agent_tasks` 的 `targets.question_id` 并避开。本机实测连续两次生成分别命中第 34 题与第 39 题，不再固定同一题。
- **跨页面一键直达**：`result.targets` 提供 `passage_id / sentence_id / question_id`；任务台三张行动卡分别跳转 `/wordbook?mode=review`、`/sentence?sentenceId=...`、`/options?questionId=...`。
- **SSE 分步流式**：`iter_daily_study()` 逐步产出事件，`POST /api/agent/tasks/stream` 按 `event: step`（5 次）→ `event: done`（完整任务）推送；前端时间线逐步亮灯，异常自动回退同步接口。本机实测一条任务产生 6 个事件（5 step + 1 done）。
- **领域增强对比 Tab**：`/agent` 第二 Tab 支持 sentence / option 两类材料，左右双栏展示通用 vs 领域输出，四项指标（`term_hits`、`structure_score`、`citation_count`、`json_valid`）以进度条与差值呈现；无 Key 时返回 `skipped` 并说明原因。
- **首页与侧栏产品化**：备考目标卡支持英语一/英语二、考试日期、每日时长、目标分；首页/侧栏移除 SQLite/FastAPI 术语；`ErrorBoundary` 包裹学生端与管理端路由；`request()` 默认 30s、对话与对比 60s 超时并转中文提示；任务台与首页加载态改为 `animate-pulse` 骨架。
- **后台监控接入 `agent_tasks`**：`GET /api/admin/monitor` 新增 `tasks` 字段（`total`、`by_status`、`llm_used`、`avg_duration_ms`、`daily`、`recent` 最近 10 条），监控页新增「Agent 任务」卡片与「最近 Agent 任务」列表。本机实测：任务总数 9、状态全部 succeeded、平均耗时 6ms。

---

## 三、自动化单元测试

### 3.1 测试规模

| 指标 | Alpha 基线 | Beta 当前 |
| --- | --- | --- |
| 测试文件 | 16 | **19** |
| 用例总数 | 152 passed / 49 subtests | **213 passed / 49 subtests** |
| 执行耗时 | 4.52s | **3.78s** |
| 新增 Agent 用例 | 0 | **42** |

复跑命令与真实输出：

```bash
cd server
python -m pytest tests -q
# 213 passed, 2 warnings, 49 subtests passed in 3.78s
```

前端生产构建：`cd web && npm run build` 通过（`tsc -b` 无类型错误，Vite 转换 1971 个模块；产物 `dist/index.html` 1.02 kB、CSS 54.77 kB、JS 480.25 kB）。

### 3.2 关键断言（节选）

| 断言 | 文件 |
| --- | --- |
| 步骤顺序必须为 `diagnose → select → evidence → compose → persist` | `test_agent_task.py:81` |
| 每步必须返回 `tool`、`status`、`duration_ms`，耗时非负 | `test_agent_task.py:96` |
| 落库步骤与 POST 返回步骤完全一致 | `test_agent_task.py:103` |
| 同日重复创建返回同一 `task_id` 且 `reused=true` | `test_agent_task.py:119` |
| 空库时 `select` 失败、后续步骤 `skipped`、`persist` 仍成功 | `test_agent_task.py:133` |
| 诊断抛错时任务 `degraded` 且后续业务步骤全部 `skipped` | `test_agent_task.py:148` |
| 四项指标纯函数口径固定（term_hits / structure / citation / json） | `test_agent_compare.py:65` |
| 无 Key 必须 `skipped` 且三组指标为 `null` | `test_agent_compare.py:107` |
| 三个任务接口 200/404/422 契约、`X-Request-ID` 存在 | `test_agent_api.py:81` |
| `/api/agent/runs` 仍返回 410 | `test_agent_api.py:139` |
| `result.targets` 8 个字段完整（passage / sentence / question / words） | `test_agent_task.py:114` |
| `force=true` 连续两次生成不同题目 | `test_agent_task.py:135` |
| SSE 必须 5 个 `step` + 1 个 `done`，步名固定 | `test_agent_api.py:191` |
| 监控 `tasks.by_status` 精确计数且旧字段保留 | `test_admin_monitor.py:197` |

> pytest 截图位置：`assets/beta-08-pytest.png`（终端执行 `cd server && python -m pytest tests -q` 后截图）。

---

## 四、团队协作记录与 PR 表

### 4.1 协作记录

| 日期 | 事项 | 结果 |
| --- | --- | --- |
| 12-04 | Beta 启动与基线核查 | 确认 152 项测试、0 tag；锁定 P1–P6 六个问题 |
| 12-04 | B1 Agent 任务执行器 | `agent_task.py` 五步链路、`agent_tasks` 建表、3 个接口；真实库副本 5 步成功 |
| 12-04 | B2 领域定制对比 | `agent_compare.py` 四项指标、两组提示词；无 Key 正确 skipped |
| 12-04 | B3 测试与前端 | 新增 42 例，全量 194 项；`/agent` 页面构建通过（P1/P2 后 213 项） |
| 12-04 | B4 静态托管与发布 | 单进程托管、`start-local.bat`、部署说明、`v1.0.0-beta` tag 与 Release |
| 12-04 | P1 产品化精修 | `exam_type` 画像、真学情选题与换题、`targets` 直达、首页/侧栏去工程味；全量 202 项 |
| 12-04 | P2 流式与容错 | SSE 流式任务、领域增强对比 Tab、监控接入 `agent_tasks`、`ErrorBoundary`；全量 213 项 |
| 待定 | 发布会 | PPT、演讲稿、现场体验与答辩 |

### 4.2 PR 记录（实测后回填）

| PR | 标题 | 状态 | 验收命令与结果 |
| --- | --- | --- | --- |
| [待实测回填：PR 编号] | B1 agent_tasks 表 + 五步任务执行器 + 任务接口 | [待实测回填：Open / Merged] | `pytest tests -q` → [待实测回填：结果] |
| [待实测回填：PR 编号] | B2 领域定制对比 + 四项确定性指标 | [待实测回填：Open / Merged] | `pytest tests -q` → [待实测回填：结果] |
| [待实测回填：PR 编号] | B3 Agent 任务台 + 42 个后端用例 | [待实测回填：Open / Merged] | `npm run build` + `pytest tests -q` → [待实测回填：结果] |
| [待实测回填：PR 编号] | B4 静态托管 + 发布材料 | [待实测回填：Open / Merged] | `start-local.bat` + `git tag` → [待实测回填：结果] |

> 实际提交数与 PR 数以 GitHub 仓库为准，发布前统一回填，不在正文估算。

---

## 五、成员体会与收获

> 以下为占位，**严禁代写充数**。请 13 位成员本人各写不少于 100 字，由本人确认后替换。

**黄俊翔（项目经理）**

[待本人填写：Beta 冲刺体会与收获，不少于 100 字]

**王泽炜（Agent 编排）**

[待本人填写：Beta 冲刺体会与收获，不少于 100 字]

**陈韦融（数据）**

[待本人填写：Beta 冲刺体会与收获，不少于 100 字]

**黄炜杰（执行轨迹）**

[待本人填写：Beta 冲刺体会与收获，不少于 100 字]

**金若曦（视觉）**

[待本人填写：Beta 冲刺体会与收获，不少于 100 字]

**越长智（内容）**

[待本人填写：Beta 冲刺体会与收获，不少于 100 字]

**洪豊幀（工具层）**

[待本人填写：Beta 冲刺体会与收获，不少于 100 字]

**王世豪（LLM / 评测）**

[待本人填写：Beta 冲刺体会与收获，不少于 100 字]

**谭段昊（后端测试）**

[待本人填写：Beta 冲刺体会与收获，不少于 100 字]

**邱福铭（前端联调）**

[待本人填写：Beta 冲刺体会与收获，不少于 100 字]

**王伟浩（部署运维）**

[待本人填写：Beta 冲刺体会与收获，不少于 100 字]

**陈封（内容核验）**

[待本人填写：Beta 冲刺体会与收获，不少于 100 字]

**邓杰（测试复核）**

[待本人填写：Beta 冲刺体会与收获，不少于 100 字]

---

## 六、仓库与使用方式

- 仓库：<https://github.com/H3HN/kaoyan-english-agent>
- 版本：`v1.1.0-beta`（含 P1/P2 产品化精修）
- 启动：`start-local.bat`（单进程 8000，自动打印本机与局域网地址）
- API 文档：<http://127.0.0.1:8000/docs>
- 部署说明：`docs/beta-sprint/02-部署与上线.md`
- 现场体验地址/二维码：`[待实测回填：发布会当日局域网地址与二维码图片路径]`
- 公网部署状态：`[待实测回填：已完成公网部署则填 IP:端口；未完成则保留此句：本次未完成公网部署，将在课程总结博客补交可访问方式]`