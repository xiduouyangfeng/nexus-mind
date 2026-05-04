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
查询执行器 v1.0 (Phase 3)

功能:
1. 根据调度决策执行查询（记忆→Karpathy→生成）
2. 整合多层查询结果
3. 记录完整路由日志

核心原则:
- 快速反应：查询执行 < 2 秒
- 精准查询：按调度决策执行
- 持续进化：记录路由日志，持续优化

作者：<AGENT_NAME> 🛡️
日期：2026-04-20
"""

import sys
import os
import time
import json
from datetime import datetime
from typing import Dict, List, Optional, Tuple

# 添加路径
sys.path.insert(0, "${WORKSPACE}/memory")
sys.path.insert(0, "${WORKSPACE}/karpathy-knowledge-base/scripts")

from priority_scheduler import get_scheduler, QueryType
from user_memory import get_memory
from memory_integration import get_memory_context, save_interaction


class QueryExecutor:
    """
    查询执行器
    
    根据调度决策执行查询链:
    - KNOWLEDGE: 记忆 → Karpathy → 生成
    - PERSONAL: 记忆 → 生成
    - REALTIME: 生成 → 记忆
    - CREATIVE: 生成 → 记忆
    """
    
    def __init__(self):
        self.scheduler = get_scheduler()
        self.memory = get_memory()
        
        # 配置
        self.config = {
            "enable_karpathy": True,      # 启用 Karpathy 查询
            "enable_memory": True,        # 启用记忆查询
            "enable_generation": True,    # 启用生成（LLM）
            "log_routing": True,          # 记录路由日志
            "timeout_vector_search": 15,  # 向量检索超时（秒）v2.0.1
            "timeout_karpathy": 15,       # Karpathy 超时（秒）v2.0.1
            "timeout_generation": 30,     # 生成超时（秒）
        }
        
        # 日志
        self.log_file = "${WORKSPACE}/logs/query_routing.log"
    
    def _log(self, message: str, level: str = "INFO"):
        """记录路由日志"""
        if not self.config.get("log_routing", True):
            return
        
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        log_entry = f"[{timestamp}] [{level}] {message}\n"
        
        try:
            os.makedirs(os.path.dirname(self.log_file), exist_ok=True)
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(log_entry)
        except:
            pass  # 日志失败不影响主流程
    
    def _query_memory(self, user_id: str, query: str, 
                      category_filter: str = None) -> Dict:
        """
        查询记忆系统
        
        Returns:
            {
                "success": bool,
                "memories": List[Dict],
                "context": str,
                "elapsed_ms": float
            }
        """
        start = time.time()
        
        try:
            # 获取记忆上下文
            context = get_memory_context(
                user_id=user_id,
                query=query,
                context=""
            )
            
            # 获取具体记忆
            memories = self.memory.get_memories(
                user_id=user_id,
                hours=48,
                limit=20,
                category=category_filter
            )
            
            elapsed = (time.time() - start) * 1000
            
            self._log(f"记忆查询：{len(memories)} 条，耗时 {elapsed:.0f}ms")
            
            return {
                "success": True,
                "memories": memories,
                "context": context,
                "elapsed_ms": elapsed
            }
            
        except Exception as e:
            self._log(f"记忆查询失败：{e}", level="ERROR")
            return {
                "success": False,
                "memories": [],
                "context": "",
                "elapsed_ms": 0,
                "error": str(e)
            }
    
    def _query_karpathy(self, query: str, context: str = "") -> Dict:
        """
        查询 Karpathy 知识库
        
        Returns:
            {
                "success": bool,
                "use_knowledge": bool,
                "answer": str,
                "confidence": float,
                "snippets": List[Dict],
                "elapsed_ms": float
            }
        """
        start = time.time()
        
        try:
            # 导入 Karpathy 集成器
            from dialogue_integration import DialogueKnowledgeIntegration
            
            integration = DialogueKnowledgeIntegration()
            result = integration.process_query(query, context)
            
            elapsed = (time.time() - start) * 1000
            
            self._log(f"Karpathy 查询：use_knowledge={result['use_knowledge']}, "
                     f"耗时 {elapsed:.0f}ms")
            
            return {
                "success": True,
                "use_knowledge": result["use_knowledge"],
                "answer": result.get("knowledge_answer", ""),
                "confidence": result.get("search_results", {}).get("matches", [{}])[0].get("confidence", 0),
                "snippets": result.get("knowledge_snippets", []),
                "search_results": result.get("search_results"),
                "elapsed_ms": elapsed
            }
            
        except Exception as e:
            self._log(f"Karpathy 查询失败：{e}", level="ERROR")
            return {
                "success": False,
                "use_knowledge": False,
                "answer": "",
                "confidence": 0,
                "snippets": [],
                "elapsed_ms": 0,
                "error": str(e)
            }
    
    def _generate_answer(self, query: str, memory_context: str, 
                         karpathy_result: Dict = None) -> Dict:
        """
        生成答案（调用 LLM）
        
        Returns:
            {
                "success": bool,
                "answer": str,
                "elapsed_ms": float
            }
        """
        start = time.time()
        
        try:
            # 构建提示词
            system_prompt = "你是一个专业、严谨但又不失幽默感的 AI 助理。"
            
            if memory_context:
                system_prompt += f"\n\n{memory_context}"
            
            if karpathy_result and karpathy_result.get("use_knowledge"):
                # 有 Karpathy 知识，使用混合模式
                user_prompt = f"""基于以下知识库内容回答问题：

知识库:
{karpathy_result.get('answer', '')}

