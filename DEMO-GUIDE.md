# 一键演示包使用说明

> 适用：2026-11-21 现场答辩演示
> 包里已含代码、演示数据库快照、启动脚本，**不需要 git clone，也不需要手动建库**。
> 演示同学只需要双击 `DEMO-START.bat`。

---

## 一、演示机要求

| 项目 | 要求 | 说明 |
| --- | --- | --- |
| 系统 | Windows 10 / 11 | 脚本是 .bat，Mac 请用 `start-local.bat` 的等价命令 |
| Python | 3.11 或 3.12 | 安装时勾选 **Add python.exe to PATH** |
| Node.js | 20 或更高（建议 LTS） | 前端开发服务器需要；**没有 Node 前端起不来** |
| 网络 | 首次运行需要 | 第一次要装 Python 依赖和前端依赖，之后可离线重复启动 |
| 路径 | 建议纯英文，如 `D:\demo\` | 中文路径个别工具会出问题；至少不要放桌面深层目录 |

检查是否装了：

```bat
python --version
node -v
npm -v
```

缺 Node 时可在 PowerShell 执行：`winget install OpenJS.NodeJS.LTS`，装完**关掉所有命令行窗口**再双击脚本。

---

## 二、包内文件

```
demo1/
├─ DEMO-START.bat        一键启动（装依赖 + 建库 + 起前后端 + 开浏览器）
├─ DEMO-CHECK.bat        演示前自检（环境 / 数据库 / Key / 端口 / 152 项测试）
├─ DEMO-STOP.bat         一键停止 8000 和 5173
├─ DEMO-GUIDE.md         本文件
├─ server/               后端（FastAPI + SQLite）
│  ├─ .env.example       配置模板，首次启动会自动复制成 .env
│  ├─ data/demo_snapshot.json   演示数据快照（72 篇 / 1362 句 / 360 题）
│  └─ scripts/setup_team.py     首次建库脚本（START 自动调用）
├─ web/                  前端（React + Vite）
└─ docs/                 答辩材料、设计文档、审计报告
```

> 包里**故意不带** `server/.env`、`server/data/app.db`、`.venv`、`web/node_modules`：
> 前两个由脚本自动生成，后两个在演示机上首次安装。这样包更小，也不会把你的 Key 发给别人。

---

## 三、第一次使用（演示前一天做一遍）

1. 解压到一个纯英文路径，例如 `D:\demo\demo1`。
2. 双击 `DEMO-START.bat`，等它依次显示 `[1/6]` 到 `[6/6]`。
3. 第一次会自动安装依赖，约 2-5 分钟，看到下面这段就算成功：

```
============================================================
  STARTUP COMPLETE
  Workspace:  http://localhost:5173
  API docs:   http://127.0.0.1:8000/docs
  Admin token: dev-admin
  Stop with:  DEMO-STOP.bat
============================================================
```

> 启动脚本的提示是英文（为了避免中文编码在不同 Windows 上乱码），常见提示对照：
> `Python not found` = 没装 Python；`Node.js not found` = 没装 Node.js；
> `Port 8000 is already in use` = 上次服务没关，先跑 DEMO-STOP.bat；
> `Startup did not finish` = 启动未完成，按上面提示处理。
> 自检脚本 `DEMO-CHECK.bat` 的输出是中文。

4. 浏览器会自动打开工作台。首次进入使用默认账号 `demo` / `demo123456` 登录；公网演示前请修改密码。按任意键关掉启动窗口（**不要关另外两个服务窗口**）。
5. 双击 `DEMO-CHECK.bat` 自检，确认最后一行是「自检完成：可以开始演示」。
6. 双击 `DEMO-STOP.bat` 停止。至此环境已经就绪，正式演示时启动只要十几秒。

> 如果这台机器确实没有 Node.js、又来不及装，可以只演示后端：
> 先打开命令行执行 `set DEMO_BACKEND_ONLY=1`，再运行 `DEMO-START.bat`，
> 会只起后端并自动打开 `http://127.0.0.1:8000/docs`，用 Swagger 演示 48 个接口。

---

## 四、填写 API Key（你要求的留空项）

首次启动后，`server\.env` 会自动生成，内容与 `server\.env.example` 一致，`LLM_API_KEY` 是空的：

```ini
LLM_API_KEY=
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_MODEL=deepseek-chat
```

填写方法：

