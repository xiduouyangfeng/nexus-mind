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
文件系统级记忆存储 - Nexus Mind v2.0.0

功能:
- 将记忆存储到文件系统
- 支持完整执行轨迹保存
- 便于查询和分析
- 符合 MetaHarness 理念

作者：Captain
日期：2026-04-20
"""

import os
import json
import shutil
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path


class FileSystemMemoryStorage:
    """文件系统级记忆存储"""
    
    def __init__(self, base_dir: str = None):
        if base_dir is None:
            base_dir = os.path.expanduser("~/.openclaw/workspace/memory/fs_storage")
        self.base_dir = base_dir
        
        # 创建目录结构
        self._create_directory_structure()
    
    def _create_directory_structure(self):
        """创建目录结构"""
        dirs = [
            self.base_dir,
            os.path.join(self.base_dir, 'traces'),      # 执行轨迹
            os.path.join(self.base_dir, 'memories'),    # 记忆内容
            os.path.join(self.base_dir, 'diagnostics'), # 诊断报告
            os.path.join(self.base_dir, 'feedback'),    # 用户反馈
            os.path.join(self.base_dir, 'analytics'),   # 分析结果
        ]
        
        for dir_path in dirs:
            os.makedirs(dir_path, exist_ok=True)
    
    def save_execution_trace(self, trace: Any, user_id: str) -> str:
        """
        保存执行轨迹到文件系统
        
        Args:
            trace: ExecutionTrace 对象
            user_id: 用户 ID
        
        Returns:
            保存的文件路径
        """
        # 目录结构：traces/{user_id}/{date}/{timestamp}-{trace_id}.json
        date_dir = trace.timestamp.strftime('%Y-%m-%d')
        trace_dir = os.path.join(self.base_dir, 'traces', user_id, date_dir)
        os.makedirs(trace_dir, exist_ok=True)
        
        # 文件名
        timestamp_str = trace.timestamp.strftime('%H%M%S')
        filename = f"{timestamp_str}-{trace.trace_id}.json"
        filepath = os.path.join(trace_dir, filename)
        
        # 保存完整轨迹
        trace_data = trace.to_dict()
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(trace_data, f, ensure_ascii=False, indent=2)
        
        # 同时保存原始查询
        query_file = os.path.join(trace_dir, f"{timestamp_str}-{trace.trace_id}.query.txt")
        with open(query_file, 'w', encoding='utf-8') as f:
            f.write(trace.query)
        
        # 保存调度决策
        if trace.scheduler_decision:
            decision_file = os.path.join(trace_dir, f"{timestamp_str}-{trace.trace_id}.decision.json")
            with open(decision_file, 'w', encoding='utf-8') as f:
                json.dump(trace.scheduler_decision, f, ensure_ascii=False, indent=2)
        
        # 保存检索结果
        results_file = os.path.join(trace_dir, f"{timestamp_str}-{trace.trace_id}.results.json")
        results_data = {
            'memory_results': trace.memory_results,
            'karpathy_results': trace.karpathy_results
        }
        with open(results_file, 'w', encoding='utf-8') as f:
            json.dump(results_data, f, ensure_ascii=False, indent=2)
        
        return filepath
    
    def save_diagnostic_report(self, report: Dict, user_id: str, trace_id: str, 
                              timestamp: datetime = None) -> str:
        """
        保存诊断报告
        
        Args:
            report: 诊断报告
            user_id: 用户 ID
            trace_id: 轨迹 ID
            timestamp: 时间戳
        
        Returns:
            保存的文件路径
        """
        if timestamp is None:
            timestamp = datetime.now()
        
        date_dir = timestamp.strftime('%Y-%m-%d')
        diagnostic_dir = os.path.join(self.base_dir, 'diagnostics', user_id, date_dir)
        os.makedirs(diagnostic_dir, exist_ok=True)
        
        filename = f"{trace_id}.diagnostic.json"
        filepath = os.path.join(diagnostic_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        
        return filepath
    
    def save_user_feedback(self, trace_id: str, feedback: Dict, user_id: str,
                          timestamp: datetime = None) -> str:
        """
        保存用户反馈
        
        Args:
            trace_id: 轨迹 ID
            feedback: 反馈数据
            user_id: 用户 ID
            timestamp: 时间戳
        
        Returns:
            保存的文件路径
        """
        if timestamp is None:
            timestamp = datetime.now()
        
        date_dir = timestamp.strftime('%Y-%m-%d')
        feedback_dir = os.path.join(self.base_dir, 'feedback', user_id, date_dir)
        os.makedirs(feedback_dir, exist_ok=True)
        
        filename = f"{trace_id}.feedback.json"
        filepath = os.path.join(feedback_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(feedback, f, ensure_ascii=False, indent=2)
        
        return filepath
    
    def load_trace(self, user_id: str, date: str, filename: str) -> Dict:
        """
        加载轨迹文件
        
        Args:
            user_id: 用户 ID
            date: 日期 (YYYY-MM-DD)
            filename: 文件名
        
        Returns:
            轨迹数据
        """
        filepath = os.path.join(self.base_dir, 'traces', user_id, date, filename)
        
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def list_traces(self, user_id: str, date: str = None) -> List[str]:
        """
        列出轨迹文件
        
        Args:
            user_id: 用户 ID
            date: 日期 (可选，默认今天)
        
        Returns:
            文件名列表
        """
        if date is None:
            date = datetime.now().strftime('%Y-%m-%d')
        
        trace_dir = os.path.join(self.base_dir, 'traces', user_id, date)
        if not os.path.exists(trace_dir):
            return []
        
        return [f for f in os.listdir(trace_dir) if f.endswith('.json')]
    
    def query_traces(self, user_id: str, start_date: str = None, 
                    end_date: str = None, filters: Dict = None) -> List[Dict]:
        """
        查询轨迹
        
        Args:
            user_id: 用户 ID
            start_date: 开始日期 (字符串或时间戳)
            end_date: 结束日期 (字符串)
            filters: 过滤条件
        
        Returns:
            轨迹列表
        """
        traces = []
        
        if start_date is None:
            start_date = '2026-04-20'  # v2.0.0 发布日期
        elif isinstance(start_date, float):
            # 如果是时间戳，转换为日期字符串
            start_date = datetime.fromtimestamp(start_date).strftime('%Y-%m-%d')
        
        if end_date is None:
            end_date = datetime.now().strftime('%Y-%m-%d')
        
        # 遍历日期目录
        user_dir = os.path.join(self.base_dir, 'traces', user_id)
        if not os.path.exists(user_dir):
            return traces
        
        for date_dir in os.listdir(user_dir):
            if start_date <= date_dir <= end_date:
                for filename in self.list_traces(user_id, date_dir):
                    try:
                        trace = self.load_trace(user_id, date_dir, filename)
                        
                        # 应用过滤
                        if filters:
                            if not self._apply_filters(trace, filters):
                                continue
                        
                        traces.append(trace)
                    except Exception as e:
                        print(f"加载轨迹失败 {filename}: {e}")
        
        return traces
    
    def analyze_patterns(self, user_id: str, days: int = 7) -> Dict:
        """
        分析使用模式
        
        Args:
            user_id: 用户 ID
            days: 分析天数
        
        Returns:
            模式分析结果
        """
        end_date = datetime.now().strftime('%Y-%m-%d')
        start_date = (datetime.now().timestamp() - days * 86400)
        start_date = datetime.fromtimestamp(start_date).strftime('%Y-%m-%d')
        
        traces = self.query_traces(user_id, start_date, end_date)
        
        if not traces:
            return {'error': 'No traces found'}
        
        # 分析
        total_traces = len(traces)
        
        # 查询类型分布
        query_types = {}
        for trace in traces:
            scheduler = trace.get('scheduler_decision', {})
            qtype = scheduler.get('query_type', 'unknown')
            query_types[qtype] = query_types.get(qtype, 0) + 1
        
        # 性能统计
        total_latency = sum(t.get('performance_metrics', {}).get('total_latency_ms', 0) for t in traces)
        avg_latency = total_latency / total_traces if total_traces > 0 else 0
        
        # 质量统计
        quality_scores = []
        for trace in traces:
            perf = trace.get('performance_metrics', {})
            if perf.get('total_latency_ms', 0) < 2000:
                quality_scores.append('good')
            elif perf.get('total_latency_ms', 0) < 3000:
                quality_scores.append('fair')
            else:
                quality_scores.append('poor')
        
        quality_distribution = {
            'good': quality_scores.count('good'),
            'fair': quality_scores.count('fair'),
            'poor': quality_scores.count('poor')
        }
        
        return {
            'total_traces': total_traces,
            'date_range': f"{start_date} ~ {end_date}",
            'query_type_distribution': query_types,
            'avg_latency_ms': avg_latency,
            'quality_distribution': quality_distribution,
            'traces_per_day': total_traces / days if days > 0 else 0
        }
    
    def _apply_filters(self, trace: Dict, filters: Dict) -> bool:
        """应用过滤条件"""
        for key, value in filters.items():
            if key == 'query_type':
                scheduler = trace.get('scheduler_decision', {})
                if scheduler.get('query_type') != value:
                    return False
            elif key == 'min_quality':
                perf = trace.get('performance_metrics', {})
                if perf.get('total_latency_ms', 0) > 3000:
                    return False
            elif key == 'has_feedback':
                has_feedback = trace.get('user_feedback') is not None
                if has_feedback != value:
                    return False
        
        return True
    
    def cleanup_old_traces(self, days_to_keep: int = 30) -> int:
        """
        清理旧轨迹
        
        Args:
            days_to_keep: 保留天数
        
        Returns:
            删除的文件数
        """
        cutoff_date = datetime.now().timestamp() - days_to_keep * 86400
        cutoff_date_str = datetime.fromtimestamp(cutoff_date).strftime('%Y-%m-%d')
        
        deleted_count = 0
        
        # 遍历所有用户
        traces_dir = os.path.join(self.base_dir, 'traces')
        if not os.path.exists(traces_dir):
            return 0
        
        for user_id in os.listdir(traces_dir):
            user_dir = os.path.join(traces_dir, user_id)
            if not os.path.isdir(user_dir):
                continue
            
            for date_dir in os.listdir(user_dir):
                if date_dir < cutoff_date_str:
                    # 删除整个日期目录
                    dir_to_delete = os.path.join(user_dir, date_dir)
                    shutil.rmtree(dir_to_delete)
                    deleted_count += 1
        
        return deleted_count
    
    def export_traces(self, user_id: str, output_file: str, 
                     start_date: str = None, end_date: str = None) -> str:
        """
        导出轨迹到文件
        
        Args:
            user_id: 用户 ID
            output_file: 输出文件路径
            start_date: 开始日期
            end_date: 结束日期
        
        Returns:
            输出文件路径
        """
        traces = self.query_traces(user_id, start_date, end_date)
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(traces, f, ensure_ascii=False, indent=2)
        
        return output_file
    
    def get_storage_stats(self) -> Dict:
        """获取存储统计"""
        stats = {
            'base_dir': self.base_dir,
            'total_size_mb': 0,
            'trace_count': 0,
            'user_count': 0
        }
        
        # 计算大小
        if os.path.exists(self.base_dir):
            total_size = 0
            for dirpath, dirnames, filenames in os.walk(self.base_dir):
                for filename in filenames:
                    filepath = os.path.join(dirpath, filename)
                    total_size += os.path.getsize(filepath)
                    if filename.endswith('.json'):
                        stats['trace_count'] += 1
            
            stats['total_size_mb'] = total_size / (1024 * 1024)
        
        # 计算用户数
        traces_dir = os.path.join(self.base_dir, 'traces')
        if os.path.exists(traces_dir):
            stats['user_count'] = len([d for d in os.listdir(traces_dir) 
                                      if os.path.isdir(os.path.join(traces_dir, d))])
        
        return stats


# 单例模式
_fs_storage = None

def get_fs_storage() -> FileSystemMemoryStorage:
    """获取文件系统存储实例"""
    global _fs_storage
    if _fs_storage is None:
        _fs_storage = FileSystemMemoryStorage()
    return _fs_storage


if __name__ == "__main__":
    # 测试
    print("=" * 60)
    print("文件系统级记忆存储测试")
    print("=" * 60)
    
    storage = get_fs_storage()
    
    # 测试保存
    from execution_trace import ExecutionTrace
    trace = ExecutionTrace(query="什么是 Transformer", user_id="test_user")
    trace.record_scheduler({'query_type': 'knowledge'}, 0.4)
    trace.record_memory([{'content': '记忆内容'}], 45.0)
    trace.record_karpathy({'confidence': 0.95}, 98.0)
    trace.record_generation({'answer': '答案'}, 1200.0)
    
    filepath = storage.save_execution_trace(trace, "test_user")
    print(f"\n✅ 轨迹已保存：{filepath}")
    
    # 测试查询
    traces = storage.query_traces("test_user")
    print(f"✅ 查询到 {len(traces)} 条轨迹")
    
    # 测试分析
    patterns = storage.analyze_patterns("test_user", days=1)
    print(f"\n📊 模式分析:")
    print(f"  总轨迹数：{patterns['total_traces']}")
    print(f"  平均延迟：{patterns['avg_latency_ms']:.1f}ms")
    print(f"  查询类型：{patterns['query_type_distribution']}")
    
    # 测试统计
    stats = storage.get_storage_stats()
    print(f"\n💾 存储统计:")
    print(f"  总大小：{stats['total_size_mb']:.2f}MB")
    print(f"  轨迹数：{stats['trace_count']}")
    print(f"  用户数：{stats['user_count']}")
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)
