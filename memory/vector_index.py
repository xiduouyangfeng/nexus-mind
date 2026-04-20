#!/usr/bin/env python3
"""
向量索引器 v1.0 (Phase 4)

功能:
1. 文本向量化 (Embedding)
2. 向量存储 (ChromaDB)
3. 语义检索 (相似度搜索)
4. 混合检索 (关键词 + 语义)

核心原则:
- 轻量级：ChromaDB (无需额外服务)
- 快速：HNSW 索引，毫秒级检索
- 准确：Sentence Transformers 中文语义

作者：队长 🛡️
日期：2026-04-20
"""

import os
import hashlib
import numpy as np
from typing import List, Dict, Optional, Tuple
from datetime import datetime

# 延迟导入，避免安装失败影响
try:
    import chromadb
    from chromadb.config import Settings
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False
    print("⚠️  ChromaDB 未安装，语义检索功能不可用")

try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False
    print("⚠️  Sentence Transformers 未安装，语义检索功能不可用")


class VectorIndex:
    """
    向量索引器
    
    功能:
    - 文本向量化
    - 向量存储
    - 语义检索
    - 混合检索
    """
    
    def __init__(self, collection_name: str = "memory_index", 
                 persist_directory: str = None,
                 model_name: str = "paraphrase-multilingual-MiniLM-L12-v2"):
        """
        初始化向量索引器
        
        Args:
            collection_name: 集合名称
            persist_directory: 持久化目录
            model_name: 语义嵌入模型
        """
        self.collection_name = collection_name
        self.persist_directory = persist_directory or os.path.expanduser("~/.openclaw/workspace/memory/vector_index")
        self.model_name = model_name
        
        # 确保目录存在
        os.makedirs(self.persist_directory, exist_ok=True)
        
        # 初始化 ChromaDB
        if CHROMADB_AVAILABLE:
            self.client = chromadb.PersistentClient(path=self.persist_directory)
            self.collection = self.client.get_or_create_collection(
                name=collection_name,
                metadata={"hnsw:space": "cosine"}  # 余弦相似度
            )
        else:
            self.client = None
            self.collection = None
        
        # 初始化嵌入模型
        self.model = None
        if SENTENCE_TRANSFORMERS_AVAILABLE:
            try:
                print(f"🧠 加载语义模型：{model_name}")
                self.model = SentenceTransformer(model_name)
                print("✅ 语义模型加载成功")
            except Exception as e:
                print(f"⚠️  语义模型加载失败：{e}")
                self.model = None
        
        # 缓存
        self._embedding_cache = {}
    
    def _get_embedding(self, text: str) -> np.ndarray:
        """
        获取文本向量
        
        Args:
            text: 输入文本
        
        Returns:
            向量 (numpy array)
        """
        # 检查缓存
        text_hash = hashlib.md5(text.encode()).hexdigest()
        if text_hash in self._embedding_cache:
            return self._embedding_cache[text_hash]
        
        # 计算向量
        if self.model:
            embedding = self.model.encode(text, convert_to_numpy=True)
        else:
            # 降级：使用随机向量 (仅用于测试)
            embedding = np.random.rand(384).astype(np.float32)
        
        # 缓存
        self._embedding_cache[text_hash] = embedding
        
        return embedding
    
    def add_texts(self, texts: List[str], ids: List[str] = None, 
                  metadatas: List[Dict] = None) -> bool:
        """
        添加文本到索引
        
        Args:
            texts: 文本列表
            ids: ID 列表 (可选，自动生成)
            metadatas: 元数据列表
        
        Returns:
            是否成功
        """
        if not self.collection:
            return False
        
        if not ids:
            ids = [f"doc_{i}_{hashlib.md5(t.encode()).hexdigest()[:8]}" 
                   for i, t in enumerate(texts)]
        
        # 批量计算向量
        embeddings = [self._get_embedding(text) for text in texts]
        
        # 添加到 ChromaDB
        self.collection.add(
            embeddings=[e.tolist() for e in embeddings],
            documents=texts,
            ids=ids,
            metadatas=metadatas
        )
        
        print(f"✅ 添加 {len(texts)} 条文本到向量索引")
        return True
    
    def search(self, query: str, limit: int = 10, 
               filter_metadata: Dict = None) -> List[Dict]:
        """
        语义检索
        
        Args:
            query: 查询文本
            limit: 返回数量
            filter_metadata: 元数据过滤
        
        Returns:
            检索结果列表
        """
        if not self.collection:
            return []
        
        # 计算查询向量
        query_embedding = self._get_embedding(query)
        
        # 检索
        results = self.collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=limit,
            where=filter_metadata
        )
        
        # 格式化结果
        formatted_results = []
        if results and results['ids'] and results['ids'][0]:
            for i, doc_id in enumerate(results['ids'][0]):
                formatted_results.append({
                    'id': doc_id,
                    'text': results['documents'][0][i] if results['documents'] else "",
                    'distance': results['distances'][0][i] if results['distances'] else 0,
                    'metadata': results['metadatas'][0][i] if results['metadatas'] else None,
                    'score': 1 - results['distances'][0][i] if results['distances'] else 0  # 转换为相似度分数
                })
        
        return formatted_results
    
    def delete(self, ids: List[str]) -> bool:
        """
        删除向量
        
        Args:
            ids: ID 列表
        
        Returns:
            是否成功
        """
        if not self.collection:
            return False
        
        self.collection.delete(ids=ids)
        return True
    
    def rebuild(self):
        """重建索引 (清空并重新初始化)"""
        if not self.collection:
            return
        
        # 删除旧集合
        self.client.delete_collection(self.collection_name)
        
        # 创建新集合
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"}
        )
        
        print("✅ 索引重建完成")
    
    def get_stats(self) -> Dict:
        """获取索引统计信息"""
        if not self.collection:
            return {"available": False}
        
        count = self.collection.count()
        
        return {
            "available": True,
            "collection_name": self.collection_name,
            "document_count": count,
            "persist_directory": self.persist_directory,
            "model_name": self.model_name,
            "model_loaded": self.model is not None
        }


