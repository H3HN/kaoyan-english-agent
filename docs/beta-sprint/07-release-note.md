# v1.0.0-beta Release Note

> 版本：`v1.0.0-beta`
> 发布日期：2026-12-04（发布会前）
> 仓库：<https://github.com/H3HN/kaoyan-english-agent>

---

## 一、本次发布内容（覆盖 D1–D5）

### D1 Agent 任务执行器

- 新增 `server/agent_task.py`（394 行）：
  - 任务类型 `daily_study`，固定 5 步：`diagnose → select → evidence → compose → persist`；
  - 每步统一返回 `{step, tool, args, summary, duration_ms, status, citations}`；
  - 任意业务步骤异常：该步 `failed`、后续业务步骤 `skipped`、任务 `degraded` 并写入 `reason`；
  - 无 LLM Key 时 `compose` 走确定性模板，任务仍成功且 `llm_used=false`；
  - 同一天重复创建返回 `reused=true`，不重复生成。

### D2 任务接口与数据表

- `server/db.py` 新增 `agent_tasks` 表（含 `reason` 降级原因）与幂等迁移；
- 新增 `create_agent_task` / `list_agent_tasks` / `get_agent_task` / `find_today_agent_task`；
- 新增接口：
  - `POST /api/agent/tasks`
  - `GET /api/agent/tasks?status=&limit=`
  - `GET /api/agent/tasks/{task_id}`
- `GET /api/agent/runs` 的 410 契约保持不变。

### D3 领域定制对比

- `server/prompts.py` 新增 `COMPARE_PROMPTS`：`generic` / `domain` 两组，各适配 `sentence` / `option`；
- `server/llm.py` 新增 `complete_json` 公开函数；
- `server/agent_compare.py` 四项纯函数指标：`term_hits` / `structure_score` / `citation_count` / `json_valid`；
- `POST /api/agent/compare`：无 Key 返回 `skipped`，非法 `id` 返回 404，非法 `kind` 返回 422。

### D4 前端 Agent 任务台

- 新增 `/agent` 页面，提供一键执行、五步时间线、引用展开、状态筛选、降级原因提示与移动端适配；
- 左侧导航与全局 Dock 增加入口；
- 前端生产构建通过：`npm run build`（1971 modules，`dist` 已生成）。

### D5 自动化测试

- 新增 3 个测试文件、42 个 Agent 用例：
  - `server/tests/test_agent_task.py`：16 例
  - `server/tests/test_agent_compare.py`：15 例
  - `server/tests/test_agent_api.py`：11 例
- 原 152 项测试零删除；
- 发布前最后一次全量结果：`[待实测回填：最终 pytest 通过数与耗时]`。

---

## 二、安装与启动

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

访问：

- 本机：<http://127.0.0.1:8000>
- 局域网：`start-local.bat` 启动时自动打印
- API 文档：<http://127.0.0.1:8000/docs>

---

## 三、已知限制

1. 无登录与多用户隔离，当前为单用户演示库。
2. 公网部署未在本版本完成，体验地址/二维码以发布会当日现场为准；如未完成，将在课程总结博客补交。
3. 对比接口的真实四项指标需配置 `LLM_API_KEY` 后生成，发布前以实测截图回填。
4. `web/dist` 为构建产物，不进入 Git；部署时需在目标机执行 `npm run build`。

---

## 四、Git tag 与推送命令

```bash
cd demo1

git add -A
git commit -m "release: v1.0.0-beta - agent task runner, domain compare, tests and release kit"

git tag -a v1.0.0-beta -m "Beta release: five-step agent task runner + domain compare + 194 tests + static hosting"
git push origin main
git push origin v1.0.0-beta
```

> 若团队使用 PR 流程，可先推送分支并在 GitHub 创建 PR，合并后再对 `main` 打 tag。

---

## 五、发布检查清单

- [ ] `cd server && python -m pytest tests -q` 全绿
- [ ] `cd web && npm run build` 通过
- [ ] `start-local.bat` 启动后 `/`、`/agent`、`/api/health` 正常
- [ ] `GET /api/agent/runs` 返回 410
- [ ] `server/.env` 未被 Git 跟踪
- [ ] `git tag` 中可见 `v1.0.0-beta`
- [ ] 博客截图与成员体会已由本人回填