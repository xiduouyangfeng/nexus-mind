#!/usr/bin/env python3
"""
OpenClaw Memory Plugin 安装验证脚本

验证插件是否正确安装
"""

import sys
import os

print("=" * 60)
print("OpenClaw Memory Plugin 安装验证")
print("=" * 60)
print()

checks = []

# 1. Python 版本
print("1️⃣ Python 版本检查...")
import sys
print(f"   Python {sys.version}")
if sys.version_info >= (3, 8):
    print("   ✅ Python 版本符合要求 (>=3.8)")
    checks.append(True)
else:
    print("   ❌ Python 版本过低 (需要>=3.8)")
    checks.append(False)

# 2. 依赖检查
print("\n2️⃣ 依赖包检查...")
try:
    import chromadb
    print(f"   ✅ chromadb v{chromadb.__version__}")
    checks.append(True)
except ImportError:
    print("   ❌ chromadb 未安装")
    checks.append(False)

try:
    import sentence_transformers
    print(f"   ✅ sentence-transformers v{sentence_transformers.__version__}")
    checks.append(True)
except ImportError:
    print("   ❌ sentence-transformers 未安装")
    checks.append(False)

# 3. 模块导入
print("\n3️⃣ 模块导入检查...")
sys.path.insert(0, os.path.expanduser("~/.openclaw/workspace"))

try:
    from memory.user_memory import get_memory
    print("   ✅ user_memory 导入成功")
    checks.append(True)
except Exception as e:
    print(f"   ❌ user_memory 导入失败：{e}")
    checks.append(False)

try:
    from memory.priority_scheduler import get_scheduler
    print("   ✅ priority_scheduler 导入成功")
    checks.append(True)
except Exception as e:
    print(f"   ❌ priority_scheduler 导入失败：{e}")
    checks.append(False)

try:
    from memory.vector_index import VectorIndex
    print("   ✅ vector_index 导入成功")
    checks.append(True)
except Exception as e:
    print(f"   ❌ vector_index 导入失败：{e}")
    checks.append(False)

# 4. 功能测试
print("\n4️⃣ 功能测试...")
try:
    memory = get_memory()
    has_semantic = hasattr(memory, 'semantic_search')
    has_hybrid = hasattr(memory, 'hybrid_search')
    print(f"   ✅ 记忆系统功能：semantic={has_semantic}, hybrid={has_hybrid}")
    checks.append(has_semantic and has_hybrid)
except Exception as e:
    print(f"   ❌ 记忆系统功能测试失败：{e}")
    checks.append(False)

try:
    scheduler = get_scheduler()
    print(f"   ✅ 调度器功能正常")
    checks.append(True)
except Exception as e:
    print(f"   ❌ 调度器功能测试失败：{e}")
    checks.append(False)

# 总结
print("\n" + "=" * 60)
passed = sum(checks)
total = len(checks)
rate = (passed / total) * 100 if total > 0 else 0

print(f"检查结果：{passed}/{total} 通过 ({rate:.1f}%)")
print("=" * 60)

if rate == 100:
    print("\n🎉 所有检查通过！插件安装成功！")
    print("\n下一步:")
    print("  1. 查看使用文档：docs/usage.md")
    print("  2. 查看配置文档：docs/configuration.md")
    print("  3. 开始使用三引擎记忆系统！")
    sys.exit(0)
else:
    print(f"\n⚠️  通过率 {rate:.1f}%，部分检查未通过")
    print("\n建议:")
    print("  1. 重新运行安装脚本：./install.sh")
    print("  2. 查看错误信息并解决")
    print("  3. 联系支持：support@openclaw.ai")
    sys.exit(1)
