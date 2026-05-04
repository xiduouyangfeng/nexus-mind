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
分布式存储支持 - Nexus Mind v2.0.0

功能:
1. 多设备同步
2. 边缘计算支持
3. 云端备份
4. 冲突解决

作者：Captain
日期：2026-04-20
"""

import os
import json
import hashlib
import time
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path


class DistributedStorage:
    """分布式存储管理器"""
    
    def __init__(self, user_id: str, device_id: str = None):
        self.user_id = user_id
        self.device_id = device_id or self._generate_device_id()
        self.base_dir = os.path.expanduser("~/.openclaw/workspace/memory/distributed")
        
        # 创建目录结构
        self._create_directory_structure()
        
        # 同步状态
        self.sync_status = {
            'last_sync': None,
            'synced_devices': [],
            'pending_changes': 0
        }
    
    def _generate_device_id(self) -> str:
        """生成设备 ID"""
        import socket
        hostname = socket.gethostname()
        return hashlib.md5(hostname.encode()).hexdigest()[:8]
    
    def _create_directory_structure(self):
        """创建目录结构"""
        dirs = [
            self.base_dir,
            os.path.join(self.base_dir, self.user_id),
            os.path.join(self.base_dir, self.user_id, 'local'),      # 本地数据
            os.path.join(self.base_dir, self.user_id, 'sync'),       # 同步数据
            os.path.join(self.base_dir, self.user_id, 'backup'),     # 备份数据
            os.path.join(self.base_dir, self.user_id, 'conflicts'),  # 冲突数据
        ]
        
        for dir_path in dirs:
            os.makedirs(dir_path, exist_ok=True)
    
    def sync_across_devices(self, cloud_endpoint: str = None) -> Dict:
        """
        多设备同步
        
        Args:
            cloud_endpoint: 云端同步端点（可选）
        
        Returns:
            同步结果
        """
        result = {
            'user_id': self.user_id,
            'device_id': self.device_id,
            'timestamp': datetime.now().isoformat(),
            'status': 'syncing',
            'synced_files': 0,
            'conflicts': 0,
            'errors': []
        }
        
        try:
            # 1. 扫描本地文件
            local_files = self._scan_local_files()
            
            # 2. 扫描云端/其他设备文件
            remote_files = self._scan_remote_files(cloud_endpoint)
            
            # 3. 检测冲突
            conflicts = self._detect_conflicts(local_files, remote_files)
            
            if conflicts:
                result['conflicts'] = len(conflicts)
                # 解决冲突
                resolved = self._resolve_conflicts(conflicts)
                result['resolved_conflicts'] = len(resolved)
            
            # 4. 同步文件
            synced = self._sync_files(local_files, remote_files)
            result['synced_files'] = len(synced)
            
            # 5. 更新同步状态
            self.sync_status['last_sync'] = datetime.now().isoformat()
            self.sync_status['synced_devices'] = list(set([self.device_id] + [f['device_id'] for f in remote_files]))
            self.sync_status['pending_changes'] = 0
            
            result['status'] = 'completed'
            result['synced_devices'] = self.sync_status['synced_devices']
            
        except Exception as e:
            result['status'] = 'error'
            result['errors'].append(str(e))
        
        return result
    
    def _scan_local_files(self) -> List[Dict]:
        """扫描本地文件"""
        files = []
        local_dir = os.path.join(self.base_dir, self.user_id, 'local')
        
        if os.path.exists(local_dir):
            for root, dirs, filenames in os.walk(local_dir):
                for filename in filenames:
                    filepath = os.path.join(root, filename)
                    files.append({
                        'filename': filename,
                        'filepath': filepath,
                        'size': os.path.getsize(filepath),
                        'modified': datetime.fromtimestamp(os.path.getmtime(filepath)).isoformat(),
                        'hash': self._calculate_file_hash(filepath),
                        'device_id': self.device_id
                    })
        
        return files
    
    def _scan_remote_files(self, cloud_endpoint: str = None) -> List[Dict]:
        """扫描远程文件"""
        # 这里简化处理，实际应该连接云端或其他设备
        files = []
        
        sync_dir = os.path.join(self.base_dir, self.user_id, 'sync')
        if os.path.exists(sync_dir):
            for root, dirs, filenames in os.walk(sync_dir):
                for filename in filenames:
                    filepath = os.path.join(root, filename)
                    files.append({
                        'filename': filename,
                        'filepath': filepath,
                        'size': os.path.getsize(filepath),
                        'modified': datetime.fromtimestamp(os.path.getmtime(filepath)).isoformat(),
                        'hash': self._calculate_file_hash(filepath),
                        'device_id': 'remote'
                    })
        
        return files
    
    def _detect_conflicts(self, local_files: List[Dict], remote_files: List[Dict]) -> List[Dict]:
        """检测冲突"""
        conflicts = []
        
        # 按文件名分组
        local_by_name = {f['filename']: f for f in local_files}
        remote_by_name = {f['filename']: f for f in remote_files}
        
        # 检测冲突
        for filename in set(local_by_name.keys()) & set(remote_by_name.keys()):
            local_file = local_by_name[filename]
            remote_file = remote_by_name[filename]
            
            if local_file['hash'] != remote_file['hash']:
                conflicts.append({
                    'filename': filename,
                    'local_version': local_file,
                    'remote_version': remote_file,
                    'conflict_type': 'content_mismatch'
                })
        
        return conflicts
    
    def _resolve_conflicts(self, conflicts: List[Dict]) -> List[Dict]:
        """解决冲突"""
        resolved = []
        
        for conflict in conflicts:
            # 简单的冲突解决策略：保留较新的版本
            local_time = datetime.fromisoformat(conflict['local_version']['modified'])
            remote_time = datetime.fromisoformat(conflict['remote_version']['modified'])
            
            if local_time > remote_time:
                winner = 'local'
                # 复制本地文件到同步目录
                self._copy_to_sync(conflict['local_version']['filepath'])
            else:
                winner = 'remote'
                # 复制远程文件到本地目录
                self._copy_to_local(conflict['remote_version']['filepath'])
            
            resolved.append({
                'filename': conflict['filename'],
                'winner': winner,
                'resolution_time': datetime.now().isoformat()
            })
        
        return resolved
    
    def _sync_files(self, local_files: List[Dict], remote_files: List[Dict]) -> List[Dict]:
        """同步文件"""
        synced = []
        
        # 同步本地文件到远程
        for local_file in local_files:
            if not any(f['filename'] == local_file['filename'] and f['hash'] == local_file['hash'] 
                      for f in remote_files):
                self._copy_to_sync(local_file['filepath'])
                synced.append(local_file)
        
        # 同步远程文件到本地
        for remote_file in remote_files:
            if not any(f['filename'] == remote_file['filename'] and f['hash'] == remote_file['hash'] 
                      for f in local_files):
                self._copy_to_local(remote_file['filepath'])
                synced.append(remote_file)
        
        return synced
    
    def _copy_to_sync(self, filepath: str):
        """复制文件到同步目录"""
        filename = os.path.basename(filepath)
        sync_path = os.path.join(self.base_dir, self.user_id, 'sync', filename)
        
        import shutil
        shutil.copy2(filepath, sync_path)
    
    def _copy_to_local(self, filepath: str):
        """复制文件到本地目录"""
        filename = os.path.basename(filepath)
        local_path = os.path.join(self.base_dir, self.user_id, 'local', filename)
        
        import shutil
        shutil.copy2(filepath, local_path)
    
    def _calculate_file_hash(self, filepath: str) -> str:
        """计算文件哈希"""
        hash_md5 = hashlib.md5()
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    
    def edge_computing(self, computation_type: str, data: Any) -> Dict:
        """
        边缘计算支持
        
        Args:
            computation_type: 计算类型
            data: 数据
        
        Returns:
            计算结果
        """
        result = {
            'device_id': self.device_id,
            'computation_type': computation_type,
            'status': 'computing',
            'result': None
        }
        
        try:
            if computation_type == 'local_analysis':
                # 本地分析（不上传云端）
                result['result'] = self._perform_local_analysis(data)
            elif computation_type == 'cache_query':
                # 缓存查询
                result['result'] = self._query_cache(data)
            elif computation_type == 'preprocessing':
                # 数据预处理
                result['result'] = self._preprocess_data(data)
            
            result['status'] = 'completed'
            
        except Exception as e:
            result['status'] = 'error'
            result['error'] = str(e)
        
        return result
    
    def _perform_local_analysis(self, data: Any) -> Dict:
        """执行本地分析"""
        # 简化处理
        return {
            'analysis_type': 'local',
            'data_size': len(str(data)) if data else 0,
            'timestamp': datetime.now().isoformat()
        }
    
    def _query_cache(self, query: Any) -> Optional[Any]:
        """查询缓存"""
        # 简化处理
        return None
    
    def _preprocess_data(self, data: Any) -> Any:
        """预处理数据"""
        # 简化处理
        return data
    
    def cloud_backup(self, backup_interval: str = 'daily') -> Dict:
        """
        云端备份
        
        Args:
            backup_interval: 备份间隔 ('hourly', 'daily', 'weekly')
        
        Returns:
            备份结果
        """
        result = {
            'user_id': self.user_id,
            'backup_interval': backup_interval,
            'status': 'backing_up',
            'backed_up_files': 0,
            'backup_size_mb': 0
        }
        
        try:
            # 扫描需要备份的文件
            files_to_backup = self._scan_local_files()
            
            # 备份到备份目录
            backup_dir = os.path.join(self.base_dir, self.user_id, 'backup', 
                                     datetime.now().strftime('%Y-%m-%d'))
            os.makedirs(backup_dir, exist_ok=True)
            
            backed_up_size = 0
            for file_info in files_to_backup:
                backup_path = os.path.join(backup_dir, os.path.basename(file_info['filepath']))
                
                import shutil
                shutil.copy2(file_info['filepath'], backup_path)
                backed_up_size += file_info['size']
            
            result['backed_up_files'] = len(files_to_backup)
            result['backup_size_mb'] = backed_up_size / (1024 * 1024)
            result['backup_location'] = backup_dir
            result['status'] = 'completed'
            
        except Exception as e:
            result['status'] = 'error'
            result['error'] = str(e)
        
        return result
    
    def get_sync_status(self) -> Dict:
        """获取同步状态"""
        return {
            'user_id': self.user_id,
            'device_id': self.device_id,
            'last_sync': self.sync_status['last_sync'],
            'synced_devices': self.sync_status['synced_devices'],
            'pending_changes': self.sync_status['pending_changes']
        }


# 单例模式
_distributed_storages = {}

def get_distributed_storage(user_id: str, device_id: str = None) -> DistributedStorage:
    """获取分布式存储实例"""
    global _distributed_storages
    key = f"{user_id}:{device_id}" if device_id else user_id
    if key not in _distributed_storages:
        _distributed_storages[key] = DistributedStorage(user_id, device_id)
    return _distributed_storages[key]


if __name__ == "__main__":
    # 测试
    print("=" * 60)
    print("分布式存储支持测试")
    print("=" * 60)
    
    storage = get_distributed_storage("test_user_1")
    
    # 1. 同步测试
    print("\n1️⃣ 多设备同步测试...")
    sync_result = storage.sync_across_devices()
    print(f"  状态：{sync_result['status']}")
    print(f"  同步文件：{sync_result['synced_files']} 个")
    print(f"  冲突：{sync_result['conflicts']} 个")
    
    # 2. 边缘计算测试
    print("\n2️⃣ 边缘计算测试...")
    edge_result = storage.edge_computing('local_analysis', {'data': 'test'})
    print(f"  状态：{edge_result['status']}")
    print(f"  结果：{edge_result['result']}")
    
    # 3. 云端备份测试
    print("\n3️⃣ 云端备份测试...")
    backup_result = storage.cloud_backup('daily')
    print(f"  状态：{backup_result['status']}")
    print(f"  备份文件：{backup_result['backed_up_files']} 个")
    print(f"  备份大小：{backup_result['backup_size_mb']:.2f}MB")
    
    # 4. 同步状态
    print("\n4️⃣ 同步状态:")
    status = storage.get_sync_status()
    print(f"  设备 ID: {status['device_id']}")
    print(f"  最后同步：{status['last_sync']}")
    print(f"  同步设备：{status['synced_devices']}")
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)
