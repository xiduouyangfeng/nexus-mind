#!/bin/bash
#
# OpenClaw Memory System - 安装脚本
# 用法: ./install.sh [目标工作目录]
#

set -e

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
log_info()  { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn()  { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET="${1:-${OPENCLAW_WORKSPACE:-}}"

if [ -z "$TARGET" ]; then
    log_error "请指定目标 OpenClaw 工作目录"
    echo "用法: $0 /path/to/openclaw/workspace"
    exit 1
fi
mkdir -p "$TARGET"

echo ""
echo "╔═══════════════════════════════════════════╗"
echo "║  OpenClaw Memory System - 安装向导       ║"
echo "╚═══════════════════════════════════════════╝"
echo ""
log_info "目标: $TARGET"

# 1. 创建数据目录
log_info "创建数据目录..."
mkdir -p "$TARGET/data"/{memories,sessions,vector_index,daily-brief,long_term,profile}
mkdir -p "$TARGET/config"

# 2. 复制源代码
log_info "复制内存系统代码..."
MEM_TARGET="$TARGET/memory_system"
mkdir -p "$MEM_TARGET/extractor"
if [ -d "$SCRIPT_DIR/src" ]; then
    cp -r "$SCRIPT_DIR/src/"* "$MEM_TARGET/" 2>/dev/null || true
fi
log_info "代码已复制到: $MEM_TARGET"

# 3. 生成配置
log_info "生成配置..."
CONFIG="$TARGET/config/memory_config.yaml"
if [ ! -f "$CONFIG" ]; then
    if [ -f "$SCRIPT_DIR/config/config.example.yaml" ]; then
        sed "s|\${OPENCLAW_WORKSPACE}|$TARGET|g" \
            "$SCRIPT_DIR/config/config.example.yaml" > "$CONFIG"
    else
        cat > "$CONFIG" << YAMLEOF
workspace: "$TARGET"
memory:
  db_path: "$TARGET/data/memories/user_memory.db"
  sanitize_enabled: true
  auto_deposit: true
  deposit_threshold: 0.45
  max_memories_per_query: 20
  default_hours: 48
vector_index:
  enabled: true
  model_name: "paraphrase-multilingual-MiniLM-L12-v2"
  collection_name: "memory_index"
  persist_directory: "$TARGET/data/vector_index"
  cache_enabled: true
  search_limit_multiplier: 2
scheduler:
  enabled: true
  confidence_threshold: 0.6
  enable_classification: true
  enable_routing: true
  log_decisions: true
performance:
  timeout_seconds: 30
  enable_caching: true
  batch_vectorization: true
gep_integration:
  enabled: false
  gep_config_path: ""
YAMLEOF
    fi
    log_info "配置: $CONFIG"
else
    log_warn "配置已存在，跳过"
fi

# 4. 初始化数据库
log_info "初始化 SQLite..."
DB="$TARGET/data/memories/user_memory.db"
if [ ! -f "$DB" ]; then
    python3 -c "
import sqlite3, os
os.makedirs(os.path.dirname('$DB'), exist_ok=True)
c = sqlite3.connect('$DB')
c.executescript('''CREATE TABLE IF NOT EXISTS user_memories (id INTEGER PRIMARY KEY,user_id TEXT NOT NULL,role TEXT NOT NULL,content TEXT NOT NULL,timestamp REAL NOT NULL,keywords TEXT DEFAULT \"[]\");CREATE TABLE IF NOT EXISTS user_profiles (id INTEGER PRIMARY KEY,user_id TEXT UNIQUE,profile_json TEXT NOT NULL,updated_at REAL NOT NULL);CREATE INDEX IF NOT EXISTS idx_user_memories_user ON user_memories(user_id);CREATE INDEX IF NOT EXISTS idx_user_memories_time ON user_memories(timestamp);''')
c.commit(); c.close()
print('OK')
" 2>/dev/null || log_warn "需要 Python3+sqlite3"
    log_info "数据库: $DB"
else
    log_warn "数据库已存在"
fi

echo ""
echo "╔═══════════════════════════════════════════╗"
echo "║  ✅ Memory System 安装完成               ║"
echo "╚═══════════════════════════════════════════╝"
echo ""
log_info "配置文件: $CONFIG"
log_info "数据库:    $DB"
echo ""
log_info "下一步: pip install chromadb sentence-transformers pyyaml"
