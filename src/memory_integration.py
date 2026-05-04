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
记忆集成模块
自动在对话中加载和保存用户级长期记忆
"""

import json
import os
from typing import List, Dict, Optional
from datetime import datetime

# 导入记忆模块
import sys
sys.path.insert(0, os.path.dirname(__file__))
from user_memory import get_memory
from priority_scheduler import get_scheduler, QueryType  # Phase 2 新增

# 当前用户信息(由 OpenClaw 注入)
CURRENT_USER_ID = None
CURRENT_CHAT_ID = None

def set_current_user(user_id: str, chat_id: str = None):
    """设置当前用户上下文"""
    global CURRENT_USER_ID, CURRENT_CHAT_ID
    CURRENT_USER_ID = user_id
    CURRENT_CHAT_ID = chat_id

def get_memory_context(user_id: str = None, query: str = None, context: str = "") -> str:
    """
    获取用户记忆的上下文字符串(Phase 2 增强版)
    用于注入到 system prompt 中

    Args:
        user_id: 用户 ID
        query: 当前查询(可选,用于智能调度)
        context: 对话上下文

    Returns:
        记忆上下文字符串
    """
    user_id = user_id or CURRENT_USER_ID
    if not user_id:
        return ""

    memory = get_memory()

    # Phase 2 新增:智能调度
    category_filter = None
    if query and context:
        try:
            scheduler = get_scheduler()
            decision = scheduler.process_query(query, context)
            category_filter = decision.get('memory_category_filter')

            # 记录调度决策(用于调试)
            print(f"[调度] 查询类型:{decision['query_type']}, 记忆过滤:{category_filter}")
        except Exception as e:
            print(f"[调度] 决策失败:{e}")

    # 获取用户画像
    profile = memory.get_profile(user_id)
    prefs = profile.get('preferences', {})
    attrs = profile.get('attributes', {})

    # 获取最近记忆(最近 48 小时,最多 20 条)
    # Phase 2 增强:支持分类过滤
    recent_memories = memory.get_memories(
        user_id,
        hours=48,
        limit=20,
        category=category_filter  # 智能过滤
    )

    context_parts = []

    # 用户画像信息
    if prefs or attrs:
        context_parts.append("【用户画像】")
        if prefs.get('name'):
            context_parts.append(f"- 称呼:{prefs['name']}")
        if prefs.get('timezone'):
            context_parts.append(f"- 时区:{prefs['timezone']}")
        for k, v in prefs.items():
            if k not in ['name', 'timezone']:
                context_parts.append(f"- {k}:{v}")
        for k, v in attrs.items():
            context_parts.append(f"- {k}:{v}")
        context_parts.append("")

    # 近期对话记忆
    if recent_memories:
        context_parts.append("【近期对话记忆(最近48小时)】")

        # 按 session 分组
        current_session = None
        for mem in recent_memories:
            if mem['session_key'] != current_session:
                current_session = mem['session_key']
                context_parts.append(f"\n会话: ...{current_session[-12:] if current_session else 'unknown'}")

            role_icon = "👤" if mem['role'] == 'user' else "🤖"
            # 截断过长内容
            content = mem['content']
            if len(content) > 150:
                content = content[:150] + "..."
            context_parts.append(f"{role_icon} {content}")
        context_parts.append("")

    # 重要提示
    if category_filter:
        context_parts.append(f'【记忆提示】已根据问题类型({category_filter})智能加载相关记忆。请自然地利用这些信息。')
    else:
        context_parts.append('【记忆提示】以上是你的长期记忆中的用户画像和近期对话摘要。请自然地利用这些信息,但不要显式提及"记忆"或"记录"等词。')

    return "\n".join(context_parts)

def save_interaction(user_message: str, assistant_response: str,
                     user_id: str = None, session_key: str = None):
    """
    保存用户与助手的交互到长期记忆
    """
    user_id = user_id or CURRENT_USER_ID
    if not user_id:
        return False

    memory = get_memory()

    # 保存用户消息
    memory.add_memory(
        user_id=user_id,
        role='user',
        content=user_message,
        session_key=session_key or CURRENT_CHAT_ID
    )

    # 保存助手回复
    memory.add_memory(
        user_id=user_id,
        role='assistant',
        content=assistant_response,
        session_key=session_key or CURRENT_CHAT_ID
    )

    return True

def extract_and_update_profile(user_message: str, assistant_response: str,
                               user_id: str = None):
    """
    从对话中提取用户画像信息
    简单的规则提取,后续可升级为 LLM 提取
    """
    user_id = user_id or CURRENT_USER_ID
    if not user_id:
        return

    memory = get_memory()
    profile = memory.get_profile(user_id)
    prefs = profile.get('preferences', {})
    attrs = profile.get('attributes', {})

    # 简单的关键词匹配提取(基础版)
    text = user_message.lower()

    # 提取称呼
    if '叫我' in user_message or '你可以叫我' in user_message:
        import re
        match = re.search(r'(?:叫我|你可以叫我)\s*([\w\u4e00-\u9fa5]+)', user_message)
        if match:
            prefs['name'] = match.group(1).strip()

    # 提取偏好(基础规则)
    if '喜欢' in user_message:
        import re
        matches = re.findall(r'喜欢\s*([\w\u4e00-\u9fa5]+)', user_message)
        if matches:
            current_likes = prefs.get('likes', [])
            current_likes.extend(matches)
            prefs['likes'] = list(set(current_likes))[:10]  # 最多10个

    # 提取角色/职位
    if '我是' in user_message and ('经理' in user_message or '总监' in user_message or '工程师' in user_message):
        import re
        match = re.search(r'我是\s*([\w\u4e00-\u9fa5]*(?:经理|总监|工程师|主管))', user_message)
        if match:
            attrs['role'] = match.group(1).strip()

    # 更新画像(如果有变化)
    if prefs != profile.get('preferences', {}) or attrs != profile.get('attributes', {}):
        memory.update_profile(user_id, preferences=prefs, attributes=attrs)

def get_user_stats(user_id: str = None) -> Dict:
    """获取用户记忆统计信息"""
    user_id = user_id or CURRENT_USER_ID
    if not user_id:
        return {}

    memory = get_memory()
    all_memories = memory.get_memories(user_id, limit=10000)
    profile = memory.get_profile(user_id)

    return {
        'total_memories': len(all_memories),
        'user_messages': len([m for m in all_memories if m['role'] == 'user']),
        'assistant_messages': len([m for m in all_memories if m['role'] == 'assistant']),
        'profile': profile,
        'storage_path': memory.db_path
    }

def clear_user_memory(user_id: str = None, confirm: bool = False):
    """清理用户记忆(需要确认)"""
    if not confirm:
        return False, "请设置 confirm=True 以确认删除"

    user_id = user_id or CURRENT_USER_ID
    if not user_id:
        return False, "未指定用户"

    memory = get_memory()
    success = memory.clear_memories(user_id)

    if success:
        return True, f"用户 {user_id} 的所有记忆已清除"
    else:
        return False, "清除失败"


# 便捷函数：用于 AGENTS.md 等文件的集成
def on_conversation_start(user_id: str, chat_id: str = None, query: str = None) -> str:
    """
    对话开始时调用，返回记忆上下文（Phase 2 增强版）
    应在系统提示词中使用
    
    Args:
        user_id: 用户 ID
        chat_id: 会话 ID
        query: 当前查询（可选，用于智能调度）
    
    Returns:
        记忆上下文字符串
    """
    set_current_user(user_id, chat_id)
    
    # Phase 2 增强：传入 query 用于智能调度
    context = get_memory_context(user_id, query=query, context="")

    if context:
        return f"\n\n=== 长期记忆 ===\n{context}\n=== 记忆结束 ===\n"
    return ""

def on_conversation_end(user_id: str, session_messages: List[Dict]):
    """
    对话结束时调用,保存对话历史
    session_messages: [{'role': 'user'|'assistant', 'content': '...'}, ...]
    """
    if not user_id:
        return

    memory = get_memory()

    # 只保存最近一轮对话(避免重复)
    if len(session_messages) >= 2:
        # 找到最后一对用户-助手消息
        for i in range(len(session_messages) - 1, 0, -1):
            if (session_messages[i]['role'] == 'assistant' and
                session_messages[i-1]['role'] == 'user'):

                user_msg = session_messages[i-1]['content']
                assistant_msg = session_messages[i]['content']

                # 保存到记忆
                save_interaction(user_msg, assistant_msg, user_id)

                # 尝试提取画像
                extract_and_update_profile(user_msg, assistant_msg, user_id)
                break


if __name__ == "__main__":
    # 测试代码
    print("=== 记忆集成模块测试 ===\n")

    test_user = "ou_test_user_123"
    test_chat = "chat_456"

    # 模拟对话开始
    print("1. 对话开始 - 加载记忆上下文:")
    context = on_conversation_start(test_user, test_chat)
    if context:
        print(context)
    else:
        print("(无历史记忆)\n")

    # 模拟对话
    print("2. 模拟对话:")
    messages = [
        {"role": "user", "content": "你好,我是<USER_NAME>,你可以叫我 <USER_NAME>"},
        {"role": "assistant", "content": "你好 <USER_NAME>!很高兴认识你,我会记住你的称呼的。"},
        {"role": "user", "content": "我在上海工作,是一名项目经理"},
        {"role": "assistant", "content": "了解,<USER_NAME> 你在上海做项目经理,有什么我可以帮你的吗?"}
    ]

    for msg in messages:
        icon = "👤" if msg['role'] == 'user' else "🤖"
        print(f"{icon} {msg['content']}")

    # 对话结束,保存记忆
    print("\n3. 对话结束 - 保存记忆:")
    on_conversation_end(test_user, messages)
    print("✅ 记忆已保存")

    # 查看统计
    print("\n4. 用户记忆统计:")
    stats = get_user_stats(test_user)
    print(f"   总记忆数: {stats['total_memories']}")
    print(f"   用户消息: {stats['user_messages']}")
    print(f"   助手回复: {stats['assistant_messages']}")
    print(f"   用户画像: {stats['profile']}")

    # 新对话,加载记忆
    print("\n5. 新对话 - 加载记忆上下文:")
    context2 = on_conversation_start(test_user, "chat_new_789")
    print(context2)

    # 清理测试数据
    print("\n6. 清理测试数据:")
    success, msg = clear_user_memory(test_user, confirm=True)
    print(msg)

    print("\n=== 测试完成 ===")
