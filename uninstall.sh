#!/bin/bash
# OpenClaw Memory Plugin 卸载脚本
# 版本：1.0.0
# 作者：Captain & Jacky

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

print_step() {
    echo -e "${BLUE}==>${NC} $1"
}

print_success() {
    echo -e "${GREEN}✅${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}⚠️${NC} $1"
}

echo "========================================"
echo "  🧠 Nexus Mind 卸载脚本"
echo "  Where Intelligence Connects"
echo "========================================"
echo ""

# 确认卸载
echo -n "确定要卸载 OpenClaw Memory Plugin 吗？[y/N]: "
read -r response
if [[ ! $response =~ ^[Yy]$ ]]; then
    echo "取消卸载"
    exit 0
fi

WORKSPACE="${HOME}/.openclaw/workspace"

# 1. 删除 memory 目录
print_step "删除 memory 目录..."
if [ -d "${WORKSPACE}/memory" ]; then
    rm -rf "${WORKSPACE}/memory"
    print_success "memory/ 目录已删除"
else
    print_warning "memory/ 目录不存在"
fi

# 2. 删除 config 目录
print_step "删除 config 目录..."
if [ -d "${WORKSPACE}/config" ]; then
    rm -rf "${WORKSPACE}/config"
    print_success "config/ 目录已删除"
else
    print_warning "config/ 目录不存在"
fi

# 3. 删除配置文件
print_step "删除配置文件..."
CONFIG_FILES=(
    "${WORKSPACE}/memory-config.json"
    "${WORKSPACE}/vector-index-config.json"
)

for file in "${CONFIG_FILES[@]}"; do
    if [ -f "$file" ]; then
        rm -f "$file"
        print_success "已删除：$file"
    fi
done

# 4. 删除向量索引（如果有）
print_step "删除向量索引..."
if [ -d "${WORKSPACE}/memory/vector_index" ]; then
    rm -rf "${WORKSPACE}/memory/vector_index"
    print_success "向量索引已删除"
else
    print_warning "向量索引不存在"
fi

# 5. 卸载 Python 包（可选）
echo ""
echo -n "是否要卸载 Python 依赖包 (chromadb, sentence-transformers)? [y/N]: "
read -r response
if [[ $response =~ ^[Yy]$ ]]; then
    print_step "卸载 Python 依赖..."
    pip3 uninstall -y chromadb sentence-transformers || true
    print_success "依赖已卸载"
fi

echo ""
echo "========================================"
print_success "卸载完成！"
echo "========================================"
echo ""
print_warning "注意：记忆数据库文件已保留在 memory/user_memory.db"
print_warning "如需完全清除，请手动删除该文件"
echo ""
