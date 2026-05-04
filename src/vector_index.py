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
记忆检索系统 v1.0 - 关键词检索（离线可用，无需下载）

功能:
1. 自动扫描 memory/ 目录下的所有 .md 文件
2. 按段落切分（保留标题上下文）
3. 增量索引（只处理新增/修改的文件）
4. 关键词检索 + 元数据过滤
5. BM25 排序

核心原则:
- 离线可用：无需下载任何模型
- 快速：基于关键词匹配，毫秒级检索
- 增量：只处理变更文件，启动秒级
- 轻量：纯 Python 实现，无外部依赖

作者：<AGENT_NAME> 🛡️
日期：2026-04-22
"""

import os
import re
import json
import hashlib
import time
import math
from typing import List, Dict, Optional, Tuple
from datetime import datetime
from collections import Counter, defaultdict

try:
    import jieba
    JIEBA_AVAILABLE = True
except ImportError:
    JIEBA_AVAILABLE = False


# ============================================================
# 文本切分
# ============================================================

class TextChunker:
    """文本切分器：按标题/段落切分，保留上下文"""
    
    def __init__(self, max_chunk_size: int = 500, overlap: int = 100):
        self.max_chunk_size = max_chunk_size
        self.overlap = overlap
    
    def chunk_file(self, file_path: str, content: str) -> List[Dict]:
        """将文件内容切分为带上下文的段落"""
        chunks = []
        lines = content.split('\n')
        
        # 提取文件标题
        file_title = ""
        for line in lines:
            line = line.strip()
            if line.startswith('# '):
                file_title = line[2:].strip()
                break
        
        current_title = file_title
        current_chunk = []
        current_size = 0
        
        for line in lines:
            stripped = line.strip()
            
            if stripped.startswith('# ') and stripped != f'# {file_title}':
                if current_chunk:
                    chunk_text = '\n'.join(current_chunk).strip()
                    if chunk_text:
                        chunks.append({
                            'text': chunk_text,
                            'title': current_title,
                            'source': file_path,
                            'section': current_title,
                        })
                current_chunk = []
                current_size = 0
                current_title = stripped[2:].strip()
            
            line_len = len(stripped)
            if current_size + line_len > self.max_chunk_size and current_chunk:
                chunk_text = '\n'.join(current_chunk).strip()
                if chunk_text:
                    chunks.append({
                        'text': chunk_text,
                        'title': current_title,
                        'source': file_path,
                        'section': current_title,
                    })
                overlap_lines = current_chunk[-self.overlap:] if len(current_chunk) > self.overlap else current_chunk
                current_chunk = overlap_lines + [line]
                current_size = sum(len(l.strip()) for l in current_chunk)
            else:
                current_chunk.append(line)
                current_size += line_len
        
        if current_chunk:
            chunk_text = '\n'.join(current_chunk).strip()
            if chunk_text:
                chunks.append({
                    'text': chunk_text,
                    'title': current_title,
                    'source': file_path,
                    'section': current_title,
                })
        
        return chunks


# ============================================================
# 分词器
# ============================================================

class Tokenizer:
    """分词器：支持中文和英文"""
    
    # 停用词
    STOP_WORDS = {
        '的', '了', '在', '是', '我', '有', '和', '就', '不', '人', '都', '一',
        '一个', '上', '也', '很', '到', '说', '要', '去', '你', '会', '着',
        '没有', '看', '好', '自己', '这', '他', '她', '它', '们', '那', '哪',
        '什么', '怎么', '为什么', '如何', '可以', '这个', '那个', '被', '把',
        '给', '让', '因为', '所以', '如果', '虽然', '但是', '而且', '或者',
        'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
        'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could',
        'should', 'may', 'might', 'can', 'to', 'of', 'in', 'for', 'on', 'with',
        'at', 'by', 'from', 'as', 'into', 'through', 'during', 'before', 'after',
        'and', 'but', 'or', 'nor', 'not', 'so', 'yet', 'both', 'either', 'neither',
        'each', 'every', 'all', 'any', 'few', 'more', 'most', 'other', 'some',
        'such', 'no', 'only', 'own', 'same', 'than', 'too', 'very',
    }
    
    def tokenize(self, text: str) -> List[str]:
        """分词"""
        if JIEBA_AVAILABLE:
            words = jieba.lcut(text)
        else:
            # 简单分词：中文字符 + 英文单词
            words = re.findall(r'[\u4e00-\u9fff]|[a-zA-Z]+', text)
        
        # 过滤停用词和单字符
        return [w.lower() for w in words 
                if w.lower() not in self.STOP_WORDS and len(w.strip()) > 0]


# ============================================================
# BM25 检索
# ============================================================

class BM25Search:
    """BM25 检索引擎"""
    
    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1  # BM25 参数
        self.b = b    # BM25 参数
        
        # 索引数据
        self.documents: List[Dict] = []  # 文档列表
        self.doc_lengths: List[int] = []  # 文档长度
        self.avg_doc_length: float = 0  # 平均文档长度
        self.idf: Dict[str, float] = {}  # IDF 值
        self.tokenizer = Tokenizer()
    
    def build_index(self, documents: List[Dict]):
        """构建索引"""
        self.documents = documents
        self.doc_lengths = []
        
        # 计算文档频率
        doc_freq: Dict[str, int] = defaultdict(int)
        total_docs = len(documents)
        
        for doc in documents:
            tokens = self.tokenizer.tokenize(doc['text'])
            self.doc_lengths.append(len(tokens))
            
            # 去重后的词
            unique_tokens = set(tokens)
            for token in unique_tokens:
                doc_freq[token] += 1
        
        # 平均文档长度
        self.avg_doc_length = sum(self.doc_lengths) / max(total_docs, 1)
        
        # 计算 IDF
        self.idf = {}
        for token, df in doc_freq.items():
            # IDF = log((N - df + 0.5) / (df + 0.5))
            self.idf[token] = math.log((total_docs - df + 0.5) / (df + 0.5) + 1)
    
    def search(self, query: str, limit: int = 10) -> List[Dict]:
        """BM25 检索"""
        if not self.documents:
            return []
        
        query_tokens = self.tokenizer.tokenize(query)
        if not query_tokens:
            return []
        
        scores = []
        
        for doc_idx, doc in enumerate(self.documents):
            score = 0.0
            doc_tokens = self.tokenizer.tokenize(doc['text'])
            token_count = Counter(doc_tokens)
            doc_len = self.doc_lengths[doc_idx]
            
            for token in query_tokens:
                if token in token_count:
                    tf = token_count[token]
                    idf = self.idf.get(token, 0)
                    
                    # BM25 分数
                    numerator = tf * (self.k1 + 1)
                    denominator = tf + self.k1 * (
                        1 - self.b + self.b * doc_len / max(self.avg_doc_length, 1)
                    )
                    
                    score += idf * numerator / denominator
            
            scores.append((doc_idx, score))
        
        # 排序
        scores.sort(key=lambda x: x[1], reverse=True)
        
        # 返回结果
        results = []
        for doc_idx, score in scores[:limit]:
            if score > 0:
                doc = self.documents[doc_idx]
                results.append({
                    'id': doc.get('id', ''),
                    'text': doc['text'],
                    'score': round(score, 4),
                    'source': doc.get('source', ''),
                    'title': doc.get('title', ''),
                    'section': doc.get('section', ''),
                    'category': doc.get('category', ''),
                })
        
        return results


# ============================================================
# 文件扫描器
# ============================================================

class FileScanner:
    """文件扫描器：增量检测变更文件"""
    
    INDEX_META_FILE = "index_meta.json"
    
    def __init__(self, memory_dir: str, index_dir: str):
        self.memory_dir = memory_dir
        self.index_dir = index_dir
        self.meta_path = os.path.join(index_dir, self.INDEX_META_FILE)
        self.meta = self._load_meta()
    
    def _load_meta(self) -> Dict:
        if os.path.exists(self.meta_path):
            try:
                with open(self.meta_path, 'r') as f:
                    return json.load(f)
            except:
                return {}
        return {}
    
    def _save_meta(self):
        os.makedirs(os.path.dirname(self.meta_path), exist_ok=True)
        with open(self.meta_path, 'w') as f:
            json.dump(self.meta, f, indent=2, ensure_ascii=False)
    
    def scan(self) -> List[str]:
        """扫描 memory/ 目录，返回需要索引的文件列表"""
        need_index = []
        
        for root, dirs, files in os.walk(self.memory_dir):
            dirs[:] = [d for d in dirs if d not in ['__pycache__', 'vector_index', 'sessions', 'geopolitics']]
            
            for fname in files:
                if not fname.endswith('.md'):
                    continue
                
                fpath = os.path.join(root, fname)
                
                try:
                    mtime = os.path.getmtime(fpath)
                    file_size = os.path.getsize(fpath)
                except:
                    continue
                
                rel_path = os.path.relpath(fpath, self.memory_dir)
                old_meta = self.meta.get(rel_path, {})
                
                if (old_meta.get('mtime') != mtime or 
                    old_meta.get('size') != file_size):
                    need_index.append(fpath)
        
        return need_index
    
    def mark_indexed(self, file_path: str):
        rel_path = os.path.relpath(file_path, self.memory_dir)
        try:
            self.meta[rel_path] = {
                'mtime': os.path.getmtime(file_path),
                'size': os.path.getsize(file_path),
                'indexed_at': datetime.now().isoformat(),
            }
        except:
            pass
    
    def save(self):
        self._save_meta()
    
    def get_stats(self) -> Dict:
        return {
            'total_indexed': len(self.meta),
            'indexed_files': list(self.meta.keys()),
        }


# ============================================================
# 记忆检索器
# ============================================================

class MemorySearch:
    """记忆检索器 v1.0"""
    
    def __init__(self, 
                 index_dir: str = None,
                 memory_dir: str = None):
        self.index_dir = index_dir or os.path.expanduser(
            "~/.openclaw/workspace/memory/vector_index")
        self.memory_dir = memory_dir or os.path.expanduser(
            "~/.openclaw/workspace/memory")
        
        os.makedirs(self.index_dir, exist_ok=True)
        
        # 组件
        self.chunker = TextChunker(max_chunk_size=500, overlap=100)
        self.scanner = FileScanner(self.memory_dir, self.index_dir)
        self.bm25 = BM25Search()
        
        # 索引数据
        self.documents: List[Dict] = []
        self.indexed_files: set = set()
        
        # 加载已有索引
        self._load_index()
    
    def _load_index(self):
        """加载已有索引"""
        index_file = os.path.join(self.index_dir, "index.json")
        if os.path.exists(index_file):
            try:
                with open(index_file, 'r') as f:
                    data = json.load(f)
                    self.documents = data.get('documents', [])
                    self.indexed_files = set(data.get('indexed_files', []))
                    self.bm25.build_index(self.documents)
                    print(f"✅ 加载已有索引: {len(self.documents)} 段落")
            except Exception as e:
                print(f"⚠️  加载索引失败: {e}")
    
    def _save_index(self):
        """保存索引"""
        index_file = os.path.join(self.index_dir, "index.json")
        try:
            with open(index_file, 'w') as f:
                json.dump({
                    'documents': self.documents,
                    'indexed_files': list(self.indexed_files),
                    'updated_at': datetime.now().isoformat(),
                }, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"⚠️  保存索引失败: {e}")
    
    def _make_id(self, source: str, index: int) -> str:
        raw = f"{source}#{index}"
        return hashlib.md5(raw.encode()).hexdigest()[:16]
    
    def _classify(self, rel_path: str) -> str:
        """根据文件路径推断分类"""
        if 'important_' in rel_path:
            return 'important'
        if 'skill-notes' in rel_path:
            return 'skill'
        if 'long_term' in rel_path:
            return 'memory'
        if 'profile' in rel_path:
            return 'profile'
        if re.match(r'\d{4}-\d{2}-\d{2}', os.path.basename(rel_path)):
            return 'conversation'
        if rel_path in ['SOUL.md', 'USER.md', 'TOOLS.md', 'AGENTS.md', 
                        'IDENTITY.md', 'HEARTBEAT.md', 'BOOTSTRAP.md']:
            return 'config'
        return 'note'
    
    def index_file(self, file_path: str, rebuild_bm25: bool = True) -> int:
        """索引单个文件，返回段落数"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            print(f"  ⚠️  读取失败 {file_path}: {e}")
            return 0
        
        chunks = self.chunker.chunk_file(file_path, content)
        if not chunks:
            return 0
        
        # 删除旧记录
        rel_path = os.path.relpath(file_path, self.memory_dir)
        self.documents = [d for d in self.documents if d.get('source') != rel_path]
        
        # 添加新记录
        new_docs = []
        for i, chunk in enumerate(chunks):
            doc = {
                'id': self._make_id(file_path, i),
                'text': chunk['text'],
                'source': rel_path,
                'title': chunk.get('title', '')[:200],
                'section': chunk.get('section', '')[:200],
                'category': self._classify(rel_path),
            }
            new_docs.append(doc)
        
        self.documents.extend(new_docs)
        
        # 重建 BM25 索引（可选，默认重建）
        if rebuild_bm25:
            self.bm25.build_index(self.documents)
        
        return len(chunks)
    
    def index_all(self, force: bool = False) -> Dict:
        """索引所有记忆文件"""
        start = time.time()
        
        if force:
            print("🔄 全量重建索引...")
            self.documents = []
            self.scanner.meta = {}
        
        need_index = self.scanner.scan()
        
        if not need_index:
            print("✅ 索引已是最新，无需更新")
            return {'files_processed': 0, 'chunks_created': 0, 'time': time.time() - start}
        
        print(f"📂 发现 {len(need_index)} 个文件需要索引")
        
        total_chunks = 0
        errors = 0
        
        for fpath in need_index:
            try:
                n = self.index_file(fpath, rebuild_bm25=False)
                total_chunks += n
                rel = os.path.relpath(fpath, self.memory_dir)
                self.scanner.mark_indexed(fpath)
                print(f"  ✅ {rel} ({n} 段)")
            except Exception as e:
                errors += 1
                print(f"  ❌ {fpath}: {e}")
        
        # 所有文件索引完成后，重建一次 BM25 索引
        print("🔧 重建 BM25 索引...")
        self.bm25.build_index(self.documents)
        
        self.scanner.save()
        self._save_index()
        
        elapsed = time.time() - start
        print(f"\n✅ 索引完成: {len(need_index)} 文件, {total_chunks} 段落, {elapsed:.1f}s")
        
        return {
            'files_processed': len(need_index),
            'chunks_created': total_chunks,
            'errors': errors,
            'time': elapsed,
        }
    
    def search(self, query: str, limit: int = 10,
               category: str = None,
               min_score: float = 0.0) -> List[Dict]:
        """检索"""
        if not self.documents:
            return []
        
        results = self.bm25.search(query, limit=limit * 2)
        
        # 过滤
        if category:
            results = [r for r in results if r.get('category') == category]
        
        if min_score > 0:
            results = [r for r in results if r.get('score', 0) >= min_score]
        
        return results[:limit]
    
    def hybrid_search(self, query: str, limit: int = 10,
                      category: str = None) -> List[Dict]:
        """混合检索（当前版本与 search 相同）"""
        return self.search(query, limit=limit, category=category)
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        return {
            "available": True,
            "total_chunks": len(self.documents),
            "total_indexed_files": len(self.scanner.meta),
            "memory_dir": self.memory_dir,
        }


