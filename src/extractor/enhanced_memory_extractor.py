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
增强版记忆提取器 - 支持智能实体关系抽取

这个模块实现了 EnhancedMemoryExtractor 类，用于从 OpenClaw 现有记忆系统中
提取结构化知识并转换为 KnowledgeNode 格式，支持更智能的实体和关系识别。

设计原则：
1. **兼容性**: 完全兼容现有的记忆文件格式
2. **智能化**: 从关键词匹配升级到实体关系抽取
3. **准确性**: 精确解析不同类型的记忆数据  
4. **可扩展**: 支持未来新增的记忆类型和实体类型
5. **可靠性**: 包含完整的错误处理和验证

作者: <AGENT_NAME> (<USER_NAME>'s AI Assistant)
创建时间: 2026-04-08
版本: 2.0 (Graphify-inspired enhancement)
"""

import json
import re
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime

# 添加项目路径
import sys
sys.path.append(str(Path(__file__).parent.parent.parent))
from knowledge.models.knowledge_node import KnowledgeNode


class EnhancedMemoryExtractor:
    """
    增强版记忆提取器
    
    从 OpenClaw 的各种记忆文件中提取结构化知识，
    转换为统一的 KnowledgeNode 格式，支持智能实体关系抽取。
    """
    
    def __init__(self):
        """初始化增强版记忆提取器"""
        # 传统关键词分类（保持向后兼容）
        self.classification_keywords = [
            ('task', ['需要完成', '要完成', '计划完成', '安排完成', '执行', '任务', '配置优化']),
            ('decision', ['决定要', '确定要', '确认要', '同意要', '选择要', '决议要']),
            ('preference', ['偏好', '喜欢', '倾向', '希望', '想要', '要求', '重视', '事实验证']),
            ('investment', ['投资', '交易', '股票', '基金', '风险', '收益', '市场', '行情', '财报', '基本面', 'AI服务器']),
            ('fact', ['是', '为', '等于', '包含', '具有', '显示', '表明', '证明', '验证', '存在'])
        ]
        
        # 智能实体识别模式
        self.entity_patterns = {
            'person': r'\b(我|用户|<AGENT_NAME>|<USER_NAME>|<USER_NAME>)\b',
            'technology': r'\b(OpenClaw|Python|JavaScript|Docker|Linux|AI|机器学习|深度学习|神经网络)\b',
            'action': r'\b(配置|优化|部署|管理|监控|开发|测试|调试|修复|创建|实现)\b',
            'resource': r'\b(服务器|内存|CPU|磁盘|网络|数据库|API|服务|应用)\b',
            'time': r'\b(每天|每周|每月|每小时|实时|立即|尽快|优先|紧急)\b'
        }
        
        # 关系抽取规则
        self.relationship_rules = [
            # 主语-动作-宾语模式
            (r'(\w+)\s+(需要|要|想要|希望)\s+(\w+)', 'needs'),
            (r'(\w+)\s+(配置|优化|部署|管理)\s+(\w+)', 'manages'),
            (r'(\w+)\s+(使用|采用|基于)\s+(\w+)', 'uses'),
            (r'(\w+)\s+(支持|提供|包含)\s+(\w+)', 'provides'),
            # 属性描述模式
            (r'(\w+)\s+(是|为|等于)\s+(\w+)', 'is'),
            (r'(\w+)\s+(具有|包含|显示|表明)\s+(\w+)', 'has')
        ]
    
    def extract_from_conversation_memory(self, memory_file: Path) -> List[KnowledgeNode]:
        """
        从对话记忆文件中提取知识节点（增强版）
        
        Args:
            memory_file: 记忆文件路径
            
        Returns:
            List[KnowledgeNode]: 提取的知识节点列表
        """
        nodes = []
        
        try:
            with open(memory_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            if not content.strip():
                return nodes
            
            # 获取文件基本信息
            session_id = memory_file.stem
            created_at = datetime.fromtimestamp(memory_file.stat().st_mtime)
            
            # 按句子分割
            sentences = self._split_sentences(content)
            
            for sentence in sentences:
                sentence = sentence.strip()
                if not sentence or len(sentence) < 5:
                    continue
                
                # 尝试智能实体关系抽取
                enhanced_nodes = self._extract_entities_and_relationships(sentence, session_id, created_at)
                if enhanced_nodes:
                    nodes.extend(enhanced_nodes)
                else:
                    # 回退到传统关键词分类
                    category = self._classify_sentence(sentence)
                    if category != 'other':
                        node = self._create_knowledge_node(
                            title=f"{category}: {sentence[:50]}...",
                            content=sentence,
                            source_type="conversation",
                            source_id=session_id,
                            created_at=created_at,
                            tags=[category],
                            confidence=self._get_category_confidence(category)
                        )
                        nodes.append(node)
            
            # 如果没有提取到具体知识，创建一个摘要节点
            if not nodes and content.strip():
                summary_node = self._create_knowledge_node(
                    title=f"会话摘要: {session_id}",
                    content=content[:200] + "..." if len(content) > 200 else content,
                    source_type="conversation",
                    source_id=session_id,
                    created_at=created_at,
                    tags=["conversation", "summary"],
                    confidence=0.6
                )
                nodes.append(summary_node)
            
        except Exception as e:
            print(f"警告: 处理记忆文件 {memory_file} 时出错: {e}")
        
        return nodes
    
    def _extract_entities_and_relationships(self, sentence: str, session_id: str, created_at: datetime) -> List[KnowledgeNode]:
        """
        智能提取实体和关系
        
        Args:
            sentence: 输入句子
            session_id: 会话ID
            created_at: 创建时间
            
        Returns:
            List[KnowledgeNode]: 提取的知识节点列表
        """
        nodes = []
        
        # 1. 提取实体
        entities = self._extract_entities(sentence)
        if not entities:
            return nodes
        
        # 2. 提取关系
        relationships = self._extract_relationships(sentence)
        
        # 3. 创建知识节点
        if relationships:
            # 基于关系创建节点
            for subject, relation, object_ in relationships:
                node = self._create_knowledge_node(
                    title=f"{subject} {relation} {object_}",
                    content=f"{subject} {relation} {object_}",
                    source_type="conversation",
                    source_id=session_id,
                    created_at=created_at,
                    tags=["entity", "relationship", relation],
                    confidence=0.85,
                    metadata={
                        "subject": subject,
                        "relation": relation,
                        "object": object_,
                        "entities": entities
                    }
                )
                nodes.append(node)
        else:
            # 基于实体创建节点
            entity_types = list(set([entity_type for entity_type, entity_value in entities]))
            entity_values = [entity_value for entity_type, entity_value in entities]
            
            node = self._create_knowledge_node(
                title=f"实体发现: {', '.join(entity_values[:3])}",
                content=sentence,
                source_type="conversation",
                source_id=session_id,
                created_at=created_at,
                tags=["entity"] + entity_types,
                confidence=0.8,
                metadata={
                    "entities": entities,
                    "entity_count": len(entities)
                }
            )
            nodes.append(node)
        
        return nodes
    
    def _extract_entities(self, text: str) -> List[Tuple[str, str]]:
        """
        提取文本中的实体
        
        Args:
            text: 输入文本
            
        Returns:
            List[Tuple[str, str]]: (实体类型, 实体值) 列表
        """
        entities = []
        
        for entity_type, pattern in self.entity_patterns.items():
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                entities.append((entity_type, match))
        
        return entities
    
    def _extract_relationships(self, text: str) -> List[Tuple[str, str, str]]:
        """
        提取文本中的关系
        
        Args:
            text: 输入文本
            
        Returns:
            List[Tuple[str, str, str]]: (主语, 关系, 宾语) 列表
        """
        relationships = []
        
        for pattern, relation_type in self.relationship_rules:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                if len(match) >= 3:
                    subject, verb, object_ = match[0], match[1], match[2]
                    relationships.append((subject, relation_type, object_))
        
        return relationships
    
    def extract_from_user_profile(self, profile_file: Path) -> List[KnowledgeNode]:
        """
        从用户画像文件中提取知识节点（保持原有功能）
        
        Args:
            profile_file: 用户画像文件路径
            
        Returns:
            List[KnowledgeNode]: 提取的知识节点列表
        """
        nodes = []
        
        try:
            with open(profile_file, 'r', encoding='utf-8') as f:
                profile_data = json.load(f)
            
            user_id = profile_data.get("user_id", "unknown")
            last_updated = datetime.fromisoformat(profile_data.get("last_updated", datetime.now().isoformat()))
            
            # 提取偏好
            preferences = profile_data.get("preferences", [])
            for i, pref in enumerate(preferences):
                node = self._create_knowledge_node(
                    title=f"用户偏好 {i+1}",
                    content=pref,
                    source_type="user_profile",
                    source_id=user_id,
                    created_at=last_updated,
                    tags=["preference", "user_profile"],
                    confidence=0.95,
                    metadata={"preference_index": i}
                )
                nodes.append(node)
            
            # 提取活跃任务
            active_tasks = profile_data.get("active_tasks", [])
            for i, task in enumerate(active_tasks):
                node = self._create_knowledge_node(
                    title=f"活跃任务 {i+1}",
                    content=task,
                    source_type="user_profile",
                    source_id=user_id,
                    created_at=last_updated,
                    tags=["task", "user_profile", "active"],
                    confidence=0.85,
                    metadata={"task_index": i}
                )
                nodes.append(node)
            
            # 提取知识库条目
            knowledge_base = profile_data.get("knowledge_base", [])
            for i, kb_item in enumerate(knowledge_base):
                node = self._create_knowledge_node(
                    title=f"知识库条目 {i+1}",
                    content=kb_item,
                    source_type="user_profile",
                    source_id=user_id,
                    created_at=last_updated,
                    tags=["knowledge", "user_profile"],
                    confidence=0.9,
                    metadata={"kb_index": i}
                )
                nodes.append(node)
            
            # 提取投资配置
            investment_profile = profile_data.get("investment_profile", {})
            if investment_profile:
                investment_content = json.dumps(investment_profile, ensure_ascii=False, indent=2)
                node = self._create_knowledge_node(
                    title="投资配置档案",
                    content=investment_content,
                    source_type="user_profile",
                    source_id=user_id,
                    created_at=last_updated,
                    tags=["investment", "user_profile", "configuration"],
                    confidence=0.95,
                    metadata={"profile_type": "investment"}
                )
                nodes.append(node)
            
        except Exception as e:
            print(f"警告: 处理用户画像文件 {profile_file} 时出错: {e}")
        
        return nodes
    
    def _split_sentences(self, text: str) -> List[str]:
        """按句子分割文本"""
        # 使用多种标点符号分割
        sentences = re.split(r'[。\.!?]+', text)
        return [s.strip() for s in sentences if s.strip()]
    
    def _classify_sentence(self, sentence: str) -> str:
        """对句子进行分类（按优先级）"""
        for category, keywords in self.classification_keywords:
            if any(keyword in sentence for keyword in keywords):
                return category
        return "other"
    
    def _get_category_confidence(self, category: str) -> float:
        """获取分类置信度"""
        confidence_map = {
            'preference': 0.95,
            'decision': 0.90,
            'task': 0.85,
            'fact': 0.85,
            'investment': 0.90,
            'other': 0.60
        }
        return confidence_map.get(category, 0.7)
    
    def _create_knowledge_node(self, 
                             title: str,
                             content: str,
                             source_type: str,
                             source_id: str,
                             created_at: datetime,
                             tags: List[str],
                             confidence: float,
                             metadata: Dict[str, Any] = None) -> KnowledgeNode:
        """
        创建知识节点
        
        Args:
            title: 节点标题
            content: 节点内容
            source_type: 来源类型
            source_id: 来源ID
            created_at: 创建时间
            tags: 标签列表
            confidence: 置信度
            metadata: 元数据
            
        Returns:
            KnowledgeNode: 创建的知识节点
        """
        return KnowledgeNode(
            title=title,
            content=content,
            source_type=source_type,
            source_id=source_id,
            created_at=created_at,
            updated_at=created_at,
            tags=tags,
            confidence=confidence,
            context_summary=f"从 {source_type} 提取的知识",
            related_nodes=[],
            metadata=metadata or {}
        )


# 测试函数
def _test_enhanced_memory_extractor():
    """测试增强版记忆提取器功能"""
    print("测试 EnhancedMemoryExtractor...")
    
    extractor = EnhancedMemoryExtractor()
    
    # 测试智能实体关系抽取
    test_content = """
用户需要高性能的 OpenClaw 配置来处理大量并发任务。
我决定要每天上午9点接收投资策略指引。
需要完成Python脚本自动化文件处理和数据清洗任务。
富士康的AI服务器订单验证了市场需求的真实性。
OpenClaw 使用机器学习来优化 Agent 路由决策。
服务器配置管理需要专业的系统运维技能。
"""
    
    # 创建临时文件
    import tempfile
    with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
        f.write(test_content)
        temp_file = Path(f.name)
    
    try:
        nodes = extractor.extract_from_conversation_memory(temp_file)
        print(f"从对话记忆提取了 {len(nodes)} 个知识节点")
        
        # 分类统计
        entity_nodes = [n for n in nodes if 'entity' in n.tags]
        relationship_nodes = [n for n in nodes if 'relationship' in n.tags]
        traditional_nodes = [n for n in nodes if 'entity' not in n.tags and 'relationship' not in n.tags]
        
        print(f"  - 实体节点: {len(entity_nodes)}")
        print(f"  - 关系节点: {len(relationship_nodes)}")
        print(f"  - 传统节点: {len(traditional_nodes)}")
        
        # 显示一些示例
        if entity_nodes:
            print(f"  示例实体: {entity_nodes[0].title}")
        if relationship_nodes:
            print(f"  示例关系: {relationship_nodes[0].title}")
        
        # 验证提取结果
        assert len(nodes) >= 4, f"应该提取到多个知识点，实际: {len(nodes)}"
        assert len(entity_nodes) + len(relationship_nodes) >= 2, "应该有智能提取的实体或关系"
        
        print("✅ 增强版记忆提取器功能正常")
        
        # 测试用户画像提取
        test_profile = {
            "user_id": "test-user",
            "last_updated": "2026-04-08T10:00:00",
            "preferences": ["偏好事实验证", "重视风险控制"],
            "active_tasks": ["完成配置优化"],
            "knowledge_base": ["AI服务器需求真实存在"],
            "investment_profile": {
                "style": "稳健投资",
                "focus_areas": {"科技股": ["AI基础设施"]}
            }
        }
        
        profile_file = Path("/tmp/test_profile.json")
        with open(profile_file, 'w') as f:
            json.dump(test_profile, f, ensure_ascii=False, indent=2)
        
        profile_nodes = extractor.extract_from_user_profile(profile_file)
        print(f"从用户画像提取了 {len(profile_nodes)} 个知识节点")
        
        assert len(profile_nodes) >= 4, f"应该提取到多个画像知识点，实际: {len(profile_nodes)}"
        print("✅ 用户画像提取功能正常")
        
        # 清理临时文件
        profile_file.unlink()
        
    finally:
        temp_file.unlink()
    
    print("所有测试通过！✅")


if __name__ == "__main__":
    _test_enhanced_memory_extractor()