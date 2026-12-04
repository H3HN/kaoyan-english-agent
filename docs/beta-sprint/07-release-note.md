# v1.1.0-beta Release Note

> 版本：`v1.1.0-beta`（产品化精修版）
> 发布日期：2026-12-04（发布会前封板）
> 仓库：<https://github.com/H3HN/kaoyan-english-agent>

---

## 一、P1/P2 产品化精修（本版重点）

### P1 学情驱动选题与刷题闭环

- `plan_settings` 新增 `exam_type`（英语一 / 英语二 / 不限）；
- `agent_task._select()` 按「未做过且命中薄弱题型 → 未做过 → 已做过」排序，并优先匹配报考科目；
- `force=true` 重生成时读取最近 3 条任务已选 `question_id` 并避开，解决「每次推同一道题」；
- `result.targets` 新增 `passage_id / passage_label / sentence_id / question_id / question_number / question_type / words`；
- `/agent` 三张行动卡一键直达 `/wordbook?mode=review`、`/sentence?sentenceId=...`、`/options?questionId=...`；
- 首页/侧栏去工程术语，新增备考目标内联配置（科目、日期、每日时长、目标分）。

### P2 SSE 流式与全局容错

- `agent_task.iter_daily_study()` 逐步产出事件；
- 新增 `POST /api/agent/tasks/stream`（`text/event-stream`）：5 次 `event: step` + 1 次 `event: done`；
- 前端 `runAgentTaskStream()` 实时点亮步骤时间线，流式异常自动回退 `runAgentTask()`；
- `/agent` 新增「领域增强对比」Tab：左右双栏 + 四项指标进度条/差值；无 Key 返回 `skipped`；
- 新增 `ErrorBoundary`，分别包裹学生端与管理端路由；
- `request()` 默认 30s、对话/对比 60s 超时，`TypeError` 统一转中文提示；
- 任务台与首页加载态改为 `animate-pulse` 骨架屏；
- 后台 `GET /api/admin/monitor` 新增 `tasks` 字段（`total / by_status / llm_used / avg_duration_ms / daily / recent` 最近 10 条），监控页新增「Agent 任务」卡片与「最近 Agent 任务」列表。

---

## 二、基础能力（沿用 D1–D5）

- `daily_study` 固定 5 步：`diagnose → select → evidence → compose → persist`；
- 每步统一 `{step, tool, args, summary, duration_ms, status, citations}`；
- 异常降级：当前步 `failed`、后续业务步骤 `skipped`、整体 `degraded` 并落库 `reason`；
- `POST /api/agent/tasks` 同步接口完全保留；同日重复创建 `reused=true`；
- `GET /api/agent/runs` 仍固定返回 410；
- 题库 72 篇 / 360 题 / 1362 句、词库 5064 条、陷阱规则 8 条均未改动。

---

## 三、质量与验证

| 项目 | 实测 |
| --- | --- |
| 全量测试 | **213 passed / 49 subtests / 3.78s** |
| 测试文件 | 19 个 |
| 累计新增用例 | 61 个（B1–B3 42 + P1/P2 19） |
| 前端构建 | `npm run build` 通过（1972 modules） |
| 演示自检 | `python server/scripts/demo_selfcheck.py` 通过（仅 LLM Key 未填与默认管理员令牌两条 WARN） |

复跑命令：

```bash
cd server && python -m pytest tests -q
cd web && npm run build
```

---

## 四、安装与启动

```bash
# 1. 安装后端依赖
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r server\requirements.txt

# 2. 构建前端（需要 Node.js 20+）
cd web
npm install
npm run build
cd ..

# 3. 准备演示数据（首次）
.venv\Scripts\python.exe server\scripts\setup_team.py

# 4. 单进程启动
start-local.bat
```

访问：<http://127.0.0.1:8000>；局域网地址由 `start-local.bat` 自动打印。

---

## 五、已知限制

1. 无登录与多用户隔离，当前为单用户演示库。
2. `LLM_API_KEY` 未配置时，AI 讲解与领域对比走确定性降级 / `skipped`，不伪造指标。
3. `ADMIN_TOKEN` 仍为演示默认值 `dev-admin`，仅本地演示可用。
4. `web/dist` 为构建产物，不进入 Git；部署时需在目标机执行 `npm run build`。

---

## 六、Git tag 与推送命令

```bash
cd demo1

git add -A
git commit -m "release: v1.1.0-beta - P1/P2 product polish"

git tag -a v1.1.0-beta -m "v1.1.0-beta: smart selection, SSE stream, compare tab, monitoring, error boundary"
git push origin main
git push origin v1.1.0-beta
```

---

## 七、发布检查清单

- [ ] `cd server && python -m pytest tests -q` 全绿（当前 213 passed）
- [ ] `cd web && npm run build` 通过
- [ ] `start-local.bat` 启动后 `/`、`/agent`、`/api/health` 正常
- [ ] `GET /api/agent/runs` 返回 410
- [ ] `server/.env` 未被 Git 跟踪
- [ ] `git tag` 中可见 `v1.1.0-beta`
- [ ] 博客截图与成员体会已由本人回填