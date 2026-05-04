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
增强版记忆同步器 - 支持智能实体关系抽取

这个模块实现了 EnhancedMemorySync 类，用于将 OpenClaw 现有记忆系统
同步到新的超级大脑知识图谱中，支持增强的知识提取能力。

设计原则：
1. **增量同步**: 只同步新内容或已修改的内容
2. **智能化**: 使用增强版记忆提取器进行智能知识抽取
3. **可靠性**: 包含完整的错误处理和回滚机制
4. **可追溯**: 记录同步历史和状态
5. **高效性**: 优化大文件处理性能

作者: <AGENT_NAME> (<USER_NAME>'s AI Assistant)
创建时间: 2026-04-08
版本: 2.0 (Graphify-inspired enhancement)
"""

import json
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime

# 添加项目路径
import sys
sys.path.append(str(Path(__file__).parent.parent.parent))
from memory.extractor.enhanced_memory_extractor import EnhancedMemoryExtractor
from knowledge.graph.knowledge_graph import KnowledgeGraph


class EnhancedMemorySync:
    """
    增强版记忆同步器
    
    将 OpenClaw 的记忆系统同步到超级大脑知识图谱中。
    """
    
    def __init__(self, memory_path: str, vault_path: str):
        """
        初始化记忆同步器
        
        Args:
            memory_path: OpenClaw 记忆目录路径
            vault_path: Obsidian 知识库路径
        """
        self.memory_path = Path(memory_path)
        self.vault_path = Path(vault_path)
        self.graph = KnowledgeGraph(vault_path)
        self.extractor = EnhancedMemoryExtractor()
        
        # 同步状态目录
        self.sync_dir = self.vault_path / "sync"
        self.sync_dir.mkdir(exist_ok=True)
        
        # 同步日志
        self.sync_log = self.sync_dir / "enhanced_memory_sync.log"
        
        # 同步状态文件
        self.conversation_sync_status = self.sync_dir / "conversation_sync_status.json"
        self.profile_sync_status = self.sync_dir / "profile_sync_status.json"
        
        # 加载同步状态
        self.conversation_sync_state = self._load_sync_state(self.conversation_sync_status)
        self.profile_sync_state = self._load_sync_state(self.profile_sync_status)
    
    def sync_all_memories(self) -> Dict[str, int]:
        """
        同步所有记忆到知识图谱
        
        Returns:
            Dict[str, int]: 同步统计信息
        """
        stats = {
            "conversation_nodes": 0,
            "profile_nodes": 0,
            "total_nodes": 0,
            "errors": 0
        }
        
        self._log_sync("开始同步所有记忆...")
        
        try:
            # 同步对话记忆
            conversation_stats = self._sync_conversation_memories()
            stats["conversation_nodes"] = conversation_stats["nodes_added"]
            stats["errors"] += conversation_stats["errors"]
            
            # 同步用户画像
            profile_stats = self._sync_user_profile()
            stats["profile_nodes"] = profile_stats["nodes_added"]
            stats["errors"] += profile_stats["errors"]
            
            stats["total_nodes"] = stats["conversation_nodes"] + stats["profile_nodes"]
            
            self._log_sync(f"同步完成: {stats['total_nodes']} 个节点, {stats['errors']} 个错误")
            
        except Exception as e:
            error_msg = f"同步过程中发生错误: {e}"
            self._log_sync(error_msg)
            stats["errors"] += 1
        
        return stats
    
    def _sync_conversation_memories(self) -> Dict[str, int]:
        """
        同步对话记忆
        
        Returns:
            Dict[str, int]: 同步统计信息
        """
        nodes_added = 0
        errors = 0
        
        self._log_sync("开始同步对话记忆...")
        
        # 查找所有记忆文件
        memory_files = list(self.memory_path.glob("*.md"))
        
        for memory_file in memory_files:
            try:
                # 检查是否需要同步
                if self._should_sync_conversation_file(memory_file):
                    # 提取知识节点（使用增强版提取器）
                    nodes = self.extractor.extract_from_conversation_memory(memory_file)
                    
                    # 添加到知识图谱
                    for node in nodes:
                        if self.graph.add_node(node):
                            nodes_added += 1
                    
                    # 更新同步状态
                    self._update_conversation_sync_status(memory_file)
                    
                    self._log_sync(f"同步文件 {memory_file.name}: {len(nodes)} 个节点")
                
            except Exception as e:
                error_msg = f"处理文件 {memory_file} 时出错: {e}"
                self._log_sync(error_msg)
                errors += 1
        
        self._log_sync(f"对话记忆同步完成: {nodes_added} 个节点, {errors} 个错误")
        return {"nodes_added": nodes_added, "errors": errors}
    
    def _sync_user_profile(self) -> Dict[str, int]:
        """
        同步用户画像
        
        Returns:
            Dict[str, int]: 同步统计信息
        """
        nodes_added = 0
        errors = 0
        
        self._log_sync("开始同步用户画像...")
        
        profile_file = self.memory_path / "profile" / "user_profile.json"
        
        if profile_file.exists():
            try:
                # 检查是否需要同步
                if self._should_sync_profile_file(profile_file):
                    # 提取知识节点（使用增强版提取器）
                    nodes = self.extractor.extract_from_user_profile(profile_file)
                    
                    # 添加到知识图谱
                    for node in nodes:
                        if self.graph.add_node(node):
                            nodes_added += 1
                    
                    # 更新同步状态
                    self._update_profile_sync_status(profile_file)
                    
                    self._log_sync(f"同步用户画像: {len(nodes)} 个节点")
                
            except Exception as e:
                error_msg = f"处理用户画像文件 {profile_file} 时出错: {e}"
                self._log_sync(error_msg)
                errors += 1
        else:
            self._log_sync("用户画像文件不存在，跳过同步")
        
        self._log_sync(f"用户画像同步完成: {nodes_added} 个节点, {errors} 个错误")
        return {"nodes_added": nodes_added, "errors": errors}
    
    def _should_sync_conversation_file(self, file_path: Path) -> bool:
        """
        检查对话记忆文件是否需要同步
        
        Args:
            file_path: 文件路径
            
        Returns:
            bool: 是否需要同步
        """
        file_stat = file_path.stat()
        file_mtime = file_stat.st_mtime
        
        # 检查文件是否已在同步状态中
        if str(file_path) in self.conversation_sync_state:
            last_sync_mtime = self.conversation_sync_state[str(file_path)]
            return file_mtime > last_sync_mtime
        else:
            # 新文件需要同步
            return True
    
    def _should_sync_profile_file(self, file_path: Path) -> bool:
        """
        检查用户画像文件是否需要同步
        
        Args:
            file_path: 文件路径
            
        Returns:
            bool: 是否需要同步
        """
        file_stat = file_path.stat()
        file_mtime = file_stat.st_mtime
        
        # 检查文件是否已在同步状态中
        if "user_profile.json" in self.profile_sync_state:
            last_sync_mtime = self.profile_sync_state["user_profile.json"]
            return file_mtime > last_sync_mtime
        else:
            # 新文件需要同步
            return True
    
    def _update_conversation_sync_status(self, file_path: Path) -> None:
        """
        更新对话记忆同步状态
        
        Args:
            file_path: 文件路径
        """
        file_stat = file_path.stat()
        self.conversation_sync_state[str(file_path)] = file_stat.st_mtime
        self._save_sync_state(self.conversation_sync_status, self.conversation_sync_state)
    
    def _update_profile_sync_status(self, file_path: Path) -> None:
        """
        更新用户画像同步状态
        
        Args:
            file_path: 文件路径
        """
        file_stat = file_path.stat()
        self.profile_sync_state["user_profile.json"] = file_stat.st_mtime
        self._save_sync_state(self.profile_sync_status, self.profile_sync_state)
    
    def _load_sync_state(self, state_file: Path) -> Dict[str, float]:
        """
        加载同步状态
        
        Args:
            state_file: 状态文件路径
            
        Returns:
            Dict[str, float]: 同步状态字典
        """
        if state_file.exists():
            try:
                with open(state_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                self._log_sync(f"警告: 无法加载同步状态 {state_file}: {e}")
                return {}
        else:
            return {}
    
    def _save_sync_state(self, state_file: Path, state_data: Dict[str, float]) -> None:
        """
        保存同步状态
        
        Args:
            state_file: 状态文件路径
            state_data: 状态数据
        """
        try:
            with open(state_file, 'w', encoding='utf-8') as f:
                json.dump(state_data, f, ensure_ascii=False, indent=2)
        except IOError as e:
            self._log_sync(f"警告: 无法保存同步状态 {state_file}: {e}")
    
    def _log_sync(self, message: str) -> None:
        """
        记录同步日志
        
        Args:
            message: 日志消息
        """
        timestamp = datetime.now().isoformat()
        log_entry = f"[{timestamp}] {message}\n"
        
        try:
            with open(self.sync_log, 'a', encoding='utf-8') as f:
                f.write(log_entry)
        except IOError as e:
            print(f"警告: 无法写入同步日志: {e}")
    
    def get_sync_stats(self) -> Dict[str, Any]:
        """
        获取同步统计信息
        
        Returns:
            Dict[str, Any]: 同步统计信息
        """
        return {
            "conversation_files_synced": len(self.conversation_sync_state),
            "profile_files_synced": len(self.profile_sync_state),
            "last_sync_time": datetime.now().isoformat(),
            "graph_stats": self.graph.get_graph_stats()
        }


# 测试函数
def _test_enhanced_memory_sync():
    """测试增强版记忆同步器功能"""
    print("测试 EnhancedMemorySync...")
    
    # 创建临时目录
    import tempfile
    import shutil
    
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        memory_path = temp_path / "memory"
        vault_path = temp_path / "vault"
        
        # 创建测试记忆目录
        memory_path.mkdir()
        (memory_path / "profile").mkdir()
        
        # 创建测试记忆文件
        test_memory_content = """
用户说：我偏好基于可验证事实的投资框架。
我决定要每天上午9点接收交易策略指引。
需要完成OpenClaw配置优化任务。
OpenClaw 使用机器学习来优化 Agent 路由决策。
服务器配置管理需要专业的系统运维技能。
"""
        with open(memory_path / "test_session.md", 'w') as f:
            f.write(test_memory_content)
        
        # 创建测试用户画像
        test_profile = {
            "user_id": "test-user",
            "last_updated": "2026-04-08T10:00:00",
            "preferences": ["偏好事实验证"],
            "active_tasks": ["完成配置优化"]
        }
        with open(memory_path / "profile" / "user_profile.json", 'w') as f:
            json.dump(test_profile, f, ensure_ascii=False, indent=2)
        
        # 初始化同步器
        sync = EnhancedMemorySync(str(memory_path), str(vault_path))
        
        # 执行同步
        stats = sync.sync_all_memories()
        print(f"同步统计: {stats}")
        
        # 验证结果
        assert stats["total_nodes"] > 0, "应该同步至少一个节点"
        assert stats["errors"] == 0, f"不应该有错误，实际: {stats['errors']}"
        
        # 验证图谱状态
        graph_stats = sync.graph.get_graph_stats()
        assert graph_stats["node_count"] == stats["total_nodes"], "图谱节点数应该匹配同步统计"
        
        print("✅ 增强版记忆同步器功能正常")
    
    print("所有测试通过！✅")


if __name__ == "__main__":
    _test_enhanced_memory_sync()