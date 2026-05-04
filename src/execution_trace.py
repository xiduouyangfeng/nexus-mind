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
执行轨迹记录器 - Nexus Mind v2.0.0

功能:
- 记录完整的执行轨迹
- 保存到文件系统
- 支持查询和分析
- 为自动优化提供数据基础

作者：Captain
日期：2026-04-20
"""

import os
import json
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path


class ExecutionTrace:
    """执行轨迹记录"""
    
    def __init__(self, query: str, user_id: str, session_id: str = None):
        self.trace_id = str(uuid.uuid4())[:8]
        self.query = query
        self.user_id = user_id
        self.session_id = session_id or str(uuid.uuid4())[:8]
        self.timestamp = datetime.now()
        
        # 执行各阶段
        self.scheduler_decision: Optional[Dict] = None
        self.memory_results: List[Dict] = []
        self.karpathy_results: Optional[Dict] = None
        self.generation_result: Optional[Dict] = None
        
        # 性能指标
        self.performance_metrics: Dict[str, float] = {
            'scheduler_latency_ms': 0.0,
            'memory_latency_ms': 0.0,
            'karpathy_latency_ms': 0.0,
            'generation_latency_ms': 0.0,
            'total_latency_ms': 0.0
        }
        
        # 用户反馈
        self.user_feedback: Optional[Dict] = None
        
        # 元数据
        self.metadata: Dict[str, Any] = {}
    
    def record_scheduler(self, decision: Dict, latency_ms: float):
        """记录调度器决策"""
        self.scheduler_decision = decision
        self.performance_metrics['scheduler_latency_ms'] = latency_ms
    
    def record_memory(self, results: List[Dict], latency_ms: float):
        """记录记忆检索结果"""
        self.memory_results = results
        self.performance_metrics['memory_latency_ms'] = latency_ms
    
    def record_karpathy(self, results: Dict, latency_ms: float):
        """记录 Karpathy 检索结果"""
        self.karpathy_results = results
        self.performance_metrics['karpathy_latency_ms'] = latency_ms
    
    def record_generation(self, result: Dict, latency_ms: float):
        """记录生成结果"""
        self.generation_result = result
        self.performance_metrics['generation_latency_ms'] = latency_ms
        
        # 计算总延迟
        self.performance_metrics['total_latency_ms'] = (
            self.performance_metrics['scheduler_latency_ms'] +
            self.performance_metrics['memory_latency_ms'] +
            self.performance_metrics['karpathy_latency_ms'] +
            self.performance_metrics['generation_latency_ms']
        )
    
    def record_feedback(self, feedback: Dict):
        """记录用户反馈"""
        self.user_feedback = feedback
    
    def add_metadata(self, key: str, value: Any):
        """添加元数据"""
        self.metadata[key] = value
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'trace_id': self.trace_id,
            'session_id': self.session_id,
            'query': self.query,
            'user_id': self.user_id,
            'timestamp': self.timestamp.isoformat(),
            'scheduler_decision': self.scheduler_decision,
            'memory_results': self.memory_results,
            'karpathy_results': self.karpathy_results,
            'generation_result': self.generation_result,
            'performance_metrics': self.performance_metrics,
            'user_feedback': self.user_feedback,
            'metadata': self.metadata
        }
    
    def save_to_filesystem(self, base_dir: str = None) -> str:
        """保存到文件系统"""
        if base_dir is None:
            base_dir = os.path.expanduser("~/.openclaw/workspace/memory/traces")
        
        # 创建目录结构
        date_dir = self.timestamp.strftime('%Y-%m-%d')
        trace_dir = os.path.join(base_dir, self.user_id, date_dir)
        os.makedirs(trace_dir, exist_ok=True)
        
        # 生成文件名
        timestamp_str = self.timestamp.strftime('%H%M%S')
        filename = f"{timestamp_str}-{self.trace_id}.json"
        filepath = os.path.join(trace_dir, filename)
        
        # 保存
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)
        
        return filepath
    
    @classmethod
    def load_from_filesystem(cls, filepath: str) -> 'ExecutionTrace':
        """从文件系统加载"""
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        trace = cls(data['query'], data['user_id'], data['session_id'])
        trace.trace_id = data['trace_id']
        trace.timestamp = datetime.fromisoformat(data['timestamp'])
        trace.scheduler_decision = data.get('scheduler_decision')
        trace.memory_results = data.get('memory_results', [])
        trace.karpathy_results = data.get('karpathy_results')
        trace.generation_result = data.get('generation_result')
        trace.performance_metrics = data.get('performance_metrics', {})
        trace.user_feedback = data.get('user_feedback')
        trace.metadata = data.get('metadata', {})
        
        return trace


class TraceManager:
    """轨迹管理器"""
    
    def __init__(self, base_dir: str = None):
        if base_dir is None:
            base_dir = os.path.expanduser("~/.openclaw/workspace/memory/traces")
        self.base_dir = base_dir
    
    def save_trace(self, trace: ExecutionTrace) -> str:
        """保存轨迹"""
        return trace.save_to_filesystem(self.base_dir)
    
    def load_trace(self, user_id: str, date: str, filename: str) -> ExecutionTrace:
        """加载轨迹"""
        filepath = os.path.join(self.base_dir, user_id, date, filename)
        return ExecutionTrace.load_from_filesystem(filepath)
    
    def list_traces(self, user_id: str, date: str = None) -> List[str]:
        """列出轨迹文件"""
        if date is None:
            date = datetime.now().strftime('%Y-%m-%d')
        
        trace_dir = os.path.join(self.base_dir, user_id, date)
        if not os.path.exists(trace_dir):
            return []
        
        return [f for f in os.listdir(trace_dir) if f.endswith('.json')]
    
    def load_all_traces(self, user_id: str, start_date: str = None, end_date: str = None) -> List[ExecutionTrace]:
        """加载所有轨迹"""
        traces = []
        
        if start_date is None:
            start_date = '2026-04-20'  # v2.0.0 发布日期
        
        if end_date is None:
            end_date = datetime.now().strftime('%Y-%m-%d')
        
        # 遍历日期目录
        user_dir = os.path.join(self.base_dir, user_id)
        if not os.path.exists(user_dir):
            return traces
        
        for date_dir in os.listdir(user_dir):
            if start_date <= date_dir <= end_date:
                for filename in self.list_traces(user_id, date_dir):
                    try:
                        trace = self.load_trace(user_id, date_dir, filename)
                        traces.append(trace)
                    except Exception as e:
                        print(f"加载轨迹失败 {filename}: {e}")
        
        return traces
    
    def analyze_performance(self, user_id: str, days: int = 7) -> Dict:
        """分析性能指标"""
        end_date = datetime.now().strftime('%Y-%m-%d')
        start_date = (datetime.now().timestamp() - days * 86400)
        start_date = datetime.fromtimestamp(start_date).strftime('%Y-%m-%d')
        
        traces = self.load_all_traces(user_id, start_date, end_date)
        
        if not traces:
            return {'error': 'No traces found'}
        
        # 计算统计
        total_traces = len(traces)
        total_latency = sum(t.performance_metrics.get('total_latency_ms', 0) for t in traces)
        scheduler_latency = sum(t.performance_metrics.get('scheduler_latency_ms', 0) for t in traces)
        memory_latency = sum(t.performance_metrics.get('memory_latency_ms', 0) for t in traces)
        karpathy_latency = sum(t.performance_metrics.get('karpathy_latency_ms', 0) for t in traces)
        generation_latency = sum(t.performance_metrics.get('generation_latency_ms', 0) for t in traces)
        
        return {
            'total_traces': total_traces,
            'avg_total_latency_ms': total_latency / total_traces if total_traces > 0 else 0,
            'avg_scheduler_latency_ms': scheduler_latency / total_traces if total_traces > 0 else 0,
            'avg_memory_latency_ms': memory_latency / total_traces if total_traces > 0 else 0,
            'avg_karpathy_latency_ms': karpathy_latency / total_traces if total_traces > 0 else 0,
            'avg_generation_latency_ms': generation_latency / total_traces if total_traces > 0 else 0,
            'date_range': f"{start_date} ~ {end_date}"
        }


# 单例模式
_trace_manager = None

def get_trace_manager() -> TraceManager:
    """获取轨迹管理器实例"""
    global _trace_manager
    if _trace_manager is None:
        _trace_manager = TraceManager()
    return _trace_manager


if __name__ == "__main__":
    # 测试
    print("=" * 60)
    print("执行轨迹记录器测试")
    print("=" * 60)
    
    # 创建轨迹
    trace = ExecutionTrace(
        query="什么是 Transformer",
        user_id="test_user",
        session_id="test_session"
    )
    
    # 记录各阶段
    trace.record_scheduler({'query_type': 'knowledge'}, 0.4)
    trace.record_memory([{'content': '记忆内容'}], 45.0)
    trace.record_karpathy({'confidence': 0.95}, 98.0)
    trace.record_generation({'answer': '答案'}, 1200.0)
    
    # 保存
    filepath = trace.save_to_filesystem()
    print(f"\n✅ 轨迹已保存：{filepath}")
    
    # 加载
    loaded_trace = ExecutionTrace.load_from_filesystem(filepath)
    print(f"✅ 轨迹已加载：{loaded_trace.query}")
    
    # 分析
    manager = get_trace_manager()
    stats = manager.analyze_performance("test_user", days=1)
    print(f"\n📊 性能统计:")
    for key, value in stats.items():
        print(f"  {key}: {value}")
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)