# ============================================================
# 单例
# ============================================================

_instance = None

def get_vector_index(**kwargs) -> MemorySearch:
    """获取记忆检索器单例"""
    global _instance
    if _instance is None:
        _instance = MemorySearch(**kwargs)
    return _instance


if __name__ == "__main__":
    print("=" * 60)
    print("记忆检索系统 v1.0 测试")
    print("=" * 60)
    
    vi = get_vector_index()
    
    print("\n📂 索引记忆文件...")
    stats = vi.index_all()
    print(f"   处理: {stats['files_processed']} 文件, {stats['chunks_created']} 段落")
    
    print("\n🔍 检索测试:")
    queries = ["项目进度", "Ollama 下载", "记忆系统"]
    
    for q in queries:
        results = vi.search(q, limit=3)
        print(f"\n  查询: {q}")
        print(f"  找到: {len(results)} 条")
        for i, r in enumerate(results[:2], 1):
            preview = r['text'][:80].replace('\n', ' ')
            print(f"    {i}. [{r['category']}] {r['source']} (score: {r['score']:.3f})")
            print(f"       {preview}...")
    
    print("\n📊 索引统计:")
    stats = vi.get_stats()
    for k, v in stats.items():
        print(f"  {k}: {v}")
    
    print("\n" + "=" * 60)
    print("测试完成 ✅")
    print("=" * 60)
