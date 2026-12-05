# 一页 · Python 程序设计学习智能体

把一门 Python 课，读成适合你的那一本。

先通过对话/问卷建立画像，再按画像生成讲解文档、练习题、思维导图和代码案例，
用练习结果反过来调整学习路径。不是通用聊天机器人，内容来自课程知识库并标注来源。

## 技术栈

| 层 | 实际使用 |
|---|---|
| 前端 | Vue 3 + Vite 5 + Vue Router 4 + Pinia |
| 后端 | Python 3.11 + FastAPI + Uvicorn（SSE 流式） |
| 数据库 | **MySQL 8**（`pymysql` + `dbutils` 连接池，库名 `agents`） |
| 向量检索 | **FAISS**（`IndexFlatIP`），离线 TF-IDF + SVD 模型 |
| 向量维度 | **51 维**（由训练语料的 SVD 成分数决定，不是 256/2560） |
| 大模型 | 讯飞星火 4.0Ultra（WebSocket） |

> 两个历史遗留，别被名字骗了：
> - `backend/app/db/sqlite_client.py` 实际是 MySQL 客户端，不是 SQLite。
> - `requirements.txt` 里的 `chromadb` 是早期依赖，当前检索走 FAISS，未使用 ChromaDB。

## 快速启动

### 后端

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
# 在 backend/.env 配置：SPARK_APP_ID / SPARK_API_KEY / SPARK_API_SECRET / MYSQL_PASSWORD
uvicorn main:app --reload --port 8000
```

依赖本地 MySQL 8，库名 `agents`（首次启动自动建表）。

### 前端

```bash
cd frontend
npm install
npm run dev
```

打开 http://127.0.0.1:5173 ，`/api` 会代理到 `http://localhost:8000`。

## 目录结构

```
backend/
  app/
    api/        # 路由：auth / session / chat / profile / resources / learning-path / evaluation
    core/       # orchestrator（意图分发）、SSE 管理、LLM 客户端
    agents/     # 8 个智能体：画像 / 文档 / 导图 / 阅读 / 出题 / 代码 / 路径 / 答疑
    rag/        # FAISS + 离线 embedding + 检索器
    db/         # MySQL 连接池
  config/
    courses/python/   # 课程包：知识图谱、prompts、题目模板
  data/
    knowledge_base/   # learning_paths.json、教材/习题数据
    models/           # TF-IDF + SVD 模型
    index/            # FAISS 索引
frontend/
  src/
    views/      # 对话 / 画像 / 资源 / 路径 / 评估 / 登录 / 问卷
    components/ # 布局、聊天、资源、画像组件
    stores/     # Pinia：chat / profile / path / stream
docs/
  images/     # 界面截图
```

## 页面

- **对话**：每日封面 → 对话；支持后台生成、跨页不中断、搜索并跳转
- **画像**：知识基础、认知水平雷达、学习风格、目标、节奏
- **资源**：文档 / 导图 / 题目 / 代码的贴纸墙，支持预览
- **路径**：4 条课程路径（基础 / 网络安全 / 数据分析 / AI），严格顺序解锁
- **评估**：掌握度、投入度、练习正确率、学习效率

## 界面

**登录**：左侧用四步机制和一个真实示例，讲清楚"它是做什么的"。

![登录页](docs/images/login.png)

**每日封面**：每天第一次进入时出现，建议来自学习路径里未完成的主题。

![每日封面](docs/images/cover.png)

**画像**：知识基础、Bloom 认知雷达、学习风格与目标。

![画像](docs/images/profile.png)

**资源**：文档、导图、题目、代码以贴纸墙呈现。

![资源](docs/images/resources.png)

**路径**：当前主线只开放一个主题，练完解锁下一节。

![学习路径](docs/images/path.png)

**思维导图**：默认是层级大纲，图形作为可切换视图。

![思维导图](docs/images/mindmap.png)

## 测试

后端单元测试使用 pytest，目前覆盖文本清洗的 5 个边界用例：

```bash
cd backend
.venv/Scripts/python.exe -m pytest -q
```

在 VS Code 里：左侧「测试」图标 → 选择 pytest → 解释器选 `backend/.venv/Scripts/python.exe` → Run All Tests。

## 文档

- `系统架构文档.md`：系统分层、路由、SSE、数据表
- `知识库架构文档.md`：知识图谱、FAISS 索引与检索流程
