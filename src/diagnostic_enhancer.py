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
诊断信号增强器 - Nexus Mind v2.0.0

功能:
- 分析查询复杂度
- 计算检索相关性
- 评估答案质量
- 生成优化建议
- 生成详细诊断报告

基于 MetaHarness 启发：诊断信号增强 400-10000 倍

作者：Captain
日期：2026-04-20
"""

import re
import math
from typing import Dict, List, Optional, Any
from datetime import datetime


class DiagnosticEnhancer:
    """诊断信号增强器"""
    
    def __init__(self):
        # 复杂度权重
        self.complexity_weights = {
            'length': 0.3,
            'entities': 0.2,
            'questions': 0.2,
            'technical_terms': 0.3
        }
        
        # 质量评估权重
        self.quality_weights = {
            'relevance': 0.4,
            'confidence': 0.3,
            'completeness': 0.3
        }
    
    def analyze_query_complexity(self, query: str) -> Dict:
        """
        分析查询复杂度
        
        Args:
            query: 用户查询
        
        Returns:
            复杂度分析结果
        """
        # 1. 长度分析
        length_score = min(len(query) / 100.0, 1.0)
        
        # 2. 实体识别
        entities = self._extract_entities(query)
        entity_score = min(len(entities) / 5.0, 1.0)
        
        # 3. 问题数量
        questions = len(re.findall(r'[？?]', query))
        question_score = min(questions / 3.0, 1.0)
        
        # 4. 技术术语
        technical_terms = self._extract_technical_terms(query)
        technical_score = min(len(technical_terms) / 5.0, 1.0)
        
        # 计算总分
        complexity_score = (
            self.complexity_weights['length'] * length_score +
            self.complexity_weights['entities'] * entity_score +
            self.complexity_weights['questions'] * question_score +
            self.complexity_weights['technical_terms'] * technical_score
        )
        
        return {
            'complexity_score': complexity_score,
            'complexity_level': self._get_complexity_level(complexity_score),
            'length_score': length_score,
            'entity_score': entity_score,
            'question_score': question_score,
            'technical_score': technical_score,
            'entities': entities,
            'technical_terms': technical_terms,
            'question_count': questions
        }
    
    def calculate_relevance(self, query: str, results: List[Dict]) -> Dict:
        """
        计算检索结果相关性
        
        Args:
            query: 用户查询
            results: 检索结果列表
        
        Returns:
            相关性分析结果
        """
        if not results:
            return {
                'avg_relevance': 0.0,
                'max_relevance': 0.0,
                'result_count': 0,
                'relevance_distribution': {}
            }
        
        relevances = []
        for result in results:
            relevance = self._calculate_single_relevance(query, result)
            relevances.append(relevance)
        
        # 统计
        avg_relevance = sum(relevances) / len(relevances) if relevances else 0.0
        max_relevance = max(relevances) if relevances else 0.0
        
        # 分布
        distribution = {
            'high': len([r for r in relevances if r >= 0.8]),
            'medium': len([r for r in relevances if 0.5 <= r < 0.8]),
            'low': len([r for r in relevances if r < 0.5])
        }
        
        return {
            'avg_relevance': avg_relevance,
            'max_relevance': max_relevance,
            'result_count': len(results),
            'relevance_distribution': distribution,
            'relevances': relevances
        }
    
    def estimate_answer_quality(self, query: str, answer: str, 
                               context: Dict = None) -> Dict:
        """
        评估答案质量
        
        Args:
            query: 用户查询
            answer: 生成的答案
            context: 上下文信息（可选）
        
        Returns:
            质量评估结果
        """
        # 1. 相关性
        relevance_score = self._estimate_relevance(query, answer)
        
        # 2. 置信度（从上下文获取）
        confidence_score = 0.5
        if context:
            confidence_score = context.get('karpathy_confidence', 0.5)
        
        # 3. 完整性
        completeness_score = self._estimate_completeness(query, answer)
        
        # 计算总分
        quality_score = (
            self.quality_weights['relevance'] * relevance_score +
            self.quality_weights['confidence'] * confidence_score +
            self.quality_weights['completeness'] * completeness_score
        )
        
        return {
            'quality_score': quality_score,
            'quality_level': self._get_quality_level(quality_score),
            'relevance_score': relevance_score,
            'confidence_score': confidence_score,
            'completeness_score': completeness_score,
            'answer_length': len(answer),
            'answer_sentences': self._count_sentences(answer)
        }
    
    def generate_suggestions(self, execution_trace: Any) -> List[Dict]:
        """
        生成优化建议
        
        Args:
            execution_trace: 执行轨迹对象
        
        Returns:
            优化建议列表
        """
        suggestions = []
        
        # 1. 性能分析
        perf = execution_trace.performance_metrics
        total_latency = perf.get('total_latency_ms', 0)
        
        if total_latency > 2000:
            suggestions.append({
                'type': 'performance',
                'severity': 'high',
                'issue': f'总延迟过高 ({total_latency:.0f}ms)',
                'suggestion': '考虑优化生成阶段或启用缓存',
                'impact': '可提升响应速度 30-50%'
            })
        
        # 2. 调度器分析
        scheduler_latency = perf.get('scheduler_latency_ms', 0)
        if scheduler_latency > 10:
            suggestions.append({
                'type': 'scheduler',
                'severity': 'medium',
                'issue': f'调度器延迟过高 ({scheduler_latency:.1f}ms)',
                'suggestion': '优化分类算法或减少规则数量',
                'impact': '可提升调度速度 50-80%'
            })
        
        # 3. 记忆检索分析
        memory_latency = perf.get('memory_latency_ms', 0)
        if memory_latency > 100:
            suggestions.append({
                'type': 'memory',
                'severity': 'medium',
                'issue': f'记忆检索延迟过高 ({memory_latency:.1f}ms)',
                'suggestion': '启用向量索引或增加缓存',
                'impact': '可提升检索速度 40-60%'
            })
        
        # 4. Karpathy 分析
        karpathy_results = execution_trace.karpathy_results
        if karpathy_results:
            confidence = karpathy_results.get('confidence', 0)
            if confidence < 0.6:
                suggestions.append({
                    'type': 'knowledge',
                    'severity': 'low',
                    'issue': f'Karpathy 置信度低 ({confidence:.2f})',
                    'suggestion': '补充相关知识库内容',
                    'impact': '可提升答案准确性 20-40%'
                })
        
        # 5. 质量分析
        if execution_trace.generation_result:
            quality = self.estimate_answer_quality(
                execution_trace.query,
                execution_trace.generation_result.get('answer', '')
            )
            if quality['quality_score'] < 0.6:
                suggestions.append({
                    'type': 'quality',
                    'severity': 'high',
                    'issue': f'答案质量低 ({quality["quality_score"]:.2f})',
                    'suggestion': '优化提示词或增加上下文',
                    'impact': '可提升答案质量 30-50%'
                })
        
        return suggestions
    
    def generate_diagnostic_report(self, execution_trace: Any) -> Dict:
        """
        生成完整诊断报告
        
        Args:
            execution_trace: 执行轨迹对象
        
        Returns:
            诊断报告
        """
        # 1. 查询分析
        query_analysis = self.analyze_query_complexity(execution_trace.query)
        
        # 2. 性能分析
        performance_breakdown = {
            'scheduler_latency_ms': execution_trace.performance_metrics.get('scheduler_latency_ms', 0),
            'memory_latency_ms': execution_trace.performance_metrics.get('memory_latency_ms', 0),
            'karpathy_latency_ms': execution_trace.performance_metrics.get('karpathy_latency_ms', 0),
            'generation_latency_ms': execution_trace.performance_metrics.get('generation_latency_ms', 0),
            'total_latency_ms': execution_trace.performance_metrics.get('total_latency_ms', 0)
        }
        
        # 3. 质量评估
        quality_metrics = {}
        if execution_trace.generation_result:
            quality_metrics = self.estimate_answer_quality(
                execution_trace.query,
                execution_trace.generation_result.get('answer', '')
            )
        
        # 4. 相关性分析
        relevance_analysis = {}
        if execution_trace.memory_results:
            relevance_analysis = self.calculate_relevance(
                execution_trace.query,
                execution_trace.memory_results
            )
        
        # 5. 优化建议
        suggestions = self.generate_suggestions(execution_trace)
        
        # 生成报告
        report = {
            'trace_id': execution_trace.trace_id,
            'timestamp': execution_trace.timestamp.isoformat(),
            'query_analysis': query_analysis,
            'performance_breakdown': performance_breakdown,
            'quality_metrics': quality_metrics,
            'relevance_analysis': relevance_analysis,
            'optimization_suggestions': suggestions,
            'summary': self._generate_summary(query_analysis, performance_breakdown, quality_metrics, suggestions)
        }
        
        return report
    
    def _extract_entities(self, query: str) -> List[str]:
        """提取实体（简单实现）"""
        # 这里可以用 NER 模型，暂时用简单规则
        entities = []
        
        # 提取英文单词
        entities.extend(re.findall(r'\b[A-Za-z]+\b', query))
        
        # 提取中文名词（简单规则）
        entities.extend(re.findall(r'[\u4e00-\u9fa5]{2,4}', query))
        
        return list(set(entities))[:10]
    
    def _extract_technical_terms(self, query: str) -> List[str]:
        """提取技术术语"""
        technical_terms = [
            'AI', 'AI', 'transformer', '神经网络', '深度学习',
            'memory', '检索', 'semantic', 'vector', 'embedding'
        ]
        
        found = []
        query_lower = query.lower()
        for term in technical_terms:
            if term.lower() in query_lower:
                found.append(term)
        
        return found
    
    def _get_complexity_level(self, score: float) -> str:
        """获取复杂度等级"""
        if score >= 0.8:
            return 'very_high'
        elif score >= 0.6:
            return 'high'
        elif score >= 0.4:
            return 'medium'
        elif score >= 0.2:
            return 'low'
        else:
            return 'very_low'
    
    def _calculate_single_relevance(self, query: str, result: Dict) -> float:
        """计算单个结果的相关性"""
        # 简单实现：基于关键词匹配
        query_words = set(query.lower().split())
        content = result.get('content', '').lower()
        
        matches = sum(1 for word in query_words if word in content)
        return matches / len(query_words) if query_words else 0.0
    
    def _estimate_relevance(self, query: str, answer: str) -> float:
        """评估答案相关性"""
        # 简单实现：检查查询词是否在答案中
        query_words = set(query.lower().split())
        answer_lower = answer.lower()
        
        matches = sum(1 for word in query_words if word in answer_lower)
        return matches / len(query_words) if query_words else 0.0
    
    def _estimate_completeness(self, query: str, answer: str) -> float:
        """评估答案完整性"""
        # 简单实现：基于答案长度和句子数
        sentences = self._count_sentences(answer)
        length = len(answer)
        
        # 期望：至少 2 句话，100 字
        sentence_score = min(sentences / 3.0, 1.0)
        length_score = min(length / 200.0, 1.0)
        
        return 0.5 * sentence_score + 0.5 * length_score
    
    def _count_sentences(self, text: str) -> int:
        """计算句子数"""
        return len(re.findall(r'[.!?。！？]', text))
    
    def _get_quality_level(self, score: float) -> str:
        """获取质量等级"""
        if score >= 0.9:
            return 'excellent'
        elif score >= 0.7:
            return 'good'
        elif score >= 0.5:
            return 'fair'
        elif score >= 0.3:
            return 'poor'
        else:
            return 'very_poor'
    
    def _generate_summary(self, query_analysis: Dict, performance: Dict, 
                         quality: Dict, suggestions: List[Dict]) -> str:
        """生成诊断摘要"""
        parts = []
        
        # 查询复杂度
        complexity = query_analysis.get('complexity_level', 'unknown')
        parts.append(f"查询复杂度：{complexity}")
        
        # 性能
        total_latency = performance.get('total_latency_ms', 0)
        if total_latency < 1000:
            parts.append(f"性能优秀 ({total_latency:.0f}ms)")
        elif total_latency < 2000:
            parts.append(f"性能良好 ({total_latency:.0f}ms)")
        else:
            parts.append(f"性能待优化 ({total_latency:.0f}ms)")
        
        # 质量
        if quality:
            quality_level = quality.get('quality_level', 'unknown')
            parts.append(f"答案质量：{quality_level}")
        
        # 建议
        if suggestions:
            parts.append(f"优化建议：{len(suggestions)} 条")
        
        return " | ".join(parts)


# 单例模式
_diagnostic_enhancer = None

def get_diagnostic_enhancer() -> DiagnosticEnhancer:
    """获取诊断增强器实例"""
    global _diagnostic_enhancer
    if _diagnostic_enhancer is None:
        _diagnostic_enhancer = DiagnosticEnhancer()
    return _diagnostic_enhancer


if __name__ == "__main__":
    # 测试
    print("=" * 60)
    print("诊断信号增强器测试")
    print("=" * 60)
    
    enhancer = get_diagnostic_enhancer()
    
    # 测试查询复杂度分析
    query = "什么是 Transformer 架构？请详细解释其工作原理和应用场景。"
    complexity = enhancer.analyze_query_complexity(query)
    print(f"\n📊 查询复杂度分析:")
    print(f"  复杂度等级：{complexity['complexity_level']}")
    print(f"  复杂度分数：{complexity['complexity_score']:.2f}")
    print(f"  实体数：{len(complexity['entities'])}")
    print(f"  技术术语：{complexity['technical_terms']}")
    
    # 测试答案质量评估
    answer = "Transformer 是一种基于自注意力机制的深度学习模型，广泛应用于自然语言处理任务。"
    quality = enhancer.estimate_answer_quality(query, answer)
    print(f"\n⭐ 答案质量评估:")
    print(f"  质量等级：{quality['quality_level']}")
    print(f"  质量分数：{quality['quality_score']:.2f}")
    print(f"  相关性：{quality['relevance_score']:.2f}")
    print(f"  完整性：{quality['completeness_score']:.2f}")
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)
