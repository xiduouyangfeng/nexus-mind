# ==========================================
# OpenClaw Memory System - Config Loader
# ==========================================
import os

def _get_workspace():
    """获取工作目录: 环境变量 > 配置文件 > 默认"""
    env = os.environ.get("OPENCLAW_WORKSPACE")
    if env: return env
    for cp in [
        os.path.join(os.path.dirname(__file__), "..", "config", "memory_config.yaml"),
        os.path.join(os.path.dirname(__file__), "..", "..", "config", "memory_config.yaml"),
        os.path.expanduser("~/.openclaw/workspace/config/memory_config.yaml"),
    ]:
        if os.path.exists(cp):
            try:
                import yaml
                with open(cp) as f:
                    cfg = yaml.safe_load(f)
                    if cfg and "workspace" in cfg:
                        return cfg["workspace"]
            except: pass
    return os.environ.get("HOME", "/home/user") + "/.openclaw/workspace"

WORKSPACE = _get_workspace()

# OpenClaw 记忆检索系统 v1.0

## 概述

基于关键词匹配的本地记忆检索系统，无需下载任何模型，离线可用。

## 架构

```
┌─────────────────────────────────────────────────┐
│              记忆检索 API 服务                    │
│         (FastAPI, 端口 8765)                     │
├─────────────────────────────────────────────────┤
│  MemorySearch (记忆检索器)                        │
│  ├─ 关键词检索 (BM25 排序)                       │
│  └─ 元数据过滤 (分类、日期等)                     │
├─────────────────────────────────────────────────┤
│  BM25 检索引擎                                   │
│  ├─ 分词器 (支持中文/英文)                        │
│  └─ BM25 评分算法                               │
├─────────────────────────────────────────────────┤
│  数据源                                          │
│  ├─ memory/*.md (对话历史)                       │
│  ├─ memory/important_* (重要记录)                 │
│  ├─ memory/skill-notes/ (技能笔记)               │
│  ├─ memory/long_term/ (长期记忆)                  │
│  └─ SOUL.md, USER.md, TOOLS.md 等               │
└─────────────────────────────────────────────────┘
```

## 安装

### 依赖

- Python 3.8+
- FastAPI
- Uvicorn

### 安装依赖

```bash
pip install fastapi uvicorn
```

### 可选：中文分词

```bash
pip install jieba
```

## 使用

### 1. 索引记忆文件

```bash
# 增量索引（只处理新增/修改的文件）
python3 scripts/index_memory.py

# 全量重建
python3 scripts/index_memory.py --force

# 查看索引状态
python3 scripts/index_memory.py --status
```

### 2. 搜索

```bash
# 快速搜索
python3 scripts/index_memory.py --search "项目进度"

# 指定返回数量
python3 scripts/index_memory.py --search "Ollama" --limit 5

# 关键词检索
python3 scripts/index_memory.py --search "记忆系统" --method keyword
```

### 3. API 服务

```bash
# 启动 API 服务
python3 scripts/search_api.py

# 后台运行
nohup python3 scripts/search_api.py > logs/search_api.log 2>&1 &

# 使用 systemd 服务
sudo cp scripts/search-api.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable search-api
sudo systemctl start search-api
```

### 4. API 接口

#### 健康检查

```bash
curl http://localhost:8765/health
```

#### 搜索

```bash
curl -X POST http://localhost:8765/search \
  -H "Content-Type: application/json" \
  -d '{"query": "项目进度", "limit": 5}'
```

#### 索引统计

```bash
curl http://localhost:8765/stats
```

#### 重建索引

```bash
curl -X POST http://localhost:8765/index -d '{"force": true}'
```

## 文件结构

```
~/.openclaw/workspace/
├── memory/
│   ├── vector_index.py          # 记忆检索器核心
│   └── vector_index/
│       ├── index.json           # 索引数据
│       └── index_meta.json      # 索引元数据
├── scripts/
│   ├── search_api.py            # API 服务
│   ├── index_memory.py          # 索引脚本
│   └── search-api.service       # systemd 服务文件
└── memory/                      # 记忆文件目录
    ├── *.md                     # 对话历史
    ├── important_*.md           # 重要记录
    └── ...
```

## 配置

### 环境变量

- `SEARCH_API_PORT`: API 服务端口（默认 8765）
- `PYTHONPATH`: Python 路径（默认 ~/.openclaw/workspace）

### 配置参数

在 `vector_index.py` 中可调整：

- `max_chunk_size`: 段落最大长度（默认 500）
- `overlap`: 段落重叠长度（默认 100）
- `k1`, `b`: BM25 参数（默认 1.5, 0.75）

## 性能

- 索引速度: ~5 秒/100 文件
- 检索速度: < 10ms/次
- 内存占用: ~50MB（8000 段落）

## 限制

- 当前版本仅支持关键词检索，不支持语义检索
- 中文分词依赖 jieba（可选）
- 索引数据存储在内存中，重启后自动加载

## 未来计划

- [ ] 支持语义检索（sentence-transformers）
- [ ] 支持向量数据库（ChromaDB）
- [ ] 支持分布式检索
- [ ] 支持可视化界面
