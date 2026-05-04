# Nexus Mind v1 → v2 升级说明

## 概述

v1 版本（原 nexus-mind 仓库）提供了基础的记忆存储功能——SQLite 持久化 + ChromaDB 向量索引，共 4 个 Python 模块。但存在以下问题：

1. **硬编码路径** — 代码中写死了 `/home/song/.openclaw/workspace`，无法迁移到其他主机
2. **用户数据耦合** — 配置文件包含特定用户标识
3. **架构单薄** — 缺少会话管理、上下文压缩、反馈学习等关键能力
4. **配置不灵活** — JSON 格式无环境变量支持

v2 版本是一次**全面架构升级**：

- 从实例耦合代码中提取并解耦
- 模块从 4 个扩展到 22 个
- 配置全面参数化，支持环境变量
- 一键安装脚本
- 完全独立，不包含任何原实例数据

## 文件映射

| v1 文件 | v2 位置 | 状态 |
|---------|---------|:----:|
| `memory/user_memory.py` | `src/user_memory.py` | ✅ 保留并增强 |
| `memory/vector_index.py` | `src/vector_index.py` | ✅ 保留并增强 |
| `memory/priority_scheduler.py` | `src/priority_scheduler.py` | ✅ 保留并增强 |
| `memory/query_executor.py` | `src/query_executor.py` | ✅ 保留并增强 |
| `config/memory-config.example.json` | `config/config.example.yaml` | 🔄 JSON → YAML |
| `install.sh` | `install.sh` | 🔄 重写 |
| — | `src/memory_integration.py` | 🆕 新增 |
| — | `src/streaming_session.py` | 🆕 新增 |
| — | `src/context_compaction.py` | 🆕 新增 |
| — | `src/memory_store.py` | 🆕 新增 |
| — | `src/task_store.py` | 🆕 新增 |
| — | `src/feedback_learner.py` | 🆕 新增 |
| — | `src/diagnostic_enhancer.py` | 🆕 新增 |
| — | `src/auto_optimizer.py` | 🆕 新增 |
| — | `src/execution_trace.py` | 🆕 新增 |
| — | `src/cross_task_transfer.py` | 🆕 新增 |
| — | `src/distributed_storage.py` | 🆕 新增 |
| — | `src/fs_memory_storage.py` | 🆕 新增 |
| — | `src/binary_storage.py` | 🆕 新增 |
| — | `src/gc_tuner.py` | 🆕 新增 |
| — | `src/lazy_loader.py` | 🆕 新增 |
| — | `src/memory_optimizer.py` | 🆕 新增 |
| — | `src/vector_optimizer.py` | 🆕 新增 |
| — | `src/dashboard.py` | 🆕 新增 |
| — | `src/extractor/*.py` (4 个) | 🆕 新增 |

## 关键变更

### 1. 路径管理

**v1 (硬编码):**
```python
workspace = "/home/song/.openclaw/workspace"
db_path = f"{workspace}/memory/user_memory.db"
```

**v2 (参数化):**
```yaml
# config/config.yaml
workspace: "${OPENCLAW_WORKSPACE}"
memory:
  db_path: "${workspace}/data/memories/user_memory.db"
```

优先级: 环境变量 `$OPENCLAW_WORKSPACE` > 配置文件 > 默认值

### 2. 配置格式

- v1: `config/memory-config.example.json` (JSON)
- v2: `config/config.example.yaml` (YAML)

YAML 格式更易人工编辑，支持注释和嵌套。

### 3. 新增会话管理

```python
# src/streaming_session.py
class StreamingSession:
    """流式会话管理 - v2 新增"""
    def track(self, session_id, messages):
        """追踪对话生命周期"""
    def compact(self, session_id):
        """压缩长对话，降低 token 消耗"""
```

### 4. 新增记忆提取器

```
src/extractor/
├── memory_extractor.py           # 基础记忆提取
├── enhanced_memory_extractor.py  # 增强提取
├── memory_sync.py                # 同步机制
└── enhanced_memory_sync.py       # 增强同步
```

### 5. 新增反馈学习

```python
# src/feedback_learner.py
class FeedbackLearner:
    """从用户反馈中学习，优化记忆权重"""
```

## 从 v1 迁移

### 如果你已有 v1 实例

```bash
# 1. 备份现有数据
cp ~/.openclaw/workspace/memory/user_memory.db ~/backup/

# 2. 安装 v2
cd nexus-mind-v2
./install.sh ~/.openclaw/workspace

# 3. 迁移数据
python3 -c "
import sqlite3, shutil
# v2 会自动创建新表结构
# 如需保留旧数据，手动迁移
shutil.copy('~/backup/user_memory.db',
            '~/.openclaw/workspace/data/memories/user_memory.db')
"
```

### 如果是全新部署

直接运行 `./install.sh /path/to/workspace` 即可。

## 兼容性

- v2 **不向后兼容** v1 的配置格式（JSON → YAML）
- v2 使用新的目录结构（`src/` 代替 `memory/`，`data/` 代替内联数据目录）
- v1 的 SQLite 数据库结构可在 v2 中使用，但建议运行 `install.sh` 初始化新库

## 提取来源

本升级版从以下 OpenClaw 工作区中提取并解耦：

- 源实例: OpenClaw workspace @ 2026-05-04
- 提取脚本: `extract.py` / `split_packager.py`
- 清理内容: 所有硬编码路径、用户 Open ID、用户名、内网 IP
- 排除内容: SQLite 数据库、ChromaDB 索引、会话日志、auto_learned 基因

---

*升级文档 v2.0.0 | 2026-05-04*
