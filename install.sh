#!/bin/bash
# OpenClaw Memory Plugin 安装脚本
# 版本：1.0.0
# 作者：Captain & Jacky

set -e  # 遇到错误立即退出

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 打印函数
print_step() {
    echo -e "${BLUE}==>${NC} $1"
}

print_success() {
    echo -e "${GREEN}✅${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}⚠️${NC} $1"
}

print_error() {
    echo -e "${RED}❌${NC} $1"
}

# 开始安装
echo "========================================"
echo "  🧠 Nexus Mind 安装脚本"
echo "  Where Intelligence Connects"
echo "  版本：1.0.0"
echo "  作者：Captain & Jacky"
echo "========================================"
echo ""

# 1. 检查 Python 版本
print_step "检查 Python 版本..."
if command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 --version)
    print_success "已安装 $PYTHON_VERSION"
else
    print_error "未找到 Python3，请先安装 Python 3.8+"
    exit 1
fi

# 2. 检查 pip
print_step "检查 pip..."
if command -v pip3 &> /dev/null; then
    PIP_VERSION=$(pip3 --version)
    print_success "已安装 pip3"
else
    print_warning "未找到 pip3，尝试使用 pip..."
    if command -v pip &> /dev/null; then
        alias pip3=pip
    else
        print_error "未找到 pip，请先安装 pip"
        exit 1
    fi
fi

# 3. 安装依赖
print_step "安装 Python 依赖..."
echo "  - chromadb>=1.5.0"
echo "  - sentence-transformers>=2.0.0"
echo ""

pip3 install --break-system-packages chromadb sentence-transformers

print_success "依赖安装完成"

# 4. 复制文件
print_step "复制插件文件..."

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
WORKSPACE="${HOME}/.openclaw/workspace"

# 复制 memory 目录
if [ -d "${SCRIPT_DIR}/memory" ]; then
    cp -r "${SCRIPT_DIR}/memory" "${WORKSPACE}/"
    print_success "memory/ 目录已复制"
else
    print_warning "memory/ 目录不存在"
fi

# 复制 config 目录
if [ -d "${SCRIPT_DIR}/config" ]; then
    cp -r "${SCRIPT_DIR}/config" "${WORKSPACE}/"
    print_success "config/ 目录已复制"
else
    print_warning "config/ 目录不存在"
fi

# 复制 scripts 目录
if [ -d "${SCRIPT_DIR}/scripts" ]; then
    cp -r "${SCRIPT_DIR}/scripts" "${WORKSPACE}/"
    print_success "scripts/ 目录已复制"
else
    print_warning "scripts/ 目录不存在"
fi

# 5. 初始化配置
print_step "初始化配置..."

CONFIG_FILE="${WORKSPACE}/memory-config.json"
if [ ! -f "${CONFIG_FILE}" ]; then
    if [ -f "${SCRIPT_DIR}/config/memory-config.example.json" ]; then
        cp "${SCRIPT_DIR}/config/memory-config.example.json" "${CONFIG_FILE}"
        print_success "配置文件已创建：${CONFIG_FILE}"
    else
        print_warning "配置模板不存在，请手动创建配置文件"
    fi
else
    print_warning "配置文件已存在，跳过创建"
fi

# 6. 验证安装
print_step "验证安装..."
echo ""

cd "${WORKSPACE}"

# 测试导入
if python3 -c "from memory.user_memory import get_memory" 2>/dev/null; then
    print_success "记忆系统模块导入成功"
else
    print_error "记忆系统模块导入失败"
    exit 1
fi

if python3 -c "from memory.priority_scheduler import get_scheduler" 2>/dev/null; then
    print_success "调度器模块导入成功"
else
    print_error "调度器模块导入失败"
    exit 1
fi

if python3 -c "from memory.vector_index import VectorIndex" 2>/dev/null; then
    print_success "向量索引器模块导入成功"
else
    print_error "向量索引器模块导入失败"
    exit 1
fi

# 7. 完成
echo ""
echo "========================================"
print_success "安装完成！"
echo "========================================"
echo ""
echo "📚 下一步:"
echo "  1. 查看使用文档：docs/usage.md"
echo "  2. 查看配置文档：docs/configuration.md"
echo "  3. 运行测试：python3 scripts/test_installation.py"
echo ""
echo "⚙️  配置文件位置:"
echo "  ${CONFIG_FILE}"
echo ""
echo "🎉 开始使用三引擎记忆系统吧！"
echo ""
