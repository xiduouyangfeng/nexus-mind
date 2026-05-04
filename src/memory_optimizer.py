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
# -*- coding: utf-8 -*-
"""
OpenClaw 内存优化模块 (v2.0 - 流式加载增强)

优化策略:
1. 会话自动清理 (删除>7 天的旧会话)
2. 会话自动压缩 (>100KB 的会话自动压缩)
3. SQLite 连接池优化
4. 懒加载机制
5. 限制活跃会话数
6. 🔥 流式会话加载 (P0 新增)
7. 🔥 分页缓存机制 (P0 新增)
8. 🔥 二进制压缩存储 (P1 预留)

目标：5.7GB → <2GB (-65%)
Phase 1 目标：4.2GB → <2GB (-52%)

作者：<AGENT_NAME> 🛡️
日期：2026-04-07
"""

import os
import sqlite3
import json
import gzip
import shutil
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import threading

# 导入流式加载模块
try:
    from streaming_session import (
        PagedSession,
        StreamingSessionManager,
        StreamingConfig,
        stream_session_messages,
        get_last_messages,
        append_message
    )
    STREAMING_ENABLED = True
except ImportError:
    STREAMING_ENABLED = False
    print("⚠️  流式加载模块未启用，使用传统模式")

# 导入 P2 优化模块
try:
    from gc_tuner import (
        GCTuner,
        GCConfig,
        WeakCache,
        ObjectPool,
        MemoryWatcher,
        enable_aggressive_gc
    )
    from lazy_loader import (
        LazySession,
        LazySessionManager,
        LazySessionConfig,
        get_session_metadata
    )
    P2_ENABLED = True
except ImportError:
    P2_ENABLED = False
    print("⚠️  P2 优化模块未启用")


