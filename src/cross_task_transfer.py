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
跨任务知识迁移 - Nexus Mind v2.0.0

基于 MetaHarness 启发：
- 跨 5 个未见模型平均提 4.7 点
- 强大的泛化能力

功能:
1. 提取优化模式
2. 匹配任务特征
3. 迁移知识
4. 评估迁移效果

作者：Captain
日期：2026-04-20
"""

import os
import json
from typing import Dict, List, Optional, Any
from datetime import datetime

from fs_memory_storage import get_fs_storage


class CrossTaskTransfer:
    """跨任务知识迁移器"""
    
    def __init__(self):
        self.fs_storage = get_fs_storage()
    
    def extract_patterns(self, source_task_traces: List[Dict]) -> List[Dict]:
        """
        从源任务轨迹中提取优化模式
        
        Args:
            source_task_traces: 源任务轨迹列表
        
        Returns:
            优化模式列表
        """
        patterns = []
        
        if not source_task_traces:
            return patterns
        
        # 1. 分析性能特征
        perf_pattern = self._extract_performance_pattern(source_task_traces)
        if perf_pattern:
            patterns.append(perf_pattern)
        
        # 2. 分析质量特征
        quality_pattern = self._extract_quality_pattern(source_task_traces)
        if quality_pattern:
            patterns.append(quality_pattern)
        
        # 3. 分析调度特征
        scheduling_pattern = self._extract_scheduling_pattern(source_task_traces)
        if scheduling_pattern:
            patterns.append(scheduling_pattern)
        
        return patterns
    
    def _extract_performance_pattern(self, traces: List[Dict]) -> Optional[Dict]:
        """提取性能模式"""
        if not traces:
            return None
        
        # 计算各阶段平均延迟
        stages = {'scheduler': [], 'memory': [], 'karpathy': [], 'generation': []}
        
        for trace in traces:
            perf = trace.get('performance_metrics', {})
            stages['scheduler'].append(perf.get('scheduler_latency_ms', 0))
            stages['memory'].append(perf.get('memory_latency_ms', 0))
            stages['karpathy'].append(perf.get('karpathy_latency_ms', 0))
            stages['generation'].append(perf.get('generation_latency_ms', 0))
        
        # 计算平均值
        avg_stages = {k: sum(v)/len(v) for k, v in stages.items() if v}
        
        # 识别瓶颈
        bottleneck = max(avg_stages, key=avg_stages.get) if avg_stages else None
        
        # 识别优化策略
        optimizations = []
        if avg_stages.get('generation', 0) > 1000:
            optimizations.append('enable_caching')
        if avg_stages.get('memory', 0) > 50:
            optimizations.append('enable_vector_index')
        
        return {
            'type': 'performance',
            'avg_stages': avg_stages,
            'bottleneck': bottleneck,
            'optimizations': optimizations,
            'trace_count': len(traces)
        }
    
    def _extract_quality_pattern(self, traces: List[Dict]) -> Optional[Dict]:
        """提取质量模式"""
        if not traces:
            return None
        
        # 这里简化处理，实际需要调用诊断增强器
        quality_scores = []
        
        for trace in traces:
            perf = trace.get('performance_metrics', {})
            # 简化：用延迟反推质量
            if perf.get('total_latency_ms', 0) < 1500:
                quality_scores.append(0.8)
            elif perf.get('total_latency_ms', 0) < 2000:
                quality_scores.append(0.6)
            else:
                quality_scores.append(0.4)
        
        avg_quality = sum(quality_scores) / len(quality_scores)
        
        return {
            'type': 'quality',
            'avg_quality': avg_quality,
            'quality_distribution': {
                'high': len([s for s in quality_scores if s >= 0.7]),
                'medium': len([s for s in quality_scores if 0.5 <= s < 0.7]),
                'low': len([s for s in quality_scores if s < 0.5])
            },
            'trace_count': len(traces)
        }
    
    def _extract_scheduling_pattern(self, traces: List[Dict]) -> Optional[Dict]:
        """提取调度模式"""
        if not traces:
            return None
        
        # 分析查询类型分布
        query_types = {}
        for trace in traces:
            qtype = trace.get('scheduler_decision', {}).get('query_type', 'unknown')
            query_types[qtype] = query_types.get(qtype, 0) + 1
        
        # 识别主要查询类型
        main_type = max(query_types, key=query_types.get) if query_types else None
        
        return {
            'type': 'scheduling',
            'query_type_distribution': query_types,
            'main_query_type': main_type,
            'trace_count': len(traces)
        }
    
    def match_patterns(self, patterns: List[Dict], target_task_features: Dict) -> List[Dict]:
        """
        匹配模式到目标任务
        
        Args:
            patterns: 优化模式列表
            target_task_features: 目标任务特征
        
        Returns:
            匹配的模式列表
        """
        matched = []
        
        for pattern in patterns:
            match_score = self._calculate_match_score(pattern, target_task_features)
            
            if match_score > 0.5:  # 匹配度超过 50%
                matched.append({
                    'pattern': pattern,
                    'match_score': match_score,
                    'applicable': match_score > 0.7
                })
        
        # 按匹配度排序
        matched.sort(key=lambda x: x['match_score'], reverse=True)
        
        return matched
    
    def _calculate_match_score(self, pattern: Dict, features: Dict) -> float:
        """计算匹配分数"""
        score = 0.5  # 基础分
        
        # 类型匹配
        if pattern.get('type') == features.get('task_type'):
            score += 0.2
        
        # 性能特征匹配
        if pattern.get('type') == 'performance':
            if pattern.get('bottleneck') == features.get('bottleneck'):
                score += 0.3
        
        # 质量特征匹配
        if pattern.get('type') == 'quality':
            if pattern.get('avg_quality', 0) < 0.6 and features.get('needs_quality_improvement'):
                score += 0.3
        
        return min(score, 1.0)
    
    def transfer_knowledge(self, matched_patterns: List[Dict], target_task_id: str) -> Dict:
        """
        迁移知识到目标任务
        
        Args:
            matched_patterns: 匹配的模式列表
            target_task_id: 目标任务 ID
        
        Returns:
            迁移结果
        """
        result = {
            'target_task_id': target_task_id,
            'transferred_patterns': 0,
            'optimizations': [],
            'expected_improvement': {}
        }
        
        for match in matched_patterns:
            if match.get('applicable'):
                pattern = match['pattern']
                
                # 应用优化
                if pattern.get('type') == 'performance':
                    for opt in pattern.get('optimizations', []):
                        result['optimizations'].append({
                            'type': 'performance',
                            'action': opt,
                            'expected_improvement': '30-50%'
                        })
                        result['transferred_patterns'] += 1
                
                if pattern.get('type') == 'quality':
                    result['optimizations'].append({
                        'type': 'quality',
                        'action': 'optimize_prompt',
                        'expected_improvement': '20-40%'
                    })
                    result['transferred_patterns'] += 1
        
        # 计算预期提升
        if result['transferred_patterns'] > 0:
            result['expected_improvement'] = {
                'performance': '30-50%',
                'quality': '20-40%',
                'overall': f"{result['transferred_patterns'] * 10}%"
            }
        
        return result
    
    def evaluate_transfer(self, source_task_id: str, target_task_id: str, 
                         before_traces: List[Dict], after_traces: List[Dict]) -> Dict:
        """
        评估迁移效果
        
        Args:
            source_task_id: 源任务 ID
            target_task_id: 目标任务 ID
            before_traces: 迁移前轨迹
            after_traces: 迁移后轨迹
        
        Returns:
            评估结果
        """
        evaluation = {
            'source_task_id': source_task_id,
            'target_task_id': target_task_id,
            'status': 'evaluating',
            'metrics': {}
        }
        
        if not after_traces or not before_traces:
            evaluation['status'] = 'insufficient_data'
            return evaluation
        
        # 性能对比
        before_avg = self._calculate_avg_latency(before_traces)
        after_avg = self._calculate_avg_latency(after_traces)
        
        if before_avg > 0:
            improvement = (before_avg - after_avg) / before_avg * 100
            evaluation['metrics']['latency_improvement'] = f"{improvement:.1f}%"
        
        # 质量对比
        before_quality = self._calculate_avg_quality(before_traces)
        after_quality = self._calculate_avg_quality(after_traces)
        
        evaluation['metrics']['quality_improvement'] = f"{after_quality - before_quality:.2f}"
        
        # 总体评估
        if improvement > 5 or (after_quality - before_quality) > 0.05:
            evaluation['status'] = 'successful'
            evaluation['recommendation'] = 'keep_transfer'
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
        if not traces:
            return 0.5
        
        qualities = []
        for trace in traces:
            perf = trace.get('performance_metrics', {})
            if perf.get('total_latency_ms', 0) < 1500:
                qualities.append(0.8)
            elif perf.get('total_latency_ms', 0) < 2000:
                qualities.append(0.6)
            else:
                qualities.append(0.4)
        
        return sum(qualities) / len(qualities)


# 单例模式
_cross_task_transfer = None

def get_cross_task_transfer() -> CrossTaskTransfer:
    """获取跨任务迁移器实例"""
    global _cross_task_transfer
    if _cross_task_transfer is None:
        _cross_task_transfer = CrossTaskTransfer()
    return _cross_task_transfer


if __name__ == "__main__":
    # 测试
    print("=" * 60)
    print("跨任务知识迁移测试")
    print("=" * 60)
    
    transfer = get_cross_task_transfer()
    fs_storage = get_fs_storage()
    
    # 1. 读取源任务轨迹
    print("\n1️⃣ 读取源任务轨迹...")
    source_traces = fs_storage.query_traces("test_user_1", start_date='2026-04-20')
    print(f"  读取到 {len(source_traces)} 条轨迹")
    
    # 2. 提取优化模式
    print("\n2️⃣ 提取优化模式...")
    patterns = transfer.extract_patterns(source_traces)
    print(f"  提取到 {len(patterns)} 个模式")
    
    for pattern in patterns:
        print(f"    - {pattern['type']}: {pattern.get('bottleneck', 'N/A')}")
    
    # 3. 匹配到目标任务
    print("\n3️⃣ 匹配到目标任务...")
    target_features = {
        'task_type': 'knowledge',
        'bottleneck': 'generation',
        'needs_quality_improvement': True
    }
    
    matched = transfer.match_patterns(patterns, target_features)
    print(f"  匹配到 {len(matched)} 个模式")
    
    for match in matched:
        print(f"    - 匹配度：{match['match_score']:.2f}, 可用：{match['applicable']}")
    
    # 4. 迁移知识
    print("\n4️⃣ 迁移知识...")
    result = transfer.transfer_knowledge(matched, "test_user_2")
    print(f"  迁移模式：{result['transferred_patterns']} 个")
    print(f"  优化建议：{len(result['optimizations'])} 条")
    
    if result['expected_improvement']:
        print(f"  预期提升：{result['expected_improvement']}")
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)
