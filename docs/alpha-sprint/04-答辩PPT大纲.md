# 福大智联-Alpha 冲刺答辩 PPT 大纲

> 现场时长：15 分钟以内（PPT 讲解 + 作品演示 10 分钟，机动 5 分钟）
> 页数：16 页
> 配图：`progress-curve.png`、`burndown-chart.png`（同目录，可直接插入）
> 汇报人：1 人全程主讲（答辩前确认具体人选），不安排成员轮流发言
> 口径：以下数据与 `output/福大智联-alpha冲刺答辩.pptx` 页面原文一致，不在讲稿中另造数字

---

## 第 1 页 封面（10 秒）

- 标题：考研英语智学 Agent · Alpha 冲刺答辩 · 福大智联
- 副标题：工具负责事实 · 模型负责表达 · 数据库负责状态
- 角标：13 人 · 5 类角色 / 14 天冲刺周期 / 13 个提交 · 3 天 / 38 个新增文件 / 152 项测试通过
- 讲稿要点：说明后面每个数字都来自仓库、数据库或可复跑脚本，现场可逐条核对。

## 第 2 页 一页速览（30 秒）

- 标题：产品不是聊天框；一句真题走完四个动作
- 例句：2023 英语一 Text 3 第 1 段第 2 句（`sentence_id = auto_366f70fa_s2`）
- 规模数字：5,064 词条 / 72 篇题库 / 360 题 / 1,362 句 / 48 个接口 / 12 张表
- 四个动作：看懂句子（1,362 句、6 份拆解）/ 做对题目（360 题、每篇 5 题、8 类陷阱）/ 记住词汇（33 条熟词僻义）/ 形成反馈（`practice_records`、`/api/report`）
- 讲稿要点：四个动作对应 9 个学生端页面，原句可在 `/api/sentences` 查到。

## 第 3 页 成员分工与预期计划（40 秒）

- 13 人、5 类角色：统筹/文档、后端/Agent、题库质量、数据库、证据定位、设计系统、题库内容、工具层、接口回归、前端联调、部署/恢复、内容核验、测试/校对
- 表格：成员/学号、角色、冲刺期具体交付（文件名与行数）、占比；占比合计 100%，由队长核定
- 预期计划：14 天 6 个改进项 G1–G6
- 讲稿要点：说明每一行交付都能打开文件核对，不是口头分工。

## 第 4 页 实际进度（30 秒）

- 标题：三天 13 个提交，具体改了什么
- 四条代表性提交：
  - 11-09 `feat(backend)`：`app.py` 835 行，错误模型/请求 ID/证据路径
  - 11-09 `feat(plan)`：`plan.py` 367 行，每日上限 `min(到期词, 15)`
  - 11-09 `feat(admin)`：`admin_api.py` 579 行，3 个后台页面
  - 11-10 `feat(bank)`：`bank_audit.py` 382 行，692 项人工义务
- 数据：`git log --date=short`；冲刺前 24 个提交，冲刺期新增 13 个，当前 37 个；11-11 至 11-20 无代码提交
- 讲稿要点：主动说明后十天做的是联调、审计验收与答辩材料。

## 第 5 页 燃尽图（30 秒）

- 图：`burndown-chart.png`
- 任务单位：6 项改进
- 验收证据：G1 `test_api_optimizations.py` 176 行 / G2 `test_plan.py` 260 行 / G3 `test_admin_*.py` 648 行、3 页 / G4 `audit-latest.md` 730 行 / G5 152 passed、49 subtests / G6 tag 与 release 未创建
- 实际路径：11-09 完成 G1–G3，11-10 完成 G4–G5，G6 列为交付前 P0
- 讲稿要点：主动说明 G6 延后，不掩饰；仓库当前 0 个 tag。

## 第 6 页 遇到的问题与解决（70 秒）

| 问题 | 解决 |
| --- | --- |
| `setup_team.py` 旧版硬编码 68 篇 340 题，快照实际 72 篇 360 题 1,362 句 | 先校验清单/ID/引用/题号/选项/答案 6 类字段，临时库恢复成功后原子创建，拒绝覆盖已有库 |
| 题库质量无法量化 | `bank_audit.py` 382 行：只读连接 + 一致性读事务，稳定 ID（如 `audit-3c9e944d6071ec3630c42b75`），报告 diff 新增 0 / 消失 0 / 持续 692 |
| 2025 英语二 Q31/Q32 答案标签歧义 | PDF 第 72—73 页跨页；样本 20 题中 2 题 pending；不放宽匹配规则，交人工按页码核对，记录来源 SHA256 与页码 |
| 后台只有原型 | `admin_api.py` 579 行 + 工作台 582 / 知识库 796 / 监控 274 行；题库扩到 72 篇 360 题 |
| 原始记录 | `docs/王世豪-题库质量保障.md`、`docs/quality/audit-latest.md`、`setup_team.py` |