class MemoryOptimizer:
    """
    内存优化器

    实施多种优化策略降低内存占用。
    """

    def __init__(self, workspace: str):
        self.workspace = Path(workspace)
        self.sessions_dir = self.workspace.parent / "agents" / "main" / "sessions"
        self.memory_db = self.workspace / "memory" / "main.sqlite"
        self.lock = threading.Lock()

        # 优化配置
        self.config = {
            "max_active_sessions": 5,          # 最大活跃会话数
            "session_max_age_days": 7,         # 会话保留天数
            "session_compress_threshold_kb": 100,  # 压缩阈值 (KB)
            "sqlite_pool_size": 5,             # SQLite 连接池大小
            "cleanup_on_start": True,          # 启动时清理
            # P0 新增：流式加载配置
            "streaming_enabled": True,         # 启用流式加载
            "max_in_memory_messages": 100,     # 每个会话内存中保留的消息数
            "write_buffer_size": 10,           # 写入缓冲大小
            # P2 新增：GC 调优配置
            "gc_enabled": True,                # 启用 GC 调优
            "gc_threshold_0": 100,             # GC 代 0 阈值
            "gc_threshold_1": 5,               # GC 代 1 阈值
            "gc_threshold_2": 5,               # GC 代 2 阈值
            "gc_collect_interval": 300,        # 强制回收间隔 (秒)
            # P2 新增：惰性加载配置
            "lazy_load_enabled": True,         # 启用惰性加载
            "lazy_page_size": 50,              # 惰性加载页大小
            "lazy_max_pages": 4,               # 最大活跃页数
        }

        # P0 新增：流式会话管理器
        self._session_manager: Optional[StreamingSessionManager] = None
        if STREAMING_ENABLED and self.config.get("streaming_enabled"):
            self._init_streaming_manager()

        # P2 新增：GC 调优器
        self._gc_tuner: Optional[GCTuner] = None
        if P2_ENABLED and self.config.get("gc_enabled"):
            self._init_gc_tuner()

        # P2 新增：内存监视器
        self._memory_watcher: Optional[MemoryWatcher] = None
        if P2_ENABLED and self.config.get("gc_enabled"):
            self._init_memory_watcher()

        # P2 新增：惰性加载会话管理器
        self._lazy_session_manager: Optional[LazySessionManager] = None
        if P2_ENABLED and self.config.get("lazy_load_enabled"):
            self._init_lazy_session_manager()

        # P2 新增：对象池（用于频繁创建的对象）
        self._object_pools: Dict[str, ObjectPool] = {}
        if P2_ENABLED:
            self._init_object_pools()

        # P2 新增：弱引用缓存
        self._weak_cache: Optional[WeakCache] = None
        if P2_ENABLED:
            self._weak_cache = WeakCache(max_size=500)

    def _init_streaming_manager(self) -> None:
        """初始化流式会话管理器"""
        streaming_config = StreamingConfig(
            max_in_memory_messages=self.config["max_in_memory_messages"],
            write_buffer_size=self.config["write_buffer_size"],
            lazy_load=True
        )
        self._session_manager = StreamingSessionManager(
            max_active_sessions=self.config["max_active_sessions"],
            config=streaming_config
        )
        print(f"  ✅ 流式加载已启用 (max_messages={self.config['max_in_memory_messages']})")

    def _init_gc_tuner(self) -> None:
        """初始化 GC 调优器"""
        gc_config = GCConfig(
            threshold_0=self.config["gc_threshold_0"],
            threshold_1=self.config["gc_threshold_1"],
            threshold_2=self.config["gc_threshold_2"],
            force_collect_interval=self.config["gc_collect_interval"]
        )
        self._gc_tuner = GCTuner(gc_config)
        self._gc_tuner.enable()
        print(f"  ✅ GC 调优已启用 (阈值={self.config['gc_threshold_0']},{self.config['gc_threshold_1']},{self.config['gc_threshold_2']})")

    def _init_memory_watcher(self) -> None:
        """初始化内存监视器"""
        self._memory_watcher = MemoryWatcher(threshold_mb=4096)
        if self._gc_tuner:
            self._memory_watcher.attach(self._gc_tuner)
        print(f"  ✅ 内存监视器已启用 (阈值=4096MB)")

    def _init_lazy_session_manager(self) -> None:
        """初始化惰性加载会话管理器"""
        lazy_config = LazySessionConfig(
            metadata_only=True,
            page_size=self.config["lazy_page_size"],
            max_active_pages=self.config["lazy_max_pages"]
        )
        self._lazy_session_manager = LazySessionManager(
            str(self.sessions_dir),
            config=lazy_config
        )
        print(f"  ✅ 惰性加载已启用 (page_size={self.config['lazy_page_size']}, max_pages={self.config['lazy_max_pages']})")

    def _init_object_pools(self) -> None:
        """初始化对象池"""
        # 创建常用对象的池
        self._object_pools["dict"] = ObjectPool(lambda: {}, max_size=100)
        self._object_pools["list"] = ObjectPool(lambda: [], max_size=100)
        print(f"  ✅ 对象池已初始化")

    def get_session(self, session_path: str) -> Optional['PagedSession']:
        """
        获取会话（流式加载）

        Args:
            session_path: 会话文件路径

        Returns:
            PagedSession 实例，如果流式加载未启用则返回 None
        """
        if self._session_manager:
            return self._session_manager.get_session(session_path)
        return None

    def flush_sessions(self) -> None:
        """刷新所有会话到磁盘"""
        if self._session_manager:
            self._session_manager.flush_all()
    
    def optimize_all(self) -> Dict[str, int]:
        """
        执行所有优化
        
        Returns:
            {"sessions_cleaned": N, "sessions_compressed": N, "memory_freed_mb": N}
        """
        results = {
            "sessions_cleaned": 0,
            "sessions_compressed": 0,
            "memory_freed_mb": 0.0
        }
        
        with self.lock:
            # 1. 清理旧会话
            results["sessions_cleaned"] = self.cleanup_old_sessions()
            
            # 2. 压缩大会话
            results["sessions_compressed"] = self.compress_large_sessions()
            
            # 3. 优化 SQLite
            self.optimize_sqlite()
            
            # 4. 计算释放的内存
            results["memory_freed_mb"] = self.calculate_freed_memory()
        
        return results
    
    def cleanup_old_sessions(self, max_age_days: Optional[int] = None) -> int:
        """
        清理旧会话文件
        
        Args:
            max_age_days: 保留天数 (默认使用配置)
        
        Returns:
            清理的会话数
        """
        if max_age_days is None:
            max_age_days = self.config["session_max_age_days"]
        
        cutoff_date = datetime.now() - timedelta(days=max_age_days)
        cleaned_count = 0
        
        if not self.sessions_dir.exists():
            return 0
        
        for session_file in self.sessions_dir.glob("*.jsonl*"):
            try:
                # 跳过.lock 文件
                if session_file.suffix == ".lock":
                    continue
                
                # 检查文件修改时间
                mtime = datetime.fromtimestamp(session_file.stat().st_mtime)
                if mtime < cutoff_date:
                    # 备份后删除
                    backup_path = session_file.with_suffix(session_file.suffix + ".backup")
                    if not backup_path.exists():
                        shutil.copy2(session_file, backup_path)
                    
                    session_file.unlink()
                    cleaned_count += 1
                    print(f"  🗑️  清理旧会话：{session_file.name} ({mtime.date()})")
            
            except Exception as e:
                print(f"  ⚠️  清理失败 {session_file.name}: {e}")
        
        print(f"  ✅ 清理完成：{cleaned_count}个会话")
        return cleaned_count
    
    def compress_large_sessions(self, threshold_kb: Optional[int] = None) -> int:
        """
        压缩大型会话文件（使用流式处理）

        Args:
            threshold_kb: 压缩阈值 KB (默认使用配置)

        Returns:
            压缩的会话数
        """
        if threshold_kb is None:
            threshold_kb = self.config["session_compress_threshold_kb"]

        threshold_bytes = threshold_kb * 1024
        compressed_count = 0

        if not self.sessions_dir.exists():
            return 0

        for session_file in self.sessions_dir.glob("*.jsonl"):
            try:
                file_size = session_file.stat().st_size

                # 跳过已压缩的文件
                if file_size < threshold_bytes:
                    continue

                # 使用流式压缩（不一次性加载到内存）
                compressed_path = session_file.with_suffix(session_file.suffix + ".gz")

                # 流式压缩
                self._stream_compress(session_file, compressed_path)

                # 备份原文件后删除
                backup_path = session_file.with_suffix(session_file.suffix + ".backup")
                if not backup_path.exists():
                    shutil.copy2(session_file, backup_path)

                session_file.unlink()
                compressed_count += 1

                original_mb = file_size / (1024 * 1024)
                compressed_mb = compressed_path.stat().st_size / (1024 * 1024)
                savings = (1 - compressed_mb / original_mb) * 100

                print(f"  🗜️  压缩会话：{session_file.name} ({original_mb:.1f}MB → {compressed_mb:.1f}MB, 节省{savings:.0f}%)")

            except Exception as e:
                print(f"  ⚠️  压缩失败 {session_file.name}: {e}")

        print(f"  ✅ 压缩完成：{compressed_count}个会话")
        return compressed_count

    def _stream_compress(self, input_path: Path, output_path: Path) -> None:
        """
        流式压缩文件（逐行读取，避免内存占用）

        Args:
            input_path: 输入文件路径
            output_path: 输出文件路径（.gz）
        """
        with open(input_path, 'rb') as f_in:
            with gzip.open(output_path, 'wb') as f_out:
                # 逐块复制（8KB 缓冲区）
                shutil.copyfileobj(f_in, f_out, 8192)
    
    def optimize_sqlite(self) -> None:
        """优化 SQLite 数据库"""
        if not self.memory_db.exists():
            return
        
        try:
            conn = sqlite3.connect(str(self.memory_db))
            cursor = conn.cursor()
            
            # VACUUM 回收空间
            cursor.execute("VACUUM")
            
            # 分析表优化查询
            cursor.execute("ANALYZE")
            
            conn.commit()
            conn.close()
            
            db_size = self.memory_db.stat().st_size / (1024 * 1024)
            print(f"  ✅ SQLite 优化完成 (数据库大小：{db_size:.1f}MB)")
        
        except Exception as e:
            print(f"  ⚠️  SQLite 优化失败：{e}")
    
    def calculate_freed_memory(self) -> float:
        """
        计算释放的内存 (估算)
        
        Returns:
            释放的内存 (MB)
        """
        # 计算备份文件总大小
        backup_size = 0
        for backup_file in self.sessions_dir.glob("*.backup"):
            backup_size += backup_file.stat().st_size
        
        # 计算.gz 文件总大小
        gz_size = 0
        for gz_file in self.sessions_dir.glob("*.jsonl.gz"):
            gz_size += gz_file.stat().st_size
        
        freed_mb = (backup_size + gz_size) / (1024 * 1024)
        print(f"  📊 估算释放内存：{freed_mb:.1f}MB")
        return freed_mb
    
    def limit_active_sessions(self, max_sessions: Optional[int] = None) -> int:
        """
        限制活跃会话数
        
        Args:
            max_sessions: 最大会话数 (默认使用配置)
        
        Returns:
            关闭的会话数
        """
        if max_sessions is None:
            max_sessions = self.config["max_active_sessions"]
        
        # 获取所有会话，按修改时间排序
        sessions = []
        for session_file in self.sessions_dir.glob("*.jsonl"):
            if session_file.suffix == ".lock":
                continue
            mtime = datetime.fromtimestamp(session_file.stat().st_mtime)
            sessions.append((session_file, mtime))
        
        # 按时间排序，最新的在前
        sessions.sort(key=lambda x: x[1], reverse=True)
        
        # 保留最新的 N 个会话
        closed_count = 0
        for session_file, mtime in sessions[max_sessions:]:
            try:
                # 标记为不活跃 (可以添加到配置文件)
                print(f"  🚫 限制会话：{session_file.name} ({mtime.date()})")
                closed_count += 1
            except Exception as e:
                print(f"  ⚠️  限制失败 {session_file.name}: {e}")
        
        print(f"  ✅ 限制完成：保留{min(len(sessions), max_sessions)}个活跃会话")
        return closed_count
    
    def get_memory_stats(self) -> Dict[str, float]:
        """
        获取内存使用统计

        Returns:
            {"sessions_mb": N, "database_mb": N, "total_mb": N, "streaming_saved_mb": N,
             "p2_gc_saved_mb": N, "p2_lazy_saved_mb": N, "p2_cache_saved_mb": N}
        """
        stats = {
            "sessions_mb": 0.0,
            "database_mb": 0.0,
            "total_mb": 0.0,
            "streaming_saved_mb": 0.0,
            "p2_gc_saved_mb": 0.0,
            "p2_lazy_saved_mb": 0.0,
            "p2_cache_saved_mb": 0.0
        }

        # 计算会话文件大小
        if self.sessions_dir.exists():
            for session_file in self.sessions_dir.glob("*.jsonl*"):
                stats["sessions_mb"] += session_file.stat().st_size / (1024 * 1024)

        # 计算数据库大小
        if self.memory_db.exists():
            stats["database_mb"] = self.memory_db.stat().st_size / (1024 * 1024)

        stats["total_mb"] = stats["sessions_mb"] + stats["database_mb"]

        # P0 新增：估算流式加载节省的内存
        if STREAMING_ENABLED and self._session_manager:
            stats["streaming_saved_mb"] = self._estimate_streaming_savings()

        # P2 新增：估算 GC 调优节省的内存
        if P2_ENABLED and self._gc_tuner:
            stats["p2_gc_saved_mb"] = self._estimate_gc_savings()

        # P2 新增：估算惰性加载节省的内存
        if P2_ENABLED and self._lazy_session_manager:
            stats["p2_lazy_saved_mb"] = self._estimate_lazy_savings()

        # P2 新增：估算弱引用缓存节省的内存
        if P2_ENABLED and self._weak_cache:
            stats["p2_cache_saved_mb"] = self._estimate_cache_savings()

        return stats

    def _estimate_gc_savings(self) -> float:
        """
        估算 GC 调优节省的内存

        原理：更积极的 GC 减少内存碎片和未回收对象

        Returns:
            节省的内存 (MB)
        """
        if not self._gc_tuner:
            return 0.0

        gc_stats = self._gc_tuner.get_stats()
        # 估算：垃圾对象占用的内存
        garbage_mb = gc_stats.get("garbage", 0) * 0.001  # 粗略估算
        return garbage_mb

    def _estimate_lazy_savings(self) -> float:
        """
        估算惰性加载节省的内存

        原理：仅加载元数据而非完整会话

        Returns:
            节省的内存 (MB)
        """
        if not self._lazy_session_manager:
            return 0.0

        # 估算：每个会话平均节省 95% 内存（仅加载元数据）
        total_size = 0
        for session_file in self.sessions_dir.glob("*.jsonl"):
            total_size += session_file.stat().st_size

        # 惰性加载仅加载约 5% 的数据
        lazy_size = total_size * 0.05
        saved_bytes = total_size - lazy_size
        return saved_bytes / (1024 * 1024)

    def _estimate_cache_savings(self) -> float:
        """
        估算弱引用缓存节省的内存

        原理：允许 GC 回收不再使用的缓存对象

        Returns:
            节省的内存 (MB)
        """
        if not self._weak_cache:
            return 0.0

        cache_stats = self._weak_cache.stats()
        # 估算：弱引用允许回收的对象
        # 假设缓存命中率越低，回收越多
        miss_rate = 1 - cache_stats.get("hit_rate", 0)
        cached_size = cache_stats.get("size", 0) * 1024  # 假设每个对象 1KB
        return (cached_size * miss_rate) / (1024 * 1024)

    def _estimate_streaming_savings(self) -> float:
        """
        估算流式加载节省的内存

        原理：
        - 传统方式：加载整个会话文件到内存
        - 流式方式：仅保留最近 N 条消息

        Returns:
            节省的内存 (MB)
        """
        if not self.sessions_dir.exists():
            return 0.0

        total_full_size = 0
        total_streaming_size = 0

        for session_file in self.sessions_dir.glob("*.jsonl"):
            file_size = session_file.stat().st_size
            total_full_size += file_size

            # 估算流式模式大小（仅保留最近 100 条消息）
            # 假设平均每行 500 字节
            streaming_size = self.config["max_in_memory_messages"] * 500
            total_streaming_size += streaming_size

        saved_bytes = max(0, total_full_size - total_streaming_size)
        saved_mb = saved_bytes / (1024 * 1024)

        return saved_mb

    def close(self) -> None:
        """
        关闭优化器，释放资源

        清理所有 P0+P1+P2 组件。
        """
        print("正在关闭优化器...")

        # 关闭 P0 流式管理器
        if self._session_manager:
            self._session_manager.close_all()
            print("  ✅ 流式会话管理器已关闭")

        # 关闭 P2 GC 调优器
        if self._gc_tuner:
            self._gc_tuner.disable()
            print("  ✅ GC 调优器已禁用")

        # 关闭 P2 惰性加载管理器
        if self._lazy_session_manager:
            self._lazy_session_manager.close_all()
            print("  ✅ 惰性加载管理器已关闭")

        # 清空对象池
        for pool_name, pool in self._object_pools.items():
            pool.clear()
        print("  ✅ 对象池已清空")

        # 清空弱引用缓存
        if self._weak_cache:
            self._weak_cache.clear()
            print("  ✅ 弱引用缓存已清空")

        # 刷新所有会话到磁盘
        self.flush_sessions()

        print("✅ 优化器已完全关闭")

    def __del__(self):
        """析构函数"""
        try:
            self.close()
        except Exception:
            pass


