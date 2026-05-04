# Nexus Mind

> OpenClaw 长期记忆系统 — 从实例耦合到独立可迁移插件

<p align="center">
  <img src="https://img.shields.io/badge/version-2.0.0-blue" alt="version">
  <img src="https://img.shields.io/badge/python-3.10%2B-green" alt="python">
  <img src="https://img.shields.io/badge/license-MIT-lightgrey" alt="license">
</p>

## 📖 项目演进

| 版本 | 发布时间 | 特点 |
|------|----------|------|
| **v1.x** | 2026-03 | 基础 SQLite 记忆 + ChromaDB 向量索引（4 模块，耦合 OpenClaw 实例） |
| **v2.0** | 2026-05 | 全面解耦重构（22 模块，独立迁移，参数化配置，安全脱敏增强） |

> 📋 详细升级说明：[V2_UPGRADE.md](V2_UPGRADE.md)

## 🧠 功能概览

| 组件 | 说明 |
|------|------|
| **SQLite 长期记忆** | 用户级跨会话记忆，敏感信息自动脱敏 |
| **向量索引 (ChromaDB)** | 语义搜索，多语言向量模型 |
| **流式会话管理** | 对话生命周期追踪与压缩 |
| **上下文压缩** | 长对话自动摘要，降低 token 消耗 |
| **优先级调度器** | 基于置信度的记忆检索与路由 |
| **记忆提取器** | 从对话中提取结构化记忆片段 |
| **反馈学习器** | 从用户反馈中优化记忆权重 |
| **分发式存储** | 支持多存储后端 |
| **执行追踪** | 任务执行全链路记录 |

## 🏗️ 架构

```
┌──────────────────────────────────────────────┐
│              Nexus Mind v2.0                 │
├──────────────────────────────────────────────┤
│                                              │
│  用户消息 → 记忆加载 → LLM 推理 → 记忆保存    │
│     │           │                      │     │
│     │    ┌──────┴──────┐        ┌──────┴──┐  │
│     │    │ SQLite 查询  │        │ 脱敏存储  │  │
│     │    │ 向量语义搜索 │        │ 关键词提取 │  │
│     │    │ 优先级调度   │        │ 向量化入库 │  │
│     │    └─────────────┘        └─────────┘  │
│                                              │
│  配置: config/config.yaml                    │
│  数据: data/memories/*.db                    │
│  索引: data/vector_index/                    │
│  会话: data/sessions/                        │
└──────────────────────────────────────────────┘
```

## 🚀 快速开始

```bash
# 1. 克隆仓库
git clone https://github.com/xiduouyangfeng/nexus-mind.git
cd nexus-mind

# 2. 安装
chmod +x install.sh
./install.sh /path/to/your/openclaw/workspace

# 3. 安装依赖
pip install chromadb sentence-transformers pyyaml

# 4. 编辑配置
vim /path/to/your/openclaw/workspace/config/memory_config.yaml
```

## 📂 目录结构

```
nexus-mind/                     # 仓库根目录
├── README.md                   # 项目说明
├── V2_UPGRADE.md               # v1→v2 升级说明
├── install.sh                  # 一键安装脚本
├── .gitignore
├── config/
│   └── config.example.yaml     # 配置模板 (YAML, v2 新增)
├── src/                        # 记忆系统核心 (22 模块)
│   ├── user_memory.py          # SQLite 核心存储
│   ├── memory_integration.py   # 生命周期管理
│   ├── vector_index.py         # ChromaDB 向量索引
│   ├── streaming_session.py    # 流式会话管理
│   ├── context_compaction.py   # 上下文压缩
│   ├── priority_scheduler.py   # 优先级调度
│   ├── memory_store.py         # 通用存储抽象
│   ├── task_store.py           # 任务追踪存储
│   ├── query_executor.py       # 查询执行引擎
│   ├── feedback_learner.py     # 反馈学习
│   ├── diagnostic_enhancer.py  # 诊断增强
│   ├── auto_optimizer.py       # 自动优化
│   ├── execution_trace.py      # 执行追踪
│   ├── cross_task_transfer.py  # 跨任务迁移
│   ├── distributed_storage.py  # 分发式存储
│   ├── fs_memory_storage.py    # 文件系统存储
│   ├── binary_storage.py       # 二进制存储
│   ├── gc_tuner.py             # GC 调优
│   ├── lazy_loader.py          # 延迟加载
│   ├── memory_optimizer.py     # 记忆优化
│   ├── vector_optimizer.py     # 向量优化
│   ├── dashboard.py            # 仪表盘
│   └── extractor/              # 记忆提取器
│       ├── memory_extractor.py
│       ├── enhanced_memory_extractor.py
│       ├── memory_sync.py
│       └── enhanced_memory_sync.py
├── data/                       # 运行时数据 (由 install.sh 初始化)
│   ├── memories/               # SQLite 数据库
│   ├── vector_index/           # ChromaDB 索引
│   ├── sessions/               # 会话记录
│   ├── daily-brief/            # 每日简报
│   ├── long_term/              # 长期记忆
│   └── profile/                # 用户画像
├── docs/                       # 文档
│   ├── MEMORY_SYSTEM.md
│   └── SEARCH_SYSTEM_README.md
└── templates/                  # 模板文件
```

## ⚙️ 配置

```yaml
# config/config.yaml
workspace: "/your/openclaw/workspace"

memory:
  db_path: "${workspace}/data/memories/user_memory.db"
  sanitize_enabled: true
  max_memories_per_query: 20

vector_index:
  enabled: true
  model_name: "paraphrase-multilingual-MiniLM-L12-v2"
  persist_directory: "${workspace}/data/vector_index"
```

支持环境变量覆盖：`$OPENCLAW_WORKSPACE`

## 🔗 与 GEP 自进化引擎联动

Nexus Mind 作为独立记忆系统运行。如需自进化能力，配合使用：

- [openclaw-gep](https://github.com/xiduouyangfeng/nexus-mind) — GEP 自进化引擎

联动模式：GEP 引擎可选依赖 Nexus Mind 读取记忆作为进化信号源。

## 📊 v1 → v2 升级摘要

| 维度 | v1 (nexus-mind) | v2 (本版) |
|------|:---:|:---:|
| Python 模块 | 4 | 22 |
| 配置格式 | JSON | YAML + 环境变量 |
| 路径管理 | 硬编码 | 参数化 |
| 用户数据 | 混入代码 | 完全分离 |
| 记忆存储 | SQLite | SQLite + FS + 分布式 |
| 会话管理 | 无 | 流式会话 + 压缩 |
| 安全脱敏 | 基础正则 | 增强脱敏引擎 |
| 独立部署 | ❌ 需修改代码 | ✅ install.sh 一键 |
| 反馈学习 | 无 | 反馈权重优化 |
| 执行追踪 | 无 | 全链路 trace |

## 📄 许可证

MIT License
