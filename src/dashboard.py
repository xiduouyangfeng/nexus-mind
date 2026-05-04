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
可视化仪表盘 - Nexus Mind v2.0.0

功能:
1. 性能监控
2. 使用统计
3. 优化建议

作者：Captain
日期：2026-04-20
"""

import os
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from pathlib import Path

from fs_memory_storage import get_fs_storage


class Dashboard:
    """可视化仪表盘"""
    
    def __init__(self, user_id: str):
        self.user_id = user_id
        self.fs_storage = get_fs_storage()
        self.base_dir = os.path.expanduser("~/.openclaw/workspace/memory/dashboard")
        os.makedirs(self.base_dir, exist_ok=True)
    
    def performance_monitoring(self, days: int = 7) -> Dict:
        """
        性能监控
        
        Args:
            days: 监控天数
        
        Returns:
            性能监控报告
        """
        report = {
            'user_id': self.user_id,
            'period_days': days,
            'generated_at': datetime.now().isoformat(),
            'metrics': {},
            'trends': {},
            'alerts': []
        }
        
        # 读取轨迹数据
        traces = self.fs_storage.query_traces(
            self.user_id,
            start_date=(datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d'),
            end_date=datetime.now().strftime('%Y-%m-%d')
        )
        
        if not traces:
            report['alerts'].append('数据不足，无法生成性能报告')
            return report
        
        # 计算性能指标
        latencies = [t.get('performance_metrics', {}).get('total_latency_ms', 0) for t in traces]
        
        report['metrics'] = {
            'total_queries': len(traces),
            'avg_latency_ms': sum(latencies) / len(latencies) if latencies else 0,
            'min_latency_ms': min(latencies) if latencies else 0,
            'max_latency_ms': max(latencies) if latencies else 0,
            'p95_latency_ms': self._calculate_percentile(latencies, 95),
            'p99_latency_ms': self._calculate_percentile(latencies, 99)
        }
        
        # 分析趋势
        report['trends'] = self._analyze_trends(traces, days)
        
        # 生成警报
        if report['metrics']['avg_latency_ms'] > 2000:
            report['alerts'].append('平均延迟过高 (>2s)')
        if report['metrics']['p99_latency_ms'] > 5000:
            report['alerts'].append('P99 延迟过高 (>5s)')
        
        return report
    
    def _calculate_percentile(self, data: List[float], percentile: int) -> float:
        """计算百分位数"""
        if not data:
            return 0.0
        
        sorted_data = sorted(data)
        index = int(len(sorted_data) * percentile / 100)
        return sorted_data[min(index, len(sorted_data) - 1)]
    
    def _analyze_trends(self, traces: List[Dict], days: int) -> Dict:
        """分析趋势"""
        # 按天分组
        daily_stats = {}
        
        for trace in traces:
            date = trace.get('timestamp', '')[:10]  # YYYY-MM-DD
            if date not in daily_stats:
                daily_stats[date] = {'latencies': [], 'count': 0}
            
            latency = trace.get('performance_metrics', {}).get('total_latency_ms', 0)
            daily_stats[date]['latencies'].append(latency)
            daily_stats[date]['count'] += 1
        
        # 计算每天的平均延迟
        trends = {
            'daily_avg_latency': {},
            'daily_query_count': {}
        }
        
        for date, stats in daily_stats.items():
            trends['daily_avg_latency'][date] = sum(stats['latencies']) / len(stats['latencies']) if stats['latencies'] else 0
            trends['daily_query_count'][date] = stats['count']
        
        return trends
    
    def usage_analytics(self, days: int = 7) -> Dict:
        """
        使用统计
        
        Args:
            days: 分析天数
        
        Returns:
            使用统计报告
        """
        report = {
            'user_id': self.user_id,
            'period_days': days,
            'generated_at': datetime.now().isoformat(),
            'usage_stats': {},
            'query_types': {},
            'peak_hours': []
        }
        
        # 读取轨迹数据
        traces = self.fs_storage.query_traces(
            self.user_id,
            start_date=(datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d'),
            end_date=datetime.now().strftime('%Y-%m-%d')
        )
        
        if not traces:
            return report
        
        # 使用统计
        report['usage_stats'] = {
            'total_queries': len(traces),
            'avg_queries_per_day': len(traces) / days if days > 0 else 0,
            'unique_days': len(set(t.get('timestamp', '')[:10] for t in traces))
        }
        
        # 查询类型分布
        query_types = {}
        for trace in traces:
            qtype = trace.get('scheduler_decision', {}).get('query_type', 'unknown')
            query_types[qtype] = query_types.get(qtype, 0) + 1
        
        report['query_types'] = query_types
        
        # 高峰时段分析
        hour_counts = {}
        for trace in traces:
            timestamp = trace.get('timestamp', '')
            if len(timestamp) >= 13:  # YYYY-MM-DDTHH
                hour = int(timestamp[11:13])
                hour_counts[hour] = hour_counts.get(hour, 0) + 1
        
        # 找出高峰时段（前 3）
        sorted_hours = sorted(hour_counts.items(), key=lambda x: x[1], reverse=True)[:3]
        report['peak_hours'] = [{'hour': h, 'count': c} for h, c in sorted_hours]
        
        return report
    
    def optimization_suggestions(self, performance_report: Dict, usage_report: Dict) -> Dict:
        """
        优化建议
        
        Args:
            performance_report: 性能报告
            usage_report: 使用统计报告
        
        Returns:
            优化建议
        """
        suggestions = {
            'user_id': self.user_id,
            'generated_at': datetime.now().isoformat(),
            'suggestions': [],
            'priority_actions': []
        }
        
        # 基于性能的建议
        avg_latency = performance_report.get('metrics', {}).get('avg_latency_ms', 0)
        
        if avg_latency > 2000:
            suggestions['suggestions'].append({
                'type': 'performance',
                'priority': 'high',
                'issue': f'平均延迟过高 ({avg_latency:.0f}ms)',
                'suggestion': '启用缓存或优化生成阶段',
                'expected_improvement': '30-50%'
            })
            suggestions['priority_actions'].append('optimize_performance')
        
        p95_latency = performance_report.get('metrics', {}).get('p95_latency_ms', 0)
        if p95_latency > 3000:
            suggestions['suggestions'].append({
                'type': 'performance',
                'priority': 'medium',
                'issue': f'P95 延迟过高 ({p95_latency:.0f}ms)',
                'suggestion': '优化检索算法或增加索引',
                'expected_improvement': '20-40%'
            })
        
        # 基于使用统计的建议
        query_types = usage_report.get('query_types', {})
        total_queries = usage_report.get('usage_stats', {}).get('total_queries', 0)
        
        if total_queries > 100:
            # 高频用户
            if query_types.get('knowledge', 0) > total_queries * 0.5:
                suggestions['suggestions'].append({
                    'type': 'optimization',
                    'priority': 'medium',
                    'issue': '知识类查询占比高',
                    'suggestion': '优化 Karpathy 检索或启用向量索引',
                    'expected_improvement': '15-30%'
                })
        
        # 高峰时段建议
        peak_hours = usage_report.get('peak_hours', [])
        if peak_hours:
            suggestions['suggestions'].append({
                'type': 'capacity',
                'priority': 'low',
                'issue': f'高峰时段：{", ".join([str(p["hour"]) + "点" for p in peak_hours])}',
                'suggestion': '在高峰时段前预热缓存',
                'expected_improvement': '10-20%'
            })
        
        return suggestions
    
    def generate_full_report(self, days: int = 7) -> Dict:
        """
        生成完整报告
        
        Args:
            days: 报告天数
        
        Returns:
            完整报告
        """
        # 生成性能报告
        performance_report = self.performance_monitoring(days)
        
        # 生成使用统计
        usage_report = self.usage_analytics(days)
        
        # 生成优化建议
        suggestions_report = self.optimization_suggestions(performance_report, usage_report)
        
        # 保存报告
        report_file = os.path.join(self.base_dir, f"dashboard_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump({
                'performance': performance_report,
                'usage': usage_report,
                'suggestions': suggestions_report
            }, f, ensure_ascii=False, indent=2)
        
        return {
            'performance': performance_report,
            'usage': usage_report,
            'suggestions': suggestions_report,
            'report_file': report_file
        }


# 单例模式
_dashboards = {}

def get_dashboard(user_id: str) -> Dashboard:
    """获取仪表盘实例"""
    global _dashboards
    if user_id not in _dashboards:
        _dashboards[user_id] = Dashboard(user_id)
    return _dashboards[user_id]


if __name__ == "__main__":
    # 测试
    print("=" * 60)
    print("可视化仪表盘测试")
    print("=" * 60)
    
    dashboard = get_dashboard("test_user_1")
    
    # 1. 性能监控
    print("\n1️⃣ 性能监控...")
    perf_report = dashboard.performance_monitoring(days=1)
    print(f"  总查询数：{perf_report['metrics'].get('total_queries', 0)}")
    print(f"  平均延迟：{perf_report['metrics'].get('avg_latency_ms', 0):.1f}ms")
    print(f"  警报：{len(perf_report['alerts'])} 个")
    
    # 2. 使用统计
    print("\n2️⃣ 使用统计...")
    usage_report = dashboard.usage_analytics(days=1)
    print(f"  总查询数：{usage_report['usage_stats'].get('total_queries', 0)}")
    print(f"  查询类型：{usage_report['query_types']}")
    print(f"  高峰时段：{usage_report['peak_hours']}")
    
    # 3. 优化建议
    print("\n3️⃣ 优化建议...")
    suggestions = dashboard.optimization_suggestions(perf_report, usage_report)
    print(f"  建议数：{len(suggestions['suggestions'])}")
    for sug in suggestions['suggestions'][:3]:
        print(f"    - [{sug['priority']}] {sug['issue']}")
    
    # 4. 完整报告
    print("\n4️⃣ 生成完整报告...")
    full_report = dashboard.generate_full_report(days=1)
    print(f"  报告文件：{full_report['report_file']}")
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)
