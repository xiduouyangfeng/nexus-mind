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
用户级长期记忆模块
方案：轻量级 SQLite 存储 + 敏感信息过滤
存储粒度：user_id 级别（跨 chat 共享记忆）
"""

import sqlite3
import json
import re
import hashlib
from datetime import datetime
from typing import List, Dict, Optional
import os

# 敏感信息过滤规则（更严格的匹配）
SENSITIVE_PATTERNS = [
    # 身份证号（18位，含X）
    (r'\d{17}[\dXx]', '[ID_CARD]'),
    # 手机号（1开头，11位）
    (r'1[3-9]\d{9}', '[PHONE]'),
    # 银行卡号（16-19位数字）
    (r'\d{16,19}', '[BANK_CARD]'),
    # 密码/密钥（含冒号或等号）
    (r'(?:password|pwd|secret|key|token|密码)\s*[:：=]\s*\S+', '[CREDENTIAL]'),
    # 邮箱
    (r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}', '[EMAIL]'),
]

# 文件路径
MEMORY_DB_PATH = os.path.expanduser("~/.openclaw/workspace/memory/user_memory.db")

# Phase 4: 向量索引导入
try:
    from vector_index import get_vector_index
    VECTOR_SEARCH_AVAILABLE = True
except ImportError:
    VECTOR_SEARCH_AVAILABLE = False
    print("⚠️  向量索引未可用，语义检索功能禁用")

# 记忆分类（新增 - Phase 1）
MEMORY_CATEGORIES = {
    "PERSONAL_PREF": "preference",      # 个人偏好（永久）
    "TASK_PROGRESS": "task",            # 任务进展（动态）
    "KNOWLEDGE_FACT": "knowledge",      # 知识事实（半永久，来自 Karpathy）
    "TEMP_CONTEXT": "context",          # 临时上下文（48 小时）
}

class UserMemory:
    """用户级长期记忆管理器"""
    
    def __init__(self):
        self.db_path = MEMORY_DB_PATH
        self._init_db()
    
    def _init_db(self):
        """初始化数据库"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 记忆表：按 user_id 存储，跨 chat 共享
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                session_key TEXT,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                timestamp REAL NOT NULL,
                summary TEXT,
                keywords TEXT,
                category TEXT DEFAULT 'context',
                source TEXT DEFAULT 'dialogue',
                metadata TEXT
            )
        ''')
        
        # 用户画像表：存储用户偏好、属性
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_profiles (
                user_id TEXT PRIMARY KEY,
                preferences TEXT,
                attributes TEXT,
                last_updated REAL
            )
        ''')
        
        # 创建索引
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_user_id ON user_memories(user_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_timestamp ON user_memories(timestamp)')
        
        conn.commit()
        conn.close()
    
    def _sanitize_content(self, content: str) -> str:
        """敏感信息脱敏处理"""
        if not content:
            return content
        
        sanitized = content
        for pattern, replacement in SENSITIVE_PATTERNS:
            sanitized = re.sub(pattern, replacement, sanitized, flags=re.IGNORECASE)
        
        return sanitized
    
    def _extract_keywords(self, content: str) -> List[str]:
        """简单关键词提取（可后续优化为 NLP 模型）"""
        # 目前简单提取 3-8 字符的词组
        words = re.findall(r'[\u4e00-\u9fa5]{2,8}|[a-zA-Z]{3,}', content)
        return list(set(words))[:10]  # 最多 10 个关键词
    
    def add_memory(self, user_id: str, role: str, content: str, 
                   session_key: str = None, summary: str = None,
                   category: str = "context", source: str = "dialogue",
                   metadata: Dict = None) -> bool:
        """
        添加记忆（增强版 - Phase 1）
        
        Args:
            user_id: 用户 ID
            role: user/assistant
            content: 记忆内容
            session_key: 会话 ID
            summary: 摘要
            category: 分类 (preference|task|knowledge|context)
            source: 来源 (dialogue|karpathy|auto_extract)
            metadata: 元数据（置信度、原始查询等）
        """
        try:
            # 敏感信息过滤
            safe_content = self._sanitize_content(content)
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            keywords = json.dumps(self._extract_keywords(safe_content), ensure_ascii=False)
            metadata_json = json.dumps(metadata, ensure_ascii=False) if metadata else None
            
            cursor.execute('''
                INSERT INTO user_memories (user_id, session_key, role, content, timestamp, summary, keywords, category, source, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                user_id,
                session_key,
                role,
                safe_content,
                datetime.now().timestamp(),
                summary,
                keywords,
                category,
                source,
                metadata_json
            ))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"[Memory Error] 添加记忆失败: {e}")
            return False
    
    def get_memories(self, user_id: str, limit: int = 100, 
                     hours: int = None, category: str = None) -> List[Dict]:
        """获取用户记忆（增强版 - Phase 1）"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # 构建查询条件
            conditions = ["user_id = ?"]
            params = [user_id]
            
            if hours:
                # 获取最近 N 小时的记忆
                from_time = datetime.now().timestamp() - (hours * 3600)
                conditions.append("timestamp > ?")
                params.append(from_time)
            
            if category:
                # 按分类筛选
                conditions.append("category = ?")
                params.append(category)
            
            query = f'''
                SELECT role, content, timestamp, session_key, category, source, metadata
                FROM user_memories
                WHERE {' AND '.join(conditions)}
                ORDER BY timestamp DESC
                LIMIT ?
            '''
            params.append(limit)
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            conn.close()
            
            # 转换为字典列表，按时间正序排列
            memories = []
            for row in reversed(rows):
                memories.append({
                    'role': row[0],
                    'content': row[1],
                    'timestamp': row[2],
                    'session_key': row[3],
                    'category': row[4],
                    'source': row[5],
                    'metadata': json.loads(row[6]) if row[6] else None
                })
            
            return memories
        except Exception as e:
            print(f"[Memory Error] 获取记忆失败: {e}")
            return []
    
    def get_memory_summary(self, user_id: str) -> str:
        """获取用户记忆摘要（用于 system prompt）"""
        memories = self.get_memories(user_id, limit=50)
        
        if not memories:
            return ""
        
        # 构建记忆摘要
        summary_lines = []
        for mem in memories:
            role = "User" if mem['role'] == 'user' else "Assistant"
            content = mem['content'][:200]  # 截断过长内容
            if len(mem['content']) > 200:
                content += "..."
            summary_lines.append(f"[{role}] {content}")
        
        return "\n".join(summary_lines)
    
    def search_memories(self, user_id: str, keyword: str, limit: int = 10) -> List[Dict]:
        """关键词搜索记忆"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT role, content, timestamp
                FROM user_memories
                WHERE user_id = ? AND (content LIKE ? OR keywords LIKE ?)
                ORDER BY timestamp DESC
                LIMIT ?
            ''', (user_id, f'%{keyword}%', f'%{keyword}%', limit))
            
            rows = cursor.fetchall()
            conn.close()
            
            return [{'role': r[0], 'content': r[1], 'timestamp': r[2]} for r in rows]
        except Exception as e:
            print(f"[Memory Error] 搜索记忆失败: {e}")
            return []
    
    
    def semantic_search(self, user_id: str, query: str, limit: int = 10,
                       category: str = None) -> List[Dict]:
        """
        语义搜索记忆 (Phase 4 新增)
        
        Args:
            user_id: 用户 ID
            query: 查询文本
            limit: 返回数量
            category: 分类过滤
        
        Returns:
            语义相关的记忆列表
        """
        if not VECTOR_SEARCH_AVAILABLE:
            print("[Memory] 向量检索不可用，降级到关键词搜索")
            return self.search_memories(user_id, query, limit)
        
        try:
            # 1. 获取向量索引器
            vector_index = get_vector_index()
            
            # 2. 语义检索
            results = vector_index.search(query, limit=limit * 2)
            
            if not results:
                return []
            
            # 3. 过滤用户 ID 和分类
            filtered_results = []
            for result in results:
                metadata = result.get('metadata', {})
                if metadata.get('user_id') == user_id:
                    if category is None or metadata.get('category') == category:
                        filtered_results.append({
                            'role': 'assistant',
                            'content': result['text'],
                            'timestamp': metadata.get('timestamp', 0),
                            'semantic_score': result['score'],
                            'category': metadata.get('category'),
                            'source': metadata.get('source', 'vector_search')
                        })
            
            # 4. 按分数排序并返回
            filtered_results.sort(key=lambda x: x['semantic_score'], reverse=True)
            return filtered_results[:limit]
            
        except Exception as e:
            print(f"[Memory Error] 语义搜索失败：{e}")
            return self.search_memories(user_id, query, limit)
    
    def hybrid_search(self, user_id: str, query: str, limit: int = 10,
                     category: str = None) -> List[Dict]:
        """
        混合搜索 (关键词 + 语义) (Phase 4 新增)
        
        Args:
            user_id: 用户 ID
            query: 查询文本
            limit: 返回数量
            category: 分类过滤
        
        Returns:
            融合后的记忆列表
        """
        # 1. 关键词搜索
        keyword_results = self.search_memories(user_id, query, limit=limit)
        
        # 2. 语义搜索
        semantic_results = self.semantic_search(user_id, query, limit=limit, category=category)
        
        # 3. 简单融合（去重 + 排序）
        seen_contents = set()
        fused_results = []
        
        # 先加语义结果（权重高）
        for result in semantic_results:
            if result['content'] not in seen_contents:
                seen_contents.add(result['content'])
                result['search_type'] = 'semantic'
                fused_results.append(result)
        
        # 再加关键词结果
        for result in keyword_results:
            if result['content'] not in seen_contents:
                seen_contents.add(result['content'])
                result['search_type'] = 'keyword'
                fused_results.append(result)
        
        return fused_results[:limit]

    def update_profile(self, user_id: str, preferences: Dict = None, 
                       attributes: Dict = None):
        """更新用户画像"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # 获取现有画像
            cursor.execute('SELECT preferences, attributes FROM user_profiles WHERE user_id = ?', (user_id,))
            row = cursor.fetchone()
            
            if row:
                existing_prefs = json.loads(row[0] or '{}')
                existing_attrs = json.loads(row[1] or '{}')
            else:
                existing_prefs = {}
                existing_attrs = {}
            
            # 合并新数据
            if preferences:
                existing_prefs.update(preferences)
            if attributes:
                existing_attrs.update(attributes)
            
            # 敏感信息过滤
            safe_prefs = {k: self._sanitize_content(str(v)) for k, v in existing_prefs.items()}
            safe_attrs = {k: self._sanitize_content(str(v)) for k, v in existing_attrs.items()}
            
            cursor.execute('''
                INSERT OR REPLACE INTO user_profiles (user_id, preferences, attributes, last_updated)
                VALUES (?, ?, ?, ?)
            ''', (
                user_id,
                json.dumps(safe_prefs, ensure_ascii=False),
                json.dumps(safe_attrs, ensure_ascii=False),
                datetime.now().timestamp()
            ))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"[Memory Error] 更新画像失败: {e}")
            return False

    def get_profile(self, user_id: str) -> Dict:
        """获取用户画像"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('SELECT preferences, attributes FROM user_profiles WHERE user_id = ?', (user_id,))
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return {
                    'preferences': json.loads(row[0] or '{}'),
                    'attributes': json.loads(row[1] or '{}')
                }
            return {'preferences': {}, 'attributes': {}}
        except Exception as e:
            print(f"[Memory Error] 获取画像失败: {e}")
            return {'preferences': {}, 'attributes': {}}
    
    def clear_memories(self, user_id: str, hours: int = None) -> bool:
        """清理记忆（用于测试或用户要求删除）"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            if hours:
                from_time = datetime.now().timestamp() - (hours * 3600)
                cursor.execute('DELETE FROM user_memories WHERE user_id = ? AND timestamp < ?', 
                             (user_id, from_time))
            else:
                cursor.execute('DELETE FROM user_memories WHERE user_id = ?', (user_id,))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"[Memory Error] 清理记忆失败: {e}")
            return False


# 单例模式
_memory_instance = None

def get_memory() -> UserMemory:
    """获取记忆管理器实例"""
    global _memory_instance
    if _memory_instance is None:
        _memory_instance = UserMemory()
    return _memory_instance


if __name__ == "__main__":
    # 测试代码
    mem = get_memory()
    test_user = "test_user_001"
    
    # 添加测试记忆
    mem.add_memory(test_user, "user", "我叫<USER_NAME>，你可以叫我 <USER_NAME>")
    mem.add_memory(test_user, "assistant", "好的 <USER_NAME>，我会记住的")
    
    # 获取记忆
    memories = mem.get_memories(test_user)
    print("记忆列表:")
    for m in memories:
        print(f"  [{m['role']}] {m['content']}")
    
    # 更新画像
    mem.update_profile(test_user, 
                       preferences={"name": "<USER_NAME>", "timezone": "GMT+8"},
                       attributes={"role": "manager"})
    
    profile = mem.get_profile(test_user)
    print(f"\n用户画像: {profile}")
    
    # 敏感信息测试
    mem.add_memory(test_user, "user", "我的手机号是13800138000，身份证是310101199001011234")
    safe_memories = mem.get_memories(test_user, limit=1)
    print(f"\n脱敏测试: {safe_memories[-1]['content']}")
    
    # 清理测试数据
    mem.clear_memories(test_user)
    print("\n测试数据已清理")