## 第 7 页 实际架构（50 秒）

- 五层：React 工作台 → `/api` → FastAPI → SQLite → DeepSeek（仅开放讲解）
- 前端：React 19 + Vite + TypeScript + Tailwind CSS 4；`pages` 9 页 4,803 行、`admin` 4 页 1,923 行
- 后端：FastAPI + Pydantic 2，48 个接口；`app.py` 835 行、`workflows.py` 710 行、`tools.py` 736 行（4 个工具）、`admin_api.py` 579 行、`plan.py` 367 行、`bank_audit.py` 382 行
- 数据：SQLite（WAL、外键），12 张表
- 规模：Python 11,500 行，TS/TSX 9,707 行
- 旧形态：Streamlit MVP 保留可运行
- 讲稿要点：前端不直连数据库、不持有 LLM key；接口清单见 `/openapi.json`，表结构见 `server/db.py`。

## 第 8 页 一次请求的调用链（40 秒）

- 示例：提交一道选项题（`POST /api/workflow/options`）
- 路径：前端 → `question_id` 取 `exam_questions` → 工具 `record_trap_mistake` → `practice_records` +1 行 → 返回 `is_correct` / `selected_trap`
- 真实请求：`question_id = auto_366f70fa_q31`、`user_answer = B`；2023 英语一 Text 3 第 31 题，推理题，答案 A，`location_status = pending`
- 响应：`is_correct: false`、`selected_trap: 过度推理`、`citations`、`tool_trace`
- 落库：`practice_records` 与 `agent_runs`
- 讲稿要点：刷新 `/api/report` 正确率与薄弱题型立即变化，状态真的落库。

## 第 9 页 数据模型（30 秒）

- 12 张表分三组：词库与题库 5 张（syllabus_vocabulary、exam_passages、exam_sentences、exam_questions、trap_rules）、学习状态 4 张（user_vocab_book、practice_records、study_plans、plan_settings）、运行记录 3 张（agent_runs、sentence_breakdowns、bank_events）
- 字段示例：`syllabus_vocabulary(word, level, exam_frequency)`、`practice_records(question_id, is_correct, trap_type)`、`bank_events(revision, action, actor, snapshot_json)`
- 索引与外键：`exam_sentences.passage_id`、`practice_records.question_id`；WAL 模式
- 讲稿要点：事实表只增不改，题库变更走 `bank_events` 留痕，学习记录不受内容更新影响。

## 第 10 页 测试工作安排与工具（50 秒）

- 标题：152 个测试，7.4 秒，一条命令
- 安排：模块自测 → PR 前回归 → 冲刺末全量验收
- 命令：`cd server && python -m pytest tests -q`
- 工具：pytest + FastAPI TestClient + 内存 SQLite + 只读事务
- 新增/扩展测试文件：`test_plan.py` 260、`test_admin_api.py` 252、`test_admin_knowledge.py` 251、`test_bank_audit.py` 227、`test_setup_team.py` 206、`test_evidence_locator.py` 193、`test_chat_workflow.py` 180、`test_api_optimizations.py` 176、`test_unique_constraint.py` 150、`test_admin_monitor.py` 145、`test_exam_import.py` 135、`test_report.py` 94、`test_request_id.py` 90、`test_bank_sample.py` 70
- 讲稿要点：不 mock 数据库核心读写，不依赖网络与真实模型，队友 clone 后可复跑。

## 第 11 页 测试评述（40 秒）

- 标题：0 项结构错误，不等于 0 个问题
- 后端：152 passed + 49 subtests，7.4 秒
- 题库：快照与恢复库均 0 项确定性结构错误
- 人工核验义务 692 项：72 篇 + 360 题 + 219 定位（143 pending + 76 跨句）+ 40 解析 + 1 偏移
- 样本：2025 英语二 20 题，18 答案 + 72 份解析匹配，Q31/Q32 pending
- 报告：`audit-latest.md` 730 行、`audit-restored.md` 1,436 行、`sample-2025-en2.md` 75 行
- 讲稿要点：主动说明测试边界，不用"0 错误"宣称"全部教学正确"。

## 第 12 页 作品演示（4 分钟）

演示顺序与每步时长：