1. 用记事本打开 `demo1\server\.env`。
2. 在 `LLM_API_KEY=` 后面直接粘贴 Key（形如 `sk-xxxx`），**等号两边不要加空格和引号**。
3. 保存，然后运行一次 `DEMO-STOP.bat` 再 `DEMO-START.bat`，配置才生效。
4. 打开 `http://127.0.0.1:8000/api/health`，看到 `"llm_configured":true` 即成功。

没填 Key 也能演示：题库、长难句五步拆解（已预生成的部分）、选项题、单词本、报告、学习计划、后台三页、OpenAPI 都可用；
**新句子的实时 AI 拆解、开放对话会降级**，演示时不要临时输入新句子即可。

---

## 五、正式演示当天的操作

1. 提前 30 分钟，双击 `DEMO-CHECK.bat`，看到：
   - `[ OK ] 演示数据库 — 72 篇 / 1362 句 / 360 题`
   - `[ OK ] 后端测试 — 152 passed`
   - `[ OK ] LLM_API_KEY — 已填写`（如果演示 AI 部分）
2. 双击 `DEMO-START.bat`，等浏览器自动打开 `http://localhost:5173`。
3. 浏览器缩放调到 110%，关闭无关标签页，地址栏保持干净。
4. 按答辩稿第 12 页顺序演示（见下一节）。
5. 结束后双击 `DEMO-STOP.bat`，再关两个黑窗口。

---

## 六、现场六步演示对应位置

| 步骤 | 操作 | 页面位置 |
| --- | --- | --- |
| 1 长难句拆解 | 选最长的一句，看五步拆解，往下滚看调用的工具、出处 | 阅读训练 → 句子精读 |
| 2 选项题 | 选答案提交，先看「缩小范围」，提交后展开陷阱说明，错题写进记录 | 阅读训练 → 题目 |
| 3 学习计划 | 生成计划 → 勾选一项 → 从全局入口回到计划 | 学习计划 / 全局 Dock |
| 4 单词本与报告 | 刚才归档的词出现在单词本，报告页正确率同步变化 | 单词本 / 学习报告 |
| 5 后台三页 | 输入令牌 `dev-admin`，看工作台、知识库、监控 | `/admin` |
| 6 接口契约 | 打开 `http://127.0.0.1:8000/docs` 展示 OpenAPI | Swagger UI |

演示中如果页面报错，先说「这是演示库数据问题，恢复脚本可以重建」，然后继续下一步，**不要在现场排查**。
演示库可随时重建：删掉 `server\data\app.db`，重新运行 `DEMO-START.bat`，会自动从快照恢复。

---

## 七、常见问题

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| 提示「未找到 Node.js」 | 机器没装 Node | 装 LTS 版后重开脚本；或换一台演示机 |
| 提示「未找到 Python」 | 没装或没勾 PATH | 重装 Python 并勾选 Add to PATH |
| `npm install` 失败 | 网络 / 源问题 | 脚本会自动换国内镜像重试；仍失败就用手机热点 |
| `pip install` 失败 | 网络 / 源问题 | 脚本会自动换清华源重试 |
| 8000 或 5173 被占用 | 上次服务没关 | 双击 `DEMO-STOP.bat`，再启动 |
| 浏览器打不开 | 前端还在编译 | 等 10-20 秒刷新；看前端窗口是否有报错 |
| 页面空白、接口 404 | 后端没起来 | 看后端窗口日志，访问 `http://127.0.0.1:8000/api/health` |
| 后台三页 401 | 令牌没填/填错 | 登录框输入 `dev-admin` |
| AI 讲解不可用 | Key 没填或没重启 | 填 `server\.env` 后重启服务 |
| 中文路径报错 | 工具对中文路径兼容差 | 把整个 demo1 移到 `D:\demo\` 再运行 |

---

## 八、演示前一天务必确认

- [ ] 在**演示用的那台机器**上跑过一次 `DEMO-START.bat`，确认能打开工作台
- [ ] 跑过 `DEMO-CHECK.bat`，测试 152 项通过
- [ ] 需要演示 AI 的话，`server\.env` 已填 Key 且 health 显示 `llm_configured:true`
- [ ] 六步演示在本地完整走过一遍，知道每一页在哪里点
- [ ] 准备一个 U 盘备份整个解压后的目录（含 `.venv` 和 `web\node_modules`），断网也能换机演示
- [ ] 知道备用方案：`http://127.0.0.1:8000/docs` 可以直接演示后端接口，不依赖前端