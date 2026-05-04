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

"""
双 Scope 记忆存储系统

实现用户 (user) 和项目 (project) 两个作用域的记忆存储，支持：
- Markdown 文件格式存储（带 frontmatter）
- 相关性搜索
- 自动索引重建（200 行/25KB 上限）
- 30 天衰减算法
"""

import os
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any
import yaml


@dataclass
class MemoryEntry:
    """
    记忆条目数据类

    Attributes:
        name: 记忆名称，用作文件名和唯一标识
        description: 单行描述，用于快速索引
        type: 记忆类型 (user | feedback | project | reference)
        content: 记忆正文内容
        scope: 作用域 ('user' | 'project')
        confidence: 可靠性评分 (0.0-1.0)
        source: 来源 ('user' | 'model' | 'tool')
        last_used_at: 最后使用时间 (ISO 日期字符串)
        conflict_group: 冲突组标签，用于处理矛盾记忆
    """
    name: str
    description: str
    type: str
    content: str
    scope: str = "user"
    confidence: float = 1.0
    source: str = "user"
    last_used_at: str = field(default_factory=lambda: datetime.now().isoformat())
    conflict_group: Optional[str] = None

    def to_frontmatter(self) -> str:
        """将记忆条目转换为 YAML frontmatter 格式"""
        data = {
            "name": self.name,
            "description": self.description,
            "type": self.type,
            "scope": self.scope,
            "confidence": self.confidence,
            "source": self.source,
            "last_used_at": self.last_used_at,
        }
        if self.conflict_group:
            data["conflict_group"] = self.conflict_group

        return yaml.dump(data, allow_unicode=True, default_flow_style=False)

    @classmethod
    def from_frontmatter(cls, frontmatter: str, content: str) -> "MemoryEntry":
        """从 YAML frontmatter 创建记忆条目"""
        data = yaml.safe_load(frontmatter)
        return cls(
            name=data.get("name", ""),
            description=data.get("description", ""),
            type=data.get("type", "user"),
            content=content,
            scope=data.get("scope", "user"),
            confidence=float(data.get("confidence", 1.0)),
            source=data.get("source", "user"),
            last_used_at=data.get("last_used_at", datetime.now().isoformat()),
            conflict_group=data.get("conflict_group"),
        )


