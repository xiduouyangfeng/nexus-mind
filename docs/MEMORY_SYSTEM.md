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

# 🧠 Xyne 长期记忆系统 v1.0

> 实现方案：轻量级 SQLite + 用户级跨 Chat 记忆 + 敏感信息脱敏

---

## 📋 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│                    对话流程                                  │
├─────────────────────────────────────────────────────────────┤
│  用户消息 → 加载记忆上下文 → LLM 推理 → 生成回复 → 保存记忆  │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│                   记忆存储层 (SQLite)                        │
├─────────────────────────────────────────────────────────────┤
│  • user_memories: 用户对话历史（脱敏后）                      │
│  • user_profiles: 用户画像（偏好、属性）                      │
└─────────────────────────────────────────────────────────────┘
```

---

## ✅ 已实现功能

### 1. 记忆存储 (`user_memory.py`)
- ✅ 用户级记忆（跨 Chat 共享）
- ✅ 敏感信息自动脱敏（手机号、身份证、邮箱等）
- ✅ 关键词提取（用于后续检索）
- ✅ 用户画像管理（偏好、属性）

### 2. 记忆集成 (`memory_integration.py`)
- ✅ 对话开始时自动加载记忆上下文
- ✅ 对话结束时自动保存交互
- ✅ 简单规则提取用户画像
- ✅ 记忆统计与清理

### 3. 安全特性
- ✅ 敏感信息正则脱敏
- ✅ 本地 SQLite 存储（不上传云端）
- ✅ 用户数据隔离

---

## 📁 文件结构

```
memory/
├── user_memory.py           # 核心记忆模块
├── memory_integration.py    # 集成接口
├── MEMORY_SYSTEM.md         # 本文档
└── user_memory.db           # SQLite 数据库（自动创建）
```

---

## 🚀 使用方法

### 方式一：自动模式（推荐）

在每次对话中，系统会自动：
1. 加载该用户的长期记忆作为上下文
2. 对话结束后保存新的交互

**当前限制**：由于 OpenClaw 架构限制，需要手动在关键节点调用以下函数。

### 方式二：手动调用

```python
from memory.memory_integration import (
    on_conversation_start,
    on_conversation_end,
    get_memory_context,
    get_user_stats
)

# 1. 对话开始 - 获取记忆上下文
memory_context = on_conversation_start(
    user_id="<USER_OPEN_ID>",
    chat_id="current_chat_id"
)
# 将 memory_context 添加到 system prompt

# 2. 对话结束 - 保存交互
messages = [
    {"role": "user", "content": "用户消息"},
    {"role": "assistant", "content": "助手回复"}
]
on_conversation_end(user_id, messages)

# 3. 查看统计
stats = get_user_stats(user_id)
print(f"总记忆数: {stats['total_memories']}")
```

---

## 📝 记忆内容示例

### 存储的记忆格式
```json
{
  "user_id": "<USER_OPEN_ID>",
  "role": "user",
  "content": "我的手机号是[PHONE]，请帮我查快递",
  "timestamp": 1718985600,
  "keywords": ["手机号", "快递"]
}
```

### 注入的上下文格式
```
=== 长期记忆 ===
【用户画像】
- 称呼：<USER_NAME>
- 时区：GMT+8

【近期对话记忆（最近48小时）】

会话: ...chat_xxx
👤 你好，我是<USER_NAME>
🤖 你好 <USER_NAME>！

【记忆提示】以上是你的长期记忆中的用户画像和近期对话摘要...
=== 记忆结束 ===
```

---

## 🔒 脱敏规则

以下信息会被自动替换：

| 类型 | 示例 | 脱敏后 |
|------|------|--------|
| 手机号 | 13800138000 | [PHONE] |
| 身份证号 | 310101199001011234 | [ID_CARD] |
| 银行卡号 | 6222021234567890123 | [BANK_CARD] |
| 邮箱 | jacky@example.com | [EMAIL] |
| 密码/密钥 | password: 123456 | [CREDENTIAL] |

---

## 📊 当前状态

### <USER_NAME> (<USER_OPEN_ID>)
- **总记忆数**: 待统计
- **用户画像**: 待构建
- **记忆跨度**: 从 2026-03-06 开始

---

## 🔄 后续优化方向

1. **向量检索**: 集成 ChromaDB，实现语义搜索
2. **LLM 画像提取**: 用 LLM 自动总结用户偏好
3. **记忆压缩**: 长对话自动摘要，减少 token 消耗
4. **记忆权重**: 重要信息标记，优先召回

---

## 🗑️ 数据清理

如需清除所有记忆：
```python
from memory.memory_integration import clear_user_memory
clear_user_memory(user_id="xxx", confirm=True)
```

或删除数据库文件：
```bash
rm ~/.openclaw/workspace/memory/user_memory.db
```

---

*系统版本: v1.0 | 创建时间: 2026-03-06*
*作者: Xyne*
