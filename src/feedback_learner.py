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
用户反馈学习 - Nexus Mind v2.0.0

功能:
1. 从用户反馈学习
2. 自动调整阈值
3. 个性化优化

作者：Captain
日期：2026-04-20
"""

import os
import json
from typing import Dict, List, Optional
from datetime import datetime

from fs_memory_storage import get_fs_storage


class FeedbackLearner:
    """用户反馈学习器"""
    
    def __init__(self, user_id: str):
        self.user_id = user_id
        self.fs_storage = get_fs_storage()
        
        # 学习历史
        self.learning_history = []
        
        # 用户偏好
        self.user_preferences = {
            'speed_preference': 0.5,  # 0=质量优先，1=速度优先
            'quality_threshold': 0.7,
            'response_length_preference': 'medium'
        }
    
    def learn_from_feedback(self, trace_id: str, feedback: Dict) -> Dict:
        """
        从用户反馈学习
        
        Args:
            trace_id: 轨迹 ID
            feedback: 反馈数据
        
        Returns:
            学习结果
        """
        result = {
            'trace_id': trace_id,
            'feedback_type': feedback.get('type', 'unknown'),
            'status': 'learning',
            'adjustments': []
        }
        
        # 1. 分析反馈
        if feedback.get('rating', 5) >= 4:
            # 正面反馈 - 强化当前路径
            adjustments = self._reinforce_successful_path(trace_id)
            result['adjustments'].extend(adjustments)
        else:
            # 负面反馈 - 分析并调整
            adjustments = self._analyze_and_adjust(trace_id, feedback)
            result['adjustments'].extend(adjustments)
        
        # 2. 保存反馈
        self._save_feedback(trace_id, feedback)
        
        # 3. 更新用户偏好
        self._update_preferences(feedback)
        
        result['status'] = 'completed'
        self.learning_history.append(result)
        
        return result
    
    def _reinforce_successful_path(self, trace_id: str) -> List[Dict]:
        """强化成功路径"""
        adjustments = []
        
        # 这里简化处理，实际应该分析轨迹并强化成功的路径
        adjustments.append({
            'type': 'reinforcement',
            'action': 'increase_confidence',
            'target': 'current_config',
            'magnitude': 0.1
        })
        
        return adjustments
    
    def _analyze_and_adjust(self, trace_id: str, feedback: Dict) -> List[Dict]:
        """分析并调整"""
        adjustments = []
        
        # 分析反馈原因
        if 'too_slow' in feedback.get('reasons', []):
            adjustments.append({
                'type': 'performance',
                'action': 'reduce_context_window',
                'target': 'memory_retrieval',
                'magnitude': 0.2
            })
        
        if 'inaccurate' in feedback.get('reasons', []):
            adjustments.append({
                'type': 'quality',
                'action': 'increase_karpathy_threshold',
                'target': 'knowledge_retrieval',
                'magnitude': 0.1
            })
        
        if 'incomplete' in feedback.get('reasons', []):
            adjustments.append({
                'type': 'quality',
                'action': 'increase_context_window',
                'target': 'generation',
                'magnitude': 0.2
            })
        
        return adjustments
    
    def _save_feedback(self, trace_id: str, feedback: Dict):
        """保存反馈"""
        self.fs_storage.save_user_feedback(
            trace_id,
            feedback,
            self.user_id
        )
    
    def _update_preferences(self, feedback: Dict):
        """更新用户偏好"""
        # 根据反馈调整偏好
        if feedback.get('rating', 5) < 3:
            # 用户不满意，调整阈值
            self.user_preferences['quality_threshold'] = min(
                self.user_preferences['quality_threshold'] + 0.05,
                0.9
            )
    
    def auto_tune_threshold(self, days: int = 7) -> Dict:
        """
        自动调整阈值
        
        Args:
            days: 分析天数
        
        Returns:
            调优结果
        """
        result = {
            'user_id': self.user_id,
            'analysis_period_days': days,
            'current_threshold': self.user_preferences['quality_threshold'],
            'suggested_threshold': self.user_preferences['quality_threshold'],
            'confidence': 0.5,
            'reasoning': []
        }
        
        # 读取历史反馈
        # 这里简化处理
        
        # 分析满意率
        satisfaction_rate = self._calculate_satisfaction_rate(days)
        
        if satisfaction_rate < 0.7:
            # 满意率低，提高阈值
            result['suggested_threshold'] = min(
                result['current_threshold'] + 0.1,
                0.9
            )
            result['confidence'] = 0.8
            result['reasoning'].append('满意率低于 70%，建议提高阈值')
        elif satisfaction_rate > 0.9:
            # 满意率高，可以降低阈值提高速度
            result['suggested_threshold'] = max(
                result['current_threshold'] - 0.05,
                0.5
            )
            result['confidence'] = 0.7
            result['reasoning'].append('满意率高于 90%，可以降低阈值提高速度')
        
        return result
    
    def _calculate_satisfaction_rate(self, days: int) -> float:
        """计算满意率"""
        # 这里简化处理，实际应该从文件系统读取反馈
        return 0.8  # 假设 80% 满意率
    
    def personalize_optimization(self) -> Dict:
        """
        个性化优化
        
        Returns:
            优化建议
        """
        optimizations = []
        
        # 根据用户偏好生成优化建议
        if self.user_preferences['speed_preference'] > 0.7:
            optimizations.append({
                'type': 'performance',
                'action': 'enable_aggressive_caching',
                'reason': '用户偏好速度'
            })
        
        if self.user_preferences['quality_threshold'] > 0.8:
            optimizations.append({
                'type': 'quality',
                'action': 'enable_strict_validation',
                'reason': '用户偏好质量'
            })
        
        return {
            'user_id': self.user_id,
            'preferences': self.user_preferences,
            'optimizations': optimizations
        }
    
    def get_learning_status(self) -> Dict:
        """获取学习状态"""
        return {
            'user_id': self.user_id,
            'total_feedback_learned': len(self.learning_history),
            'current_preferences': self.user_preferences,
            'last_learning': self.learning_history[-1] if self.learning_history else None
        }


# 单例模式
_feedback_learners = {}

def get_feedback_learner(user_id: str) -> FeedbackLearner:
    """获取反馈学习器实例"""
    global _feedback_learners
    if user_id not in _feedback_learners:
        _feedback_learners[user_id] = FeedbackLearner(user_id)
    return _feedback_learners[user_id]


if __name__ == "__main__":
    # 测试
    print("=" * 60)
    print("用户反馈学习测试")
    print("=" * 60)
    
    learner = get_feedback_learner("test_user_1")
    
    # 1. 从反馈学习
    print("\n1️⃣ 从反馈学习...")
    feedback_positive = {
        'rating': 5,
        'comment': '很好',
        'type': 'positive'
    }
    
    result = learner.learn_from_feedback("trace_001", feedback_positive)
    print(f"  状态：{result['status']}")
    print(f"  调整：{len(result['adjustments'])} 项")
    
    # 2. 自动调优阈值
    print("\n2️⃣ 自动调优阈值...")
    tuning_result = learner.auto_tune_threshold(days=7)
    print(f"  当前阈值：{tuning_result['current_threshold']:.2f}")
    print(f"  建议阈值：{tuning_result['suggested_threshold']:.2f}")
    print(f"  置信度：{tuning_result['confidence']:.2f}")
    print(f"  原因：{tuning_result['reasoning']}")
    
    # 3. 个性化优化
    print("\n3️⃣ 个性化优化...")
    optimization = learner.personalize_optimization()
    print(f"  用户偏好：{optimization['preferences']}")
    print(f"  优化建议：{len(optimization['optimizations'])} 条")
    
    # 4. 学习状态
    print("\n4️⃣ 学习状态:")
    status = learner.get_learning_status()
    print(f"  总反馈数：{status['total_feedback_learned']}")
    print(f"  当前偏好：{status['current_preferences']}")
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)