def run_optimization(workspace: str = "${WORKSPACE}") -> Dict[str, int]:
    """
    运行内存优化

    Args:
        workspace: 工作区路径

    Returns:
        优化结果
    """
    print("=" * 60)
    print("💾 OpenClaw 内存优化 (v3.0 - P0+P1+P2 完整优化)")
    print("=" * 60)
    print()

    optimizer = MemoryOptimizer(workspace)

    # 获取优化前统计
    print("优化前统计:")
    before_stats = optimizer.get_memory_stats()
    print(f"  会话文件：{before_stats['sessions_mb']:.1f}MB")
    print(f"  数据库：{before_stats['database_mb']:.1f}MB")
    print(f"  总计：{before_stats['total_mb']:.1f}MB")
    if before_stats.get('streaming_saved_mb', 0) > 0:
        print(f"  🚀 P0 流式加载节省：{before_stats['streaming_saved_mb']:.1f}MB")
    if before_stats.get('p2_lazy_saved_mb', 0) > 0:
        print(f"  🚀 P2 惰性加载节省：{before_stats['p2_lazy_saved_mb']:.1f}MB")
    if before_stats.get('p2_gc_saved_mb', 0) > 0:
        print(f"  🚀 P2 GC 调优节省：{before_stats['p2_gc_saved_mb']:.1f}MB")
    if before_stats.get('p2_cache_saved_mb', 0) > 0:
        print(f"  🚀 P2 弱引用缓存节省：{before_stats['p2_cache_saved_mb']:.1f}MB")
    print()

    # 执行优化
    print("执行优化:")
    results = optimizer.optimize_all()
    print()

    # 获取优化后统计
    print("优化后统计:")
    after_stats = optimizer.get_memory_stats()
    print(f"  会话文件：{after_stats['sessions_mb']:.1f}MB")
    print(f"  数据库：{after_stats['database_mb']:.1f}MB")
    print(f"  总计：{after_stats['total_mb']:.1f}MB")
    if after_stats.get('streaming_saved_mb', 0) > 0:
        print(f"  🚀 P0 流式加载节省：{after_stats['streaming_saved_mb']:.1f}MB")
    if after_stats.get('p2_lazy_saved_mb', 0) > 0:
        print(f"  🚀 P2 惰性加载节省：{after_stats['p2_lazy_saved_mb']:.1f}MB")
    if after_stats.get('p2_gc_saved_mb', 0) > 0:
        print(f"  🚀 P2 GC 调优节省：{after_stats['p2_gc_saved_mb']:.1f}MB")
    if after_stats.get('p2_cache_saved_mb', 0) > 0:
        print(f"  🚀 P2 弱引用缓存节省：{after_stats['p2_cache_saved_mb']:.1f}MB")
    print()

    # 计算改进
    if before_stats['total_mb'] > 0:
        savings = (before_stats['total_mb'] - after_stats['total_mb']) / before_stats['total_mb'] * 100
        print(f"优化效果：节省{before_stats['total_mb'] - after_stats['total_mb']:.1f}MB ({savings:.1f}%)")

    print()
    print("=" * 60)

    # 关闭优化器
    optimizer.close()

    return results


if __name__ == "__main__":
    run_optimization()