1. 长难句（60 秒）：选 2023 英语一 Text 3 第 1 段第 2 句，看五步拆解 + 工具链 + 出处标签
2. 选项题（50 秒）：第 31 题选 B 提交，看 `is_correct=false` + 过度推理陷阱
3. 报告页（40 秒）：不刷新数据接口直接切报告，正确率下降、薄弱题型 +1
4. 计划页（40 秒）：生成本周计划并勾选一项，`study_plans.status` 变为 done
5. 后台（50 秒）：知识库搜索 + 监控页，看 72 篇列表、`bank_events` 留痕
6. OpenAPI（20 秒）：打开 `8000/docs`，48 个接口与请求模型

兜底：演示库异常时执行 `python server/scripts/setup_team.py` 重新恢复（72 篇 / 360 题，约 30 秒）。
演示前检查：后端已启动、数据库已恢复、浏览器缩放 110%、关闭无关标签页。

## 第 13 页 与 ChatGPT 的三个差异（30 秒）

| 维度 | 直接问 ChatGPT | 本系统（可现场验） |
| --- | --- | --- |
| 事实来源 | 靠模型记忆，可能编造年份与出处 | SQLite 工具返回大纲等级、`exam_frequency`、`source_label`；验证 `/api/tools/check-vocab?word=subject` |
| 可追溯 | 通常只给结论，无法定位到句 | 回答带 `citations`，精确到年份 + 篇目 + 段 + 句；验证长难句页"真题溯源" |
| 状态联动 | 关掉对话即丢失上下文 | 写出 `practice_records` / `user_vocab_book`，报告页即时变化；验证 `/api/report` |

- 工具层 4 个：`check_syllabus_vocab`、`search_past_exams`、`add_to_vocab_book`、`record_trap_mistake`
- 讲稿要点：不是模型更强，而是把事实、出处和状态交还给工具与数据库。

## 第 14 页 不足与下一步（30 秒）

| 不足 | 具体数字 / 现状 | 下一步 | 优先级 |
| --- | --- | --- | --- |
| 人工核验未完成 | 692 项：72 篇 + 360 题 + 219 定位 + 40 解析 + 1 偏移 | 按篇分批核对并回写 triage | P0 |
| 版本发布缺失 | 0 个 tag / 0 个 release | 打 `v1.0.0-alpha` 并写变更说明 | P0 |
| 考频口径有限 | 5,064 词条的频次仅基于 1,362 句切片 | 导入全量真题后重跑统计 | P1 |
| 单用户、无权限 | 无登录，仅 `require_admin` 头部校验 | 账号体系与数据隔离方案 | P1 |
| 复习算法简化 | `plan.py` 每日复习上限 15 词，未实现 SM-2 | 升级间隔算法并补测试 | P2 |
| 前端未进 CI | `npm run build` 依赖人工执行 | 接入构建与类型检查流水线 | P2 |

## 第 15 页 成员体会（40 秒）

- 13 格：每格写"一件具体的事 + 一句结论"
- 讲法：由汇报人统一串讲，不安排 13 位成员逐个发言，也不要求每人现场说一句
- 讲稿要点：挑 4 条带数字的展开（如 `plan.py` 367 行、692 项义务、快照 8 篇→72 篇、工具测试 193 行），其余一句带过；"具体的事"均可在 git log 或文档中查到

## 第 16 页 结尾（40 秒）

- 标题：现场可验证
- 三条可复跑命令：`pytest` → 152 passed / 7.4s；审计 → 0 结构错误 / 692 人工义务；`setup_team.py` → 72 篇 / 360 题 / 1,362 句
- 仓库：<https://github.com/H3HN/kaoyan-english-agent>
- 一句话收束：十四天，把"设计得很好"变成"可以验收"

---

## 时间分配表

| 环节 | 页数 | 时长 |
| --- | --- | --- |
| 开场与项目速览 | 1–2 | 40 秒 |
| 分工与进度 | 3–5 | 100 秒 |
| 问题与架构 | 6–9 | 190 秒 |
| 测试 | 10–11 | 90 秒 |
| 作品演示 | 12 | 240 秒 |
| 差异、不足、体会、结尾 | 13–16 | 140 秒 |
| 合计 | 16 页 | 约 13 分 20 秒，留 1 分 40 秒机动 |

> 不提交 Vlog 后，原 5 分钟视频时间可用于延长作品演示或增加现场问答，但总时长仍须控制在 15 分钟内。

---

## 视觉规范

- 背景 `#F8FAFC`，标题 `#1E293B`，强调色 `#2563EB`，警示 `#DC2626`
- 正文不小于 20pt，表格不小于 16pt，图表占页面 60% 以上
- 每页只讲一个结论，标题写成判断句而不是名词短语
- 图表直接使用同目录 PNG，不重新截图