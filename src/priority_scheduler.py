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

#!/usr/bin/env python3
"""
记忆 - 知识优先级调度器 v1.0 (Phase 2)

功能:
1. 问题分类器 - 识别问题类型 (knowledge|personal|realtime|creative)
2. 优先级调度 - 决定查询顺序 (记忆优先 vs 知识优先 vs 生成优先)
3. 智能路由 - 根据问题类型选择最优查询路径

核心原则:
- 快速反应：调度决策 < 50ms
- 精准查询：问题分类准确率 ≥ 80%
- 持续进化：记录路由决策，持续优化

作者：<AGENT_NAME> 🛡️
日期：2026-04-20
"""

import re
import json
import time
from datetime import datetime
from typing import Dict, List, Tuple, Optional
from enum import Enum


class QueryType(Enum):
    """问题类型枚举"""
    KNOWLEDGE = "knowledge"      # 知识性问题（Karpathy 优先）
    PERSONAL = "personal"        # 个人相关问题（记忆优先）
    REALTIME = "realtime"        # 实时信息（生成优先）
    CREATIVE = "creative"        # 创意任务（生成优先）
    CHITCHAT = "chitchat"        # 闲聊（直接回复）
    COMMAND = "command"          # 命令（执行操作）


class PriorityScheduler:
    """
    记忆 - 知识优先级调度器
    
    查询顺序决策:
    - KNOWLEDGE: Karpathy → 记忆 (加载偏好) → 生成
    - PERSONAL: 记忆 → Karpathy (可选) → 生成
    - REALTIME: 生成 (web_fetch) → 记忆 (加载上下文)
    - CREATIVE: 生成 → 记忆 (加载背景)
    - CHITCHAT: 直接回复
    - COMMAND: 执行命令
    """
    
    def __init__(self):
        # 配置
        self.config = {
            "enable_classification": True,    # 启用问题分类
            "enable_routing": True,           # 启用智能路由
            "log_decisions": True,            # 记录决策日志
            "confidence_threshold": 0.6,      # 分类置信度阈值
        }
        
        # 分类规则（按优先级排序）
        self.classification_rules = {
            QueryType.CHITCHAT: {
                "priority": 1,  # 最高优先级，先匹配
                "patterns": [
                    r"^你好", r"^hello", r"^hi\b", r"^早", r"^晚安",
                    r"^谢谢", r"^thank", r"^再见", r"^bye",
                    r"^\?$", r"^。$", r"^[\u4e00-\u9fa5]{1,3}$",
                ],
                "keywords": ["你好", "hello", "hi", "早", "晚安", "谢谢", "bye", "再见"]
            },
            QueryType.COMMAND: {
                "priority": 2,
                "patterns": [
                    r"^执行", r"^运行", r"^启动", r"^停止", r"^重启",
                    r"^delete", r"^remove", r"^kill", r"^stop",
                    r"^/", r"^!",  # 命令前缀
                ],
                "keywords": ["执行", "运行", "启动", "停止", "重启"]
            },
            QueryType.REALTIME: {
                "priority": 3,
                "patterns": [
                    r"今天.*?天气", r"今天.*?号", r"现在.*?时间",
                    r"最新.*?新闻", r"实时.*?股价", r"当前.*?价格",
                    r"今天.*?股价", r"现在.*?汇率",
                ],
                "keywords": ["今天", "现在", "最新", "实时", "当前", "股价", "天气", "新闻", "汇率"]
            },
            QueryType.CREATIVE: {
                "priority": 4,
                "patterns": [
                    r"帮我想", r"帮 (我)?写", r"帮 (我)?设计",
                    r"创意", r"方案", r"头脑风暴", r"策划",
                    r"怎么 (样)?\?*$", r"有什么.*?建议",
                ],
                "keywords": ["创意", "方案", "设计", "策划", "建议", "头脑风暴", "帮我想", "帮我写"]
            },
            QueryType.PERSONAL: {
                "priority": 5,
                "patterns": [
                    r"我的", r"我 (的)?偏好", r"我 (的)?习惯",
                    r"我 (的)?历史", r"我 (的)?任务", r"我 (的)?项目",
                    r"记住", r"别忘了", r"提醒我",
                    r"之前.*?说", r"上次.*?说",
                ],
                "keywords": ["我的", "我", "偏好", "习惯", "历史", "任务", "项目", "记住", "提醒"]
            },
            QueryType.KNOWLEDGE: {
                "priority": 6,  # 最低优先级，兜底
                "patterns": [
                    r"什么 (是)?\?*$", r"如何", r"为什么", r"怎么做",
                    r"解释", r"原理", r"概念", r"定义",
                    r"AI", r"机器学", r"深度学", r"神经网", r"Transformer",
                    r"基础设施", r"投资", r"配置", r"架构",
                ],
                "keywords": ["什么", "如何", "为什么", "怎么", "解释", "原理", "概念", "定义", "AI", "技术"]
            }
        }
        
        # 日志
        self.log_file = "${WORKSPACE}/logs/priority_scheduler.log"
    
    def _log(self, message: str, level: str = "INFO"):
        """记录日志"""
        if not self.config.get("log_decisions", True):
            return
        
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        log_entry = f"[{timestamp}] [{level}] {message}\n"
        
        try:
            import os
            os.makedirs(os.path.dirname(self.log_file), exist_ok=True)
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(log_entry)
        except:
            pass  # 日志失败不影响主流程
    
    def classify_query(self, query: str, context: str = "") -> Tuple[QueryType, float, str]:
        """
        问题分类器
        
        Args:
            query: 用户查询
            context: 对话上下文（可选）
        
        Returns:
            (query_type, confidence, reason)
            - query_type: 问题类型
            - confidence: 置信度 (0-1)
            - reason: 分类原因
        """
        if not self.config.get("enable_classification", True):
            return QueryType.KNOWLEDGE, 0.5, "Classification disabled"
        
        query_lower = query.lower()
        matches = []
        
        # 遍历所有规则（按优先级）
        for query_type, rule in sorted(self.classification_rules.items(), 
                                       key=lambda x: x[1]["priority"]):
            score = 0
            
            # 模式匹配
            for pattern in rule["patterns"]:
                if re.search(pattern, query, re.IGNORECASE):
                    score += 0.5
            
            # 关键词匹配
            matched_keywords = [kw for kw in rule["keywords"] if kw.lower() in query_lower]
            if matched_keywords:
                score += min(0.5, len(matched_keywords) * 0.15)
            
            # 如果匹配，记录
            if score > 0:
                matches.append((query_type, min(1.0, score), f"Matched {len(matched_keywords)} keywords"))
                
                # 高优先级类型直接返回（闲聊、命令）
                if rule["priority"] <= 2 and score >= 0.5:
                    self._log(f"分类：{query} → {query_type.value} (高优先级匹配)")
                    return query_type, min(1.0, score), f"High priority match: {matched_keywords}"
        
        # 返回最佳匹配
        if matches:
            best_match = max(matches, key=lambda x: x[1])
            self._log(f"分类：{query[:50]}... → {best_match[0].value} (置信度：{best_match[1]:.0%})")
            return best_match
        
        # 默认：知识性问题
        self._log(f"分类：{query[:50]}... → KNOWLEDGE (默认)")
        return QueryType.KNOWLEDGE, 0.5, "Default fallback"
    
    def get_query_priority(self, query_type: QueryType) -> List[str]:
        """
        获取查询优先级顺序
        
        Returns:
            查询顺序列表，例如：["memory", "karpathy", "generation"]
        """
        priority_map = {
            QueryType.KNOWLEDGE: ["memory", "karpathy", "generation"],
            QueryType.PERSONAL: ["memory", "generation"],
            QueryType.REALTIME: ["generation", "memory"],
            QueryType.CREATIVE: ["generation", "memory"],
            QueryType.CHITCHAT: ["direct"],
            QueryType.COMMAND: ["execute"],
        }
        
        return priority_map.get(query_type, ["memory", "karpathy", "generation"])
    
    def should_query_karpathy(self, query_type: QueryType, confidence: float) -> bool:
        """
        判断是否应该查询 Karpathy 知识库
        
        Returns:
            True/False
        """
        # 知识性问题 → 查询
        if query_type == QueryType.KNOWLEDGE:
            return True
        
        # 个人问题，但置信度低 → 可能也涉及知识
        if query_type == QueryType.PERSONAL and confidence < 0.7:
            return True
        
        # 其他类型 → 不查询
        return False
    
    def should_query_memory(self, query_type: QueryType) -> bool:
        """
        判断是否应该查询记忆系统
        
        Returns:
            True/False
        """
        # 除了命令和闲聊，都查询记忆
        return query_type not in [QueryType.CHITCHAT, QueryType.COMMAND]
    
    def get_memory_category_filter(self, query_type: QueryType) -> Optional[str]:
        """
        获取记忆查询的分类过滤器
        
        Returns:
            category 或 None（查询所有）
        """
        if query_type == QueryType.PERSONAL:
            return "preference"  # 个人问题优先加载偏好
        elif query_type == QueryType.KNOWLEDGE:
            return "knowledge"   # 知识问题优先加载知识
        else:
            return None  # 其他查询所有记忆
    
    def process_query(self, query: str, context: str = "", metadata: Dict = None) -> Dict:
        """
        处理用户查询（主接口）
        
        Args:
            query: 用户查询
            context: 对话上下文
            metadata: 元数据
        
        Returns:
            调度决策结果
        """
        start_time = time.time()
        
        # 步骤 1: 问题分类
        query_type, confidence, reason = self.classify_query(query, context)
        
        # 步骤 2: 获取查询优先级
        priority_order = self.get_query_priority(query_type)
        
        # 步骤 3: 决策
        decision = {
            "query": query,
            "query_type": query_type.value,
            "classification_confidence": confidence,
            "classification_reason": reason,
            "priority_order": priority_order,
            "should_query_karpathy": self.should_query_karpathy(query_type, confidence),
            "should_query_memory": self.should_query_memory(query_type),
            "memory_category_filter": self.get_memory_category_filter(query_type),
            "processing_time_ms": (time.time() - start_time) * 1000,
            "timestamp": datetime.now().isoformat()
        }
        
        # 记录决策
        self._log(f"调度决策：{json.dumps(decision, ensure_ascii=False)}")
        
        return decision
    
    def get_status(self) -> Dict:
        """获取调度器状态"""
        return {
            "enabled": self.config.get("enable_classification", True),
            "routing_enabled": self.config.get("enable_routing", True),
            "rules_count": len(self.classification_rules),
            "log_file": self.log_file
        }


# 单例模式
_scheduler_instance = None

def get_scheduler() -> PriorityScheduler:
    """获取调度器实例"""
    global _scheduler_instance
    if _scheduler_instance is None:
        _scheduler_instance = PriorityScheduler()
    return _scheduler_instance


if __name__ == "__main__":
    # 测试
    scheduler = get_scheduler()
    
    test_queries = [
        "你好",
        "执行任务",
        "今天天气怎么样",
        "帮我想个创意",
        "我的偏好是什么",
        "什么是 Transformer",
        "AI 基础设施投资逻辑",
    ]
    
    print("=" * 60)
    print("Phase 2: 优先级调度器测试")
    print("=" * 60)
    
    for query in test_queries:
        print(f"\n查询：{query}")
        decision = scheduler.process_query(query)
        print(f"  类型：{decision['query_type']}")
        print(f"  置信度：{decision['classification_confidence']:.0%}")
        print(f"  查询顺序：{decision['priority_order']}")
        print(f"  查询 Karpathy: {decision['should_query_karpathy']}")
        print(f"  查询记忆：{decision['should_query_memory']}")
        print(f"  耗时：{decision['processing_time_ms']:.0f}ms")
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)