class MemoryStore:
    """
    双 Scope 记忆存储类

    管理用户和项目两个作用域的记忆存储，支持保存、删除、搜索等操作。

    Attributes:
        workspace: 工作目录路径
        user_dir: 用户记忆目录 (user_memories/)
        project_dir: 项目记忆目录 (project_memories/)
        index: 内存索引，加速搜索
    """

    # 索引重建阈值
    MAX_INDEX_LINES = 200
    MAX_INDEX_SIZE_KB = 25

    def __init__(self, workspace: str):
        """
        初始化记忆存储

        Args:
            workspace: 工作目录的绝对路径
        """
        self.workspace = Path(workspace)
        self.user_dir = self.workspace / "user_memories"
        self.project_dir = self.workspace / "project_memories"
        self.index: Dict[str, Dict[str, MemoryEntry]] = {"user": {}, "project": {}}

        self._ensure_directories()
        self._load_index()

    def _ensure_directories(self) -> None:
        """确保记忆存储目录存在"""
        self.user_dir.mkdir(parents=True, exist_ok=True)
        self.project_dir.mkdir(parents=True, exist_ok=True)

    def _get_scope_dir(self, scope: str) -> Path:
        """
        获取指定作用域的目录

        Args:
            scope: 作用域 ('user' | 'project')

        Returns:
            对应作用域的路径

        Raises:
            ValueError: 当作用域不合法时
        """
        if scope == "user":
            return self.user_dir
        elif scope == "project":
            return self.project_dir
        else:
            raise ValueError(f"Invalid scope: {scope}. Must be 'user' or 'project'")

    def _get_file_path(self, name: str, scope: str) -> Path:
        """
        获取记忆文件路径

        Args:
            name: 记忆名称（不含扩展名）
            scope: 作用域

        Returns:
            完整的文件路径
        """
        scope_dir = self._get_scope_dir(scope)
        return scope_dir / f"{name}.md"

    def _load_index(self) -> None:
        """从磁盘加载所有记忆到内存索引"""
        for scope in ["user", "project"]:
            self.index[scope] = {}
            scope_dir = self._get_scope_dir(scope)

            if not scope_dir.exists():
                continue

            for file_path in scope_dir.glob("*.md"):
                try:
                    entry = self._read_memory_file(file_path)
                    if entry:
                        self.index[scope][entry.name] = entry
                except Exception as e:
                    print(f"Warning: Failed to load memory file {file_path}: {e}")

    def _read_memory_file(self, file_path: Path) -> Optional[MemoryEntry]:
        """
        读取记忆文件并解析为 MemoryEntry

        Args:
            file_path: 文件路径

        Returns:
            MemoryEntry 对象，解析失败返回 None
        """
        try:
            content = file_path.read_text(encoding="utf-8")
            return self._parse_entry(content)
        except Exception:
            return None

    def _parse_entry(self, content: str) -> Optional[MemoryEntry]:
        """
        解析带 frontmatter 的记忆内容

        期望格式：
        ---
        name: example
        description: Example memory
        type: user
        ---
        记忆正文内容...

        Args:
            content: 文件完整内容

        Returns:
            MemoryEntry 对象，解析失败返回 None
        """
        # 匹配 frontmatter 块
        frontmatter_match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)", content, re.DOTALL)

        if not frontmatter_match:
            return None

        frontmatter = frontmatter_match.group(1)
        body_content = frontmatter_match.group(2)

        return MemoryEntry.from_frontmatter(frontmatter, body_content.strip())

    def _format_memory_file(self, entry: MemoryEntry) -> str:
        """
        格式化为完整的记忆文件内容

        Args:
            entry: 记忆条目

        Returns:
            完整的 Markdown 文件内容（含 frontmatter）
        """
        frontmatter = entry.to_frontmatter()
        return f"---\n{frontmatter}---\n\n{entry.content}"

    def save_memory(self, entry: MemoryEntry) -> bool:
        """
        保存记忆到存储

        Args:
            entry: 要保存的记忆条目

        Returns:
            保存是否成功

        Raises:
            ValueError: 当记忆条目不合法时
        """
        if not entry.name or not entry.name.strip():
            raise ValueError("Memory name cannot be empty")

        if entry.scope not in ["user", "project"]:
            raise ValueError(f"Invalid scope: {entry.scope}")

        try:
            file_path = self._get_file_path(entry.name, entry.scope)
            content = self._format_memory_file(entry)
            file_path.write_text(content, encoding="utf-8")

            # 更新内存索引
            self.index[entry.scope][entry.name] = entry

            # 检查是否需要重建索引
            self._check_rebuild_index(entry.scope)

            return True
        except Exception as e:
            print(f"Error saving memory {entry.name}: {e}")
            return False

    def delete_memory(self, name: str, scope: str) -> bool:
        """
        删除指定记忆

        Args:
            name: 记忆名称
            scope: 作用域

        Returns:
            删除是否成功
        """
        try:
            file_path = self._get_file_path(name, scope)

            if file_path.exists():
                file_path.unlink()

            # 从索引中移除
            if name in self.index.get(scope, {}):
                del self.index[scope][name]

            return True
        except Exception as e:
            print(f"Error deleting memory {name}: {e}")
            return False

    def search_memories(self, query: str, scope: str) -> List[Dict[str, Any]]:
        """
        搜索相关记忆

        使用关键词匹配和时效性加权计算相关性分数。

        Args:
            query: 搜索查询
            scope: 作用域过滤，传入'all'搜索全部

        Returns:
            按相关性排序的记忆列表，每项包含 entry 和 score
        """
        results = []
        query_lower = query.lower()

        scopes_to_search = ["user", "project"] if scope == "all" else [scope]

        for search_scope in scopes_to_search:
            for name, entry in self.index.get(search_scope, {}).items():
                score = self._calculate_relevance(entry, query_lower)

                if score > 0:
                    results.append({
                        "entry": entry,
                        "score": score,
                        "scope": search_scope,
                    })

        # 按分数降序排序
        results.sort(key=lambda x: x["score"], reverse=True)
        return results

    def _calculate_relevance(self, entry: MemoryEntry, query_lower: str) -> float:
        """
        计算记忆与查询的相关性分数

        考虑因素：
        - 关键词匹配度（名称、描述、内容）
        - 时效性（最近使用的优先级更高）
        - 可靠性评分

        Args:
            entry: 记忆条目
            query_lower: 小写化的查询字符串

        Returns:
            0-1 之间的相关性分数
        """
        score = 0.0

        # 名称匹配（权重最高）
        if query_lower in entry.name.lower():
            score += 0.5

        # 描述匹配
        if query_lower in entry.description.lower():
            score += 0.3

        # 内容匹配
        if query_lower in entry.content.lower():
            score += 0.2

        # 如果没有关键词匹配，尝试分词匹配
        if score == 0:
            query_words = query_lower.split()
            for word in query_words:
                if word in entry.name.lower():
                    score += 0.15
                elif word in entry.description.lower():
                    score += 0.1
                elif word in entry.content.lower():
                    score += 0.05

        # 应用时效性衰减
        recency_factor = self._calculate_recency(entry.last_used_at)
        score *= recency_factor

        # 应用可靠性加权
        score *= entry.confidence

        return min(score, 1.0)

    def _calculate_recency(self, last_used_at: str) -> float:
        """
        计算时效性因子（30 天衰减算法）

        使用指数衰减函数：
        - 当天使用：1.0
        - 7 天前：约 0.76
        - 15 天前：约 0.5
        - 30 天前：约 0.14
        - 60 天前：约 0.02

        Args:
            last_used_at: ISO 格式的时间戳

        Returns:
            0.0-1.0 之间的时效性因子
        """
        try:
            last_used = datetime.fromisoformat(last_used_at)
            days_ago = (datetime.now() - last_used).days

            if days_ago <= 0:
                return 1.0

            # 指数衰减，半衰期约 10 天
            decay_factor = 0.93  # 每天衰减 7%
            recency = decay_factor ** days_ago

            return max(0.01, min(1.0, recency))
        except Exception:
            return 0.5  # 解析失败时返回默认值

    def _check_rebuild_index(self, scope: str) -> None:
        """
        检查是否需要重建索引

        Args:
            scope: 作用域
        """
        scope_dir = self._get_scope_dir(scope)

        if not scope_dir.exists():
            return

        # 计算总行数和大小
        total_lines = 0
        total_size = 0

        for file_path in scope_dir.glob("*.md"):
            try:
                total_lines += file_path.read_text(encoding="utf-8").count("\n")
                total_size += file_path.stat().st_size
            except Exception:
                continue

        # 检查是否超过阈值
        if total_lines > self.MAX_INDEX_LINES or total_size > self.MAX_INDEX_SIZE_KB * 1024:
            self._rebuild_index(scope)

    def _rebuild_index(self, scope: str) -> None:
        """
        重建指定作用域的索引

        当索引超过阈值（200 行或 25KB）时调用，重新从磁盘加载所有记忆。

        Args:
            scope: 作用域
        """
        scope_dir = self._get_scope_dir(scope)
        self.index[scope] = {}

        if not scope_dir.exists():
            return

        for file_path in scope_dir.glob("*.md"):
            try:
                entry = self._read_memory_file(file_path)
                if entry:
                    self.index[scope][entry.name] = entry
            except Exception as e:
                print(f"Warning: Failed to rebuild index for {file_path}: {e}")

    def get_memory(self, name: str, scope: str) -> Optional[MemoryEntry]:
        """
        获取单个记忆

        Args:
            name: 记忆名称
            scope: 作用域

        Returns:
            MemoryEntry 对象，不存在返回 None
        """
        return self.index.get(scope, {}).get(name)

    def list_memories(self, scope: str) -> List[MemoryEntry]:
        """
        列出指定作用域的所有记忆

        Args:
            scope: 作用域

        Returns:
            记忆条目列表
        """
        return list(self.index.get(scope, {}).values())

    def update_last_used(self, name: str, scope: str) -> bool:
        """
        更新记忆的最后使用时间

        Args:
            name: 记忆名称
            scope: 作用域

        Returns:
            更新是否成功
        """
        entry = self.get_memory(name, scope)
        if not entry:
            return False

        entry.last_used_at = datetime.now().isoformat()
        return self.save_memory(entry)
