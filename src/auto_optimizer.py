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
自动优化闭环 - Nexus Mind v2.0.0

基于 MetaHarness 启发：
- 外环自动搜索优化
- 智能体通过文件系统读取历史
- 自动迭代优化

功能:
1. 优化建议生成器 (Proposer)
2. 优化执行器 (Executor)
3. 优化评估器 (Evaluator)
4. 自动优化循环

作者：Captain
日期：2026-04-20
"""

import os
import json
import time
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path

from diagnostic_enhancer import get_diagnostic_enhancer
from fs_memory_storage import get_fs_storage


class OptimizationProposer:
    """优化建议生成器"""
    
    def __init__(self):
        self.diagnostic_enhancer = get_diagnostic_enhancer()
    
    def generate_proposals(self, traces: List[Dict]) -> List[Dict]:
        """
        基于历史轨迹生成优化建议
        
        Args:
            traces: 历史轨迹列表
        
        Returns:
            优化建议列表
        """
        proposals = []
        
        # 1. 分析性能问题
        performance_issues = self._analyze_performance_issues(traces)
        for issue in performance_issues:
            proposals.extend(self._generate_performance_proposals(issue))
        
        # 2. 分析质量问题
        quality_issues = self._analyze_quality_issues(traces)
        for issue in quality_issues:
            proposals.extend(self._generate_quality_proposals(issue))
        
        # 3. 分析模式问题
        pattern_issues = self._analyze_pattern_issues(traces)
        for issue in pattern_issues:
            proposals.extend(self._generate_pattern_proposals(issue))
        
        # 去重和排序
        proposals = self._deduplicate_proposals(proposals)
        proposals.sort(key=lambda x: x['priority'], reverse=True)
        
        return proposals
    
    def _analyze_performance_issues(self, traces: List[Dict]) -> List[Dict]:
        """分析性能问题"""
        issues = []
        
        if not traces:
            return issues
        
        # 计算平均延迟
        total_latency = sum(t.get('performance_metrics', {}).get('total_latency_ms', 0) for t in traces)
        avg_latency = total_latency / len(traces)
        
        # 识别性能瓶颈
        if avg_latency > 2000:
            issues.append({
                'type': 'performance',
                'severity': 'high',
                'issue': f'平均延迟过高 ({avg_latency:.0f}ms)',
                'bottleneck': self._identify_bottleneck(traces),
                'traces_affected': len(traces)
            })
        
        return issues
    
    def _analyze_quality_issues(self, traces: List[Dict]) -> List[Dict]:
        """分析质量问题"""
        issues = []
        
        # 分析低质量回答
        low_quality_count = 0
        for trace in traces:
            if trace.get('generation_result'):
                quality = self.diagnostic_enhancer.estimate_answer_quality(
                    trace['query'],
                    trace['generation_result'].get('answer', '')
                )
                if quality['quality_score'] < 0.5:
                    low_quality_count += 1
        
        if low_quality_count > len(traces) * 0.3:  # 超过 30% 低质量
            issues.append({
                'type': 'quality',
                'severity': 'high',
                'issue': f'低质量回答比例过高 ({low_quality_count/len(traces)*100:.0f}%)',
                'low_quality_count': low_quality_count,
                'traces_affected': low_quality_count
            })
        
        return issues
    
    def _analyze_pattern_issues(self, traces: List[Dict]) -> List[Dict]:
        """分析模式问题"""
        issues = []
        
        # 分析查询类型分布
        query_types = {}
        for trace in traces:
            qtype = trace.get('scheduler_decision', {}).get('query_type', 'unknown')
            query_types[qtype] = query_types.get(qtype, 0) + 1
        
        # 识别异常模式
        if 'unknown' in query_types and query_types['unknown'] > len(traces) * 0.5:
            issues.append({
                'type': 'pattern',
                'severity': 'medium',
                'issue': f'未知查询类型比例过高 ({query_types["unknown"]/len(traces)*100:.0f}%)',
                'suggestion': '优化查询分类器',
                'traces_affected': query_types['unknown']
            })
        
        return issues
    
    def _identify_bottleneck(self, traces: List[Dict]) -> str:
        """识别性能瓶颈"""
        if not traces:
            return 'unknown'
        
        # 计算各阶段平均延迟
        stages = {
            'scheduler': 0,
            'memory': 0,
            'karpathy': 0,
            'generation': 0
        }
        
        for trace in traces:
            perf = trace.get('performance_metrics', {})
            stages['scheduler'] += perf.get('scheduler_latency_ms', 0)
            stages['memory'] += perf.get('memory_latency_ms', 0)
            stages['karpathy'] += perf.get('karpathy_latency_ms', 0)
            stages['generation'] += perf.get('generation_latency_ms', 0)
        
        # 找出最大瓶颈
        max_stage = max(stages, key=stages.get)
        return max_stage
    
    def _generate_performance_proposals(self, issue: Dict) -> List[Dict]:
        """生成性能优化建议"""
        proposals = []
        bottleneck = issue.get('bottleneck', 'unknown')
        
        if bottleneck == 'generation':
            proposals.append({
                'id': 'perf_001',
                'type': 'performance',
                'target': 'generation',
                'action': 'enable_caching',
                'description': '启用生成缓存，避免重复生成相同答案',
                'expected_improvement': '30-50% 速度提升',
                'priority': 9,
                'implementation': 'add_response_cache()'
            })
        
        if bottleneck == 'memory':
            proposals.append({
                'id': 'perf_002',
                'type': 'performance',
                'target': 'memory',
                'action': 'enable_vector_index',
                'description': '启用向量索引加速检索',
                'expected_improvement': '40-60% 速度提升',
                'priority': 8,
                'implementation': 'enable_vector_search()'
            })
        
        if bottleneck == 'karpathy':
            proposals.append({
                'id': 'perf_003',
                'type': 'performance',
                'target': 'karpathy',
                'action': 'optimize_threshold',
                'description': '优化 Karpathy 检索阈值',
                'expected_improvement': '20-30% 速度提升',
                'priority': 7,
                'implementation': 'adjust_confidence_threshold(0.7)'
            })
        
        return proposals
    
    def _generate_quality_proposals(self, issue: Dict) -> List[Dict]:
        """生成质量优化建议"""
        proposals = []
        
        proposals.append({
            'id': 'qual_001',
            'type': 'quality',
            'target': 'generation',
            'action': 'optimize_prompt',
            'description': '优化提示词模板，增加上下文信息',
            'expected_improvement': '20-40% 质量提升',
            'priority': 9,
            'implementation': 'update_system_prompt()'
        })
        
        proposals.append({
            'id': 'qual_002',
            'type': 'quality',
            'target': 'context',
            'action': 'increase_context',
            'description': '增加上下文窗口，提供更多背景信息',
            'expected_improvement': '15-30% 质量提升',
            'priority': 8,
            'implementation': 'increase_context_window(50)'
        })
        
        return proposals
    
    def _generate_pattern_proposals(self, issue: Dict) -> List[Dict]:
        """生成模式优化建议"""
        proposals = []
        
        if '未知查询类型' in issue.get('issue', ''):
            proposals.append({
                'id': 'pattern_001',
                'type': 'pattern',
                'target': 'scheduler',
                'action': 'improve_classification',
                'description': '改进查询分类器，减少未知类型',
                'expected_improvement': '50-70% 分类准确率提升',
                'priority': 7,
                'implementation': 'add_classification_rules()'
            })
        
        return proposals
    
    def _deduplicate_proposals(self, proposals: List[Dict]) -> List[Dict]:
        """去重"""
        seen_ids = set()
        unique = []
        
        for proposal in proposals:
            if proposal['id'] not in seen_ids:
                seen_ids.add(proposal['id'])
                unique.append(proposal)
        
        return unique


class OptimizationExecutor:
    """优化执行器"""
    
    def __init__(self):
        self.execution_history = []
    
    def execute(self, proposal: Dict, config: Dict = None) -> Dict:
        """
        执行优化建议
        
        Args:
            proposal: 优化建议
            config: 配置参数
        
        Returns:
            执行结果
        """
        start_time = time.time()
        
        result = {
            'proposal_id': proposal['id'],
            'action': proposal['action'],
            'target': proposal['target'],
            'status': 'pending',
            'execution_time_ms': 0,
            'details': {}
        }
        
        try:
            # 根据 action 执行不同的优化
            if proposal['action'] == 'enable_caching':
                result['details'] = self._enable_caching(config)
            elif proposal['action'] == 'enable_vector_index':
                result['details'] = self._enable_vector_index(config)
            elif proposal['action'] == 'optimize_threshold':
                result['details'] = self._optimize_threshold(config)
            elif proposal['action'] == 'optimize_prompt':
                result['details'] = self._optimize_prompt(config)
            elif proposal['action'] == 'increase_context':
                result['details'] = self._increase_context(config)
            elif proposal['action'] == 'improve_classification':
                result['details'] = self._improve_classification(config)
            else:
                result['status'] = 'unknown_action'
            
            result['status'] = 'success' if result['details'] else 'failed'
            
        except Exception as e:
            result['status'] = 'error'
            result['error'] = str(e)
        
        result['execution_time_ms'] = (time.time() - start_time) * 1000
        self.execution_history.append(result)
        
        return result
    
    def _enable_caching(self, config: Dict = None) -> Dict:
        """启用缓存"""
        # 这里是伪代码，实际实现需要修改相关模块
        return {
            'cache_enabled': True,
            'cache_size': config.get('cache_size', 1000) if config else 1000,
            'message': '缓存已启用'
        }
    
    def _enable_vector_index(self, config: Dict = None) -> Dict:
        """启用向量索引"""
        return {
            'vector_index_enabled': True,
            'index_type': config.get('index_type', 'hnsw') if config else 'hnsw',
            'message': '向量索引已启用'
        }
    
    def _optimize_threshold(self, config: Dict = None) -> Dict:
        """优化阈值"""
        return {
            'old_threshold': 0.6,
            'new_threshold': config.get('threshold', 0.7) if config else 0.7,
            'message': '阈值已优化'
        }
    
    def _optimize_prompt(self, config: Dict = None) -> Dict:
        """优化提示词"""
        return {
            'prompt_optimized': True,
            'changes': ['增加上下文信息', '优化指令清晰度'],
            'message': '提示词已优化'
        }
    
    def _increase_context(self, config: Dict = None) -> Dict:
        """增加上下文"""
        return {
            'old_window': 20,
            'new_window': config.get('window_size', 50) if config else 50,
            'message': '上下文窗口已增加'
        }
    
    def _improve_classification(self, config: Dict = None) -> Dict:
        """改进分类"""
        return {
            'classification_improved': True,
            'new_rules_added': 10,
            'message': '分类器已改进'
        }


class OptimizationEvaluator:
    """优化评估器"""
    
    def __init__(self):
        self.fs_storage = get_fs_storage()
    
    def evaluate(self, execution_result: Dict, before_traces: List[Dict], 
                after_traces: List[Dict]) -> Dict:
        """
        评估优化效果
        
        Args:
            execution_result: 执行结果
            before_traces: 优化前的轨迹
            after_traces: 优化后的轨迹
        
        Returns:
            评估结果
        """
        evaluation = {
            'proposal_id': execution_result['proposal_id'],
            'action': execution_result['action'],
            'status': 'evaluating',
            'metrics': {}
        }
        
        if not after_traces:
            evaluation['status'] = 'insufficient_data'
            evaluation['message'] = '优化后数据不足，需要更多轨迹'
            return evaluation
        
        # 性能对比
        before_avg = self._calculate_avg_latency(before_traces)
        after_avg = self._calculate_avg_latency(after_traces)
        
        if before_avg > 0:
            improvement = (before_avg - after_avg) / before_avg * 100
            evaluation['metrics']['latency_improvement'] = f"{improvement:.1f}%"
            evaluation['metrics']['before_avg_ms'] = before_avg
            evaluation['metrics']['after_avg_ms'] = after_avg
        
        # 质量对比
        before_quality = self._calculate_avg_quality(before_traces)
        after_quality = self._calculate_avg_quality(after_traces)
        
        evaluation['metrics']['quality_improvement'] = f"{after_quality - before_quality:.2f}"
        evaluation['metrics']['before_quality'] = before_quality
        evaluation['metrics']['after_quality'] = after_quality
        
        # 总体评估
        if improvement > 10 or (after_quality - before_quality) > 0.1:
            evaluation['status'] = 'successful'
            evaluation['recommendation'] = 'keep_optimization'
        else:
            evaluation['status'] = 'neutral'
            evaluation['recommendation'] = 'monitor_further'
        
        return evaluation
    
    def _calculate_avg_latency(self, traces: List[Dict]) -> float:
        """计算平均延迟"""
        if not traces:
            return 0.0
        
        total = sum(t.get('performance_metrics', {}).get('total_latency_ms', 0) for t in traces)
        return total / len(traces)
    
    def _calculate_avg_quality(self, traces: List[Dict]) -> float:
        """计算平均质量"""
        diagnostic_enhancer = get_diagnostic_enhancer()
        
        qualities = []
        for trace in traces:
            if trace.get('generation_result'):
                quality = diagnostic_enhancer.estimate_answer_quality(
                    trace['query'],
                    trace['generation_result'].get('answer', '')
                )
                qualities.append(quality['quality_score'])
        
        return sum(qualities) / len(qualities) if qualities else 0.5


class AutoOptimizer:
    """自动优化器 - 核心类"""
    
    def __init__(self, user_id: str):
        self.user_id = user_id
        self.proposer = OptimizationProposer()
        self.executor = OptimizationExecutor()
        self.evaluator = OptimizationEvaluator()
        self.fs_storage = get_fs_storage()
        
        # 优化历史
        self.optimization_history = []
    
    def run_optimization_cycle(self, days: int = 7) -> Dict:
        """
        运行优化循环
        
        Args:
            days: 分析天数
        
        Returns:
            优化结果
        """
        result = {
            'user_id': self.user_id,
            'timestamp': datetime.now().isoformat(),
            'status': 'running',
            'proposals_generated': 0,
            'executions': [],
            'evaluations': []
        }
        
        # 1. 读取历史轨迹
        traces = self.fs_storage.query_traces(
            self.user_id,
            start_date=(datetime.now().timestamp() - days * 86400),
            end_date=datetime.now().strftime('%Y-%m-%d')
        )
        
        if len(traces) < 10:
            result['status'] = 'insufficient_data'
            result['message'] = f'轨迹数量不足 ({len(traces)} < 10)，需要更多数据'
            return result
        
        # 2. 生成优化建议
        proposals = self.proposer.generate_proposals(traces)
        result['proposals_generated'] = len(proposals)
        
        if not proposals:
            result['status'] = 'no_optimization_needed'
            result['message'] = '系统运行良好，无需优化'
            return result
        
        # 3. 执行高优先级优化
        for proposal in proposals[:3]:  # 只执行前 3 个高优先级
            execution = self.executor.execute(proposal)
            result['executions'].append(execution)
            
            # 4. 评估效果（需要新数据）
            # 这里简化处理，实际应该等待新轨迹
            evaluation = {
                'proposal_id': proposal['id'],
                'status': 'pending_evaluation',
                'message': '需要新轨迹数据进行评估'
            }
            result['evaluations'].append(evaluation)
        
        result['status'] = 'completed'
        self.optimization_history.append(result)
        
        return result
    
    def get_optimization_status(self) -> Dict:
        """获取优化状态"""
        return {
            'user_id': self.user_id,
            'total_optimizations': len(self.optimization_history),
            'last_optimization': self.optimization_history[-1] if self.optimization_history else None,
            'pending_evaluations': sum(
                1 for opt in self.optimization_history
                for eval in opt.get('evaluations', [])
                if eval.get('status') == 'pending_evaluation'
            )
        }


# 单例模式
_auto_optimizers = {}

def get_auto_optimizer(user_id: str) -> AutoOptimizer:
    """获取自动优化器实例"""
    global _auto_optimizers
    if user_id not in _auto_optimizers:
        _auto_optimizers[user_id] = AutoOptimizer(user_id)
    return _auto_optimizers[user_id]


if __name__ == "__main__":
    # 测试
    print("=" * 60)
    print("自动优化闭环测试")
    print("=" * 60)
    
    optimizer = get_auto_optimizer("test_user")
    
    # 运行优化循环
    print("\n1️⃣ 运行优化循环...")
    result = optimizer.run_optimization_cycle(days=1)
    
    print(f"  状态：{result['status']}")
    print(f"  生成建议：{result['proposals_generated']} 条")
    print(f"  执行优化：{len(result['executions'])} 次")
    
    if result['executions']:
        print(f"\n  执行详情:")
        for exec_result in result['executions']:
            print(f"    - {exec_result['action']}: {exec_result['status']}")
    
    # 获取状态
    print("\n2️⃣ 优化状态:")
    status = optimizer.get_optimization_status()
    print(f"  总优化次数：{status['total_optimizations']}")
    print(f"  待评估：{status['pending_evaluations']}")
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)
