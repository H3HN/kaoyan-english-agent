# 考研英语智学 Agent · 学习平台

面向考研英语一/英语二的阅读训练工作台，仓库包含两个部分：

| 目录 | 形态 | 说明 |
| --- | --- | --- |
| `server/` | FastAPI + SQLite | 领域知识库、四个工具、三类工作流、PDF 自动导入与学习状态持久化 |
| `web/` | React 19 + Vite + Tailwind CSS v4 | 学生工作台含学习计划及后台管理页面，通过 `/api` 调用后端 |

## 启动后端（FastAPI）

```bash
cd server
../.venv/bin/uvicorn app:app --host 0.0.0.0 --port 8000 --reload
# http://localhost:8000/docs
```

首次启动自动初始化 `server/data/app.db`，导入 5,064 条考研词库、2 篇示例文章、8 个句子切片、3 道题、8 条陷阱规则与演示学习数据。

仓库当前共享题库为 **72篇、360题、1362句、6份拆句缓存**，用于基础练习，不代表全部经过人工教学审核。首次启动后端前执行 `python server/scripts/setup_team.py`，校验随附快照后在全新数据库恢复并开放基础练习（已有数据库拒绝覆盖；失败不发布半成品目标）。详见[队友复现指南](docs/队友复现指南.md)和[题库清单](docs/IMPORTED-EXAMS.md)。

题库保存在 `server/data/demo_snapshot.json`，不含个人学习记录、密钥或原始PDF。单独运行 `load_demo.py` 仍只恢复草稿；`setup_team.py` 额外校验并开放基础练习，不冒充人工解析审核。模型功能需要队友自行配置API。

## 本次后端阶段交接

王世豪已完成部分与后端队友待接续的原文定位工作，见[阶段交接说明](docs/王世豪-阶段交接.md)。首次运行见[队友复现指南](docs/队友复现指南.md)。

## 启动 React 工作台

```bash
cd web
npm install
npm run dev
# http://localhost:5173
```

Vite 已配置 `/api` 代理到 `http://127.0.0.1:8000`。

生产构建：

```bash
cd web
npm run build
npm run preview
```

## 账号与多用户

系统需要登录后使用。每个账号的单词本、练习记录、学习计划和 Agent 任务按 `user_id` 隔离，互不影响。

首次初始化会创建一个默认账号承接原有演示数据：

```text
用户名：demo
密码：demo123456
```

上线或多人使用前务必修改密码：

```powershell
cd server
..\.venv\Scripts\python.exe scripts/set_password.py --username demo --password 你的新密码
```

登录相关配置在 `server/.env`：

| 配置 | 默认值 | 说明 |
| --- | --- | --- |
| `DEFAULT_USERNAME` / `DEFAULT_USER_PASSWORD` | `demo` / `demo123456` | 仅在数据库还没有账号时生效 |
| `SESSION_DAYS` | `30` | 登录会话有效期 |
| `ALLOW_REGISTRATION` | `1` | 是否允许用户自行注册；`0` 为关闭 |
| `COOKIE_SECURE` | `0` | HTTPS 部署时设为 `1` |

已有 `app.db` 会自动迁移：旧单词、记录、计划和设置归入默认账号，题库内容保持共享。

## 设计系统

- 画布：`#F8FAFC`；卡片：`#FFFFFF` + `#E2E8F0` 边框 + 轻阴影。
- 深色 Banner：`#1E293B`，16px 圆角；普通卡片 12px；按钮 / Tag 8px。
- 功能色：蓝（拆解）、绿（正确 / 定制）、青（知识）、黄（复习）、紫（AI / 练习）、红（错误 / 对照）。
- 左侧 240px 固定导航，右侧自适应工作区；指标行宽屏 4 列。
- 所有功能卡片带 4px 左色条，悬浮时 `-translate-y-0.5` + `shadow-md`。

## 前后端边界

- 前端：只负责页面、交互与工具链可视化；通过 `web/src/lib/api.ts` 调用 `/api`。
- 后端：SQLite 领域库、`check_syllabus_vocab` / `search_past_exams` / `add_to_vocab_book` / `record_trap_mistake` 四个工具，以及句子 / 选项 / 对话三类工作流。
- 状态：单词本与答题记录写入 SQLite；前端仍保留 `localStorage` 作为离线兜底。
- 生成层：工具检索与状态写入是确定性的；证据敏感问题直接返回工具结果，只有开放讲解使用 DeepSeek，`tool_trace` 与真题出处始终来自工具层，LLM 失败自动回退。
- 团队建库：通过 `server/scripts/question_bank.py` 批量导入 JSON 草稿、生成解析、人工审核并发布；PDF 是可选的 JSON 预处理来源，学生端无导入入口。旧 HTTP 导入接口返回 410。
- 文章选择：阅读训练、长难句拆解、AI 对话仅从 SQLite 读取已发布篇章。更正后撤回草稿并重新审核发布。操作见 [题库建库与发布说明](docs/题库建库与发布操作说明.md)。
- 数据：公共考研词库（BSD-3-Clause）与随附阅读题库；数量以当前快照及审计报告为准。词频是当前入库语料的统计，不是历年考研全量频次。首次安装恢复题库时会按现有规则清理冲突的无引用示例草稿，不覆盖学习历史。

## 文档

- [王世豪：题库质量审计与安全恢复验收](docs/王世豪-题库质量保障.md)

- [团队题库建库、审核、发布与更正（当前入口）](docs/题库建库与发布操作说明.md)
- [王世豪：第一阶段导入可靠性修改记录](docs/王世豪-真题导入修改说明.md)

历史文档中的页面导入、直接加载快照即学习等描述，以当前建库发布说明为准。

- [本地启动与配置教程](docs/LOCAL-SETUP.md)
- [前后端分离架构](docs/ARCHITECTURE.md)
- [已导入真题清单](docs/IMPORTED-EXAMS.md)
- [答辩演示与追问准备](docs/DEFENSE-NOTES.md)
- [软件工程答辩项目档案](docs/PROJECT-DOSSIER.md)
- [后端运行说明](server/README.md)
- [前端运行说明](web/README.md)

## 团队

福大智联 · 2026 秋软工实践。