用户问题：{query}

请综合知识库内容和你的知识，给出专业、准确的回答。"""
            else:
                # 无 Karpathy 知识，直接回答
                user_prompt = query
            
            # 调用 LLM（使用 OpenClaw）
            import subprocess
            
            llm_prompt = f"{system_prompt}\n\n{user_prompt}"
            
            result = subprocess.run(
                ['openclaw', 'agent', '--agent', 'main', '-m', llm_prompt],
                capture_output=True,
                text=True,
                timeout=self.config.get("timeout_generation", 30),
                cwd="${WORKSPACE}"
            )
            
            elapsed = (time.time() - start) * 1000
            
            if result.returncode == 0:
                answer = result.stdout.strip()
                self._log(f"生成答案：{len(answer)} 字符，耗时 {elapsed:.0f}ms")
                
                return {
                    "success": True,
                    "answer": answer,
                    "elapsed_ms": elapsed
                }
            else:
                self._log(f"生成失败：{result.stderr[:200]}", level="ERROR")
                return {
                    "success": False,
                    "answer": "",
                    "elapsed_ms": elapsed,
                    "error": result.stderr
                }
                
        except subprocess.TimeoutExpired:
            self._log(f"生成超时 ({self.config.get('timeout_generation')}秒)", level="ERROR")
            return {
                "success": False,
                "answer": "",
                "elapsed_ms": (time.time() - start) * 1000,
                "error": "Generation timeout"
            }
        except Exception as e:
            self._log(f"生成失败：{e}", level="ERROR")
            return {
                "success": False,
                "answer": "",
                "elapsed_ms": (time.time() - start) * 1000,
                "error": str(e)
            }
    
    def execute(self, query: str, user_id: str, chat_id: str = None, 
                context: str = "") -> Dict:
        """
        执行查询（主接口）
        
        Args:
            query: 用户查询
            user_id: 用户 ID
            chat_id: 会话 ID
            context: 对话上下文
        
        Returns:
            查询结果
        """
        start_time = time.time()
        
        self._log(f"="*60)
        self._log(f"查询开始：{query[:50]}... (user: {user_id})")
        
        # 步骤 1: 调度决策
        decision = self.scheduler.process_query(query, context)
        query_type = decision["query_type"]
        
        self._log(f"调度决策：{query_type}, 优先级：{decision['priority_order']}")
        
        # 步骤 2: 根据调度决策执行查询链
        result = {
            "query": query,
            "user_id": user_id,
            "chat_id": chat_id,
            "query_type": query_type,
            "decision": decision,
            "memory_result": None,
            "karpathy_result": None,
            "generation_result": None,
            "final_answer": "",
            "total_elapsed_ms": 0
        }
        
        priority_order = decision["priority_order"]
        
        # 执行查询链
        for step in priority_order:
            if step == "memory" and self.config.get("enable_memory"):
                category_filter = decision.get("memory_category_filter")
                result["memory_result"] = self._query_memory(
                    user_id, query, category_filter
                )
            
            elif step == "karpathy" and self.config.get("enable_karpathy"):
                if decision.get("should_query_karpathy"):
                    result["karpathy_result"] = self._query_karpathy(query, context)
            
            elif step == "generation" and self.config.get("enable_generation"):
                memory_context = result.get("memory_result", {}).get("context", "")
                karpathy_result = result.get("karpathy_result")
                
                result["generation_result"] = self._generate_answer(
                    query, memory_context, karpathy_result
                )
                
                if result["generation_result"]["success"]:
                    result["final_answer"] = result["generation_result"]["answer"]
            
            elif step == "direct":
                # 闲聊，直接回复
                result["final_answer"] = self._generate_answer(
                    query, "", None
                ).get("answer", "")
            
            elif step == "execute":
                # 命令，暂不处理（由上层处理）
                result["final_answer"] = f"[命令执行]: {query}"
        
        # 步骤 3: 保存交互（如果成功）
        if result["final_answer"]:
            save_interaction(
                user_message=query,
                assistant_response=result["final_answer"],
                user_id=user_id,
                session_key=chat_id
            )
        
        # 步骤 4: 记录总耗时
        result["total_elapsed_ms"] = (time.time() - start_time) * 1000
        
        self._log(f"查询完成：总耗时 {result['total_elapsed_ms']:.0f}ms")
        self._log(f"="*60)
        
        return result
    
    def quick_query(self, query: str, user_id: str) -> str:
        """
        快速查询（返回最终答案）
        
        Args:
            query: 用户查询
            user_id: 用户 ID
        
        Returns:
            最终答案字符串
        """
        result = self.execute(query, user_id)
        return result.get("final_answer", "抱歉，生成答案失败")


# 单例模式
_executor_instance = None

def get_executor() -> QueryExecutor:
    """获取执行器实例"""
    global _executor_instance
    if _executor_instance is None:
        _executor_instance = QueryExecutor()
    return _executor_instance


if __name__ == "__main__":
    # 测试
    executor = get_executor()
    
    test_queries = [
        ("你好", "test_user"),
        ("什么是 Transformer", "test_user"),
        ("我的偏好是什么", "test_user"),
    ]
    
    print("=" * 60)
    print("Phase 3: 查询执行器测试")
    print("=" * 60)
    
    for query, user_id in test_queries:
        print(f"\n查询：{query}")
        result = executor.execute(query, user_id)
        print(f"  类型：{result['query_type']}")
        print(f"  总耗时：{result['total_elapsed_ms']:.0f}ms")
        print(f"  答案：{result['final_answer'][:100]}...")
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)