class HybridSearcher:
    """
    混合检索器 (关键词 + 语义)
    
    功能:
    - 关键词检索 (现有逻辑)
    - 语义检索 (向量)
    - 分数融合 (加权排序)
    """
    
    def __init__(self, vector_index: VectorIndex = None,
                 keyword_weight: float = 0.4,
                 semantic_weight: float = 0.6):
        """
        初始化混合检索器
        
        Args:
            vector_index: 向量索引器
            keyword_weight: 关键词权重
            semantic_weight: 语义权重
        """
        self.vector_index = vector_index
        self.keyword_weight = keyword_weight
        self.semantic_weight = semantic_weight
    
    def search(self, query: str, keyword_results: List[Dict], 
               limit: int = 10) -> List[Dict]:
        """
        混合检索
        
        Args:
            query: 查询文本
            keyword_results: 关键词检索结果
            limit: 返回数量
        
        Returns:
            融合后的检索结果
        """
        # 1. 语义检索
        if self.vector_index:
            semantic_results = self.vector_index.search(query, limit=limit * 2)
        else:
            semantic_results = []
        
        # 2. 分数融合
        fused_results = self._fuse_scores(keyword_results, semantic_results)
        
        # 3. 排序并返回 Top-K
        fused_results.sort(key=lambda x: x['final_score'], reverse=True)
        return fused_results[:limit]
    
    def _fuse_scores(self, keyword_results: List[Dict], 
                     semantic_results: List[Dict]) -> List[Dict]:
        """
        分数融合
        
        使用 Reciprocal Rank Fusion (RRF) 算法
        """
        # 构建 ID 到结果的映射
        all_results = {}
        
        # 关键词结果
        for i, result in enumerate(keyword_results):
            doc_id = result.get('node_id') or result.get('id')
            if doc_id not in all_results:
                all_results[doc_id] = {
                    'id': doc_id,
                    'keyword_rank': i + 1,
                    'semantic_rank': None,
                    'keyword_score': result.get('score', 0),
                    'semantic_score': 0,
                    'data': result
                }
        
        # 语义结果
        for i, result in enumerate(semantic_results):
            doc_id = result.get('id')
            if doc_id not in all_results:
                all_results[doc_id] = {
                    'id': doc_id,
                    'keyword_rank': None,
                    'semantic_rank': i + 1,
                    'keyword_score': 0,
                    'semantic_score': result.get('score', 0),
                    'data': result
                }
            else:
                all_results[doc_id]['semantic_rank'] = i + 1
                all_results[doc_id]['semantic_score'] = result.get('score', 0)
        
        # 计算融合分数
        fused_results = []
        for doc_id, result in all_results.items():
            # RRF 分数
            k = 60  # RRF 常数
            keyword_rrf = 1 / (k + result['keyword_rank']) if result['keyword_rank'] else 0
            semantic_rrf = 1 / (k + result['semantic_rank']) if result['semantic_rank'] else 0
            
            # 加权融合
            final_score = (
                self.keyword_weight * (keyword_rrf + result['keyword_score'] / 10) +
                self.semantic_weight * (semantic_rrf + result['semantic_score'])
            )
            
            result['final_score'] = final_score
            fused_results.append(result)
        
        return fused_results


# 单例模式
_vector_index_instance = None

def get_vector_index() -> VectorIndex:
    """获取向量索引器实例"""
    global _vector_index_instance
    if _vector_index_instance is None:
        _vector_index_instance = VectorIndex()
    return _vector_index_instance


if __name__ == "__main__":
    # 测试
    print("=" * 60)
    print("Phase 4: 向量索引器测试")
    print("=" * 60)
    
    # 创建索引器
    vector_index = get_vector_index()
    
    # 测试添加
    print("\n1️⃣ 测试添加文本...")
    test_texts = [
        "Transformer 是一种基于自注意力机制的深度学习模型",
        "AI 基础设施投资需要关注 GPU、数据中心、网络",
        "记忆系统分为短期记忆和长期记忆两层",
    ]
    
    success = vector_index.add_texts(
        texts=test_texts,
        metadatas=[{"category": "knowledge"}] * len(test_texts)
    )
    print(f"  添加成功：{success}")
    
    # 测试检索
    print("\n2️⃣ 测试语义检索...")
    query = "什么是深度学习模型"
    results = vector_index.search(query, limit=2)
    
    print(f"  查询：{query}")
    print(f"  匹配数：{len(results)}")
    
    for i, result in enumerate(results, 1):
        print(f"\n  结果 {i}:")
        print(f"    文本：{result['text'][:50]}...")
        print(f"    分数：{result['score']:.3f}")
    
    # 测试统计
    print("\n3️⃣ 索引统计...")
    stats = vector_index.get_stats()
    for key, value in stats.items():
        print(f"  {key}: {value}")
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)
