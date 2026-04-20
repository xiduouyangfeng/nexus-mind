# 快速启动指南

> 5 分钟快速开始使用 OpenClaw Memory Plugin

---

## 🚀 安装（3 分钟）

### 1. 克隆仓库

```bash
git clone https://github.com/openclaw/openclaw-memory-plugin.git
cd openclaw-memory-plugin
```

### 2. 运行安装脚本

```bash
./install.sh
```

安装脚本会自动：
- ✅ 检查 Python 版本
- ✅ 安装依赖包（chromadb, sentence-transformers）
- ✅ 复制插件文件
- ✅ 创建配置文件
- ✅ 验证安装

### 3. 验证安装

```bash
python3 scripts/test_installation.py
```

看到以下输出表示安装成功：

```
🎉 所有检查通过！插件安装成功！
```

---

## 💡 使用（2 分钟）

### 基础使用

```python
from memory.user_memory import get_memory

# 1. 获取记忆管理器
memory = get_memory()

# 2. 添加记忆
memory.add_memory(
    user_id="user_123",
    role="assistant",
    content="用户喜欢喝无糖咖啡",
    category="preference"  # 分类：preference|task|knowledge|context
)

# 3. 关键词搜索
results = memory.search_memories(
    user_id="user_123",
    keyword="咖啡",
    limit=5
)

# 4. 语义搜索（推荐）
results = memory.semantic_search(
    user_id="user_123",
    query="用户喜欢什么饮品",
    limit=5
)

# 5. 混合搜索（最佳）
results = memory.hybrid_search(
    user_id="user_123",
    query="用户的偏好",
    limit=5
)

# 打印结果
for result in results:
    print(f"{result['content']} (分数：{result.get('semantic_score', 'N/A')})")
```

### 高级使用

```python
from memory.priority_scheduler import get_scheduler

# 1. 获取调度器
scheduler = get_scheduler()

# 2. 问题分类
query = "什么是 Transformer"
query_type, confidence, reason = scheduler.classify_query(query)

print(f"问题类型：{query_type}")
print(f"置信度：{confidence:.0%}")

# 3. 调度决策
decision = scheduler.process_query(query)

print(f"查询顺序：{decision['priority_order']}")
print(f"是否查询 Karpathy: {decision['should_query_karpathy']}")
print(f"是否查询记忆：{decision['should_query_memory']}")
```

---

## ⚙️ 配置

配置文件位置：`~/.openclaw/workspace/memory-config.json`

### 关键配置项

```json
{
  "memory": {
    "enable_classification": true,    // 启用记忆分类
    "auto_deposit": true,             // 自动沉淀
    "deposit_threshold": 0.8          // 沉淀阈值
  },
  "vector_index": {
    "enabled": true,                  // 启用语义检索
    "model_name": "paraphrase-multilingual-MiniLM-L12-v2"
  },
  "scheduler": {
    "enabled": true,                  // 启用智能调度
    "confidence_threshold": 0.6
  }
}
```

---

## 📊 性能基准

运行性能测试：

```bash
python3 scripts/benchmark.py
```

预期结果：

```
调度决策：0.4ms
语义检索：53ms
分类准确率：100%
```

---

## 🐛 常见问题

### Q1: 首次加载很慢？

**A**: 首次使用需要下载语义模型（~500MB），后续会使用缓存。

```bash
# 查看模型缓存位置
ls -lh ~/.cache/huggingface/hub/
```

### Q2: 如何卸载？

**A**: 运行卸载脚本：

```bash
./uninstall.sh
```

### Q3: 如何更新？

**A**: 拉取最新代码并重新安装：

```bash
git pull
./install.sh
```

---

## 📚 更多文档

- [完整使用文档](usage.md)
- [配置说明](configuration.md)
- [API 参考](api.md)
- [FAQ](faq.md)

---

## 🎉 开始使用！

现在你已经掌握了基础知识，开始构建你的智能记忆系统吧！🚀

**记住**：
- 使用 `hybrid_search()` 获得最佳检索效果
- 设置合适的 `deposit_threshold` 控制沉淀质量
- 定期查看性能指标优化配置

**祝你使用愉快！** 🎊
