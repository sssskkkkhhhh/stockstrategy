# 项目配置指南

## 📋 配置文件说明

本项目包含一些敏感配置文件，这些文件已被添加到 `.gitignore` 中，不会上传到 Git 仓库。

### 需要配置的文件

#### 1. RAG/config.py
存放系统配置和管理员权限配置。

**设置步骤：**
```bash
# 复制示例文件
cp RAG/config.example.py RAG/config.py

# 编辑配置文件，修改以下内容：
# - ADMIN_USER_IDS: 管理员用户ID列表
# - MYSQL_PASSWORD: MySQL 数据库密码
# - 其他数据库连接信息
```

#### 2. history_data/db_engine.py
存放数据库连接配置（MySQL 和 ClickHouse）。

**设置步骤：**
```bash
# 复制示例文件
cp history_data/db_engine.example.py history_data/db_engine.py

# 编辑配置文件，修改以下内容：
# - DB_CONFIG: MySQL 连接配置和密码
# - CLICKHOUSE_CONFIG: ClickHouse 连接配置、IP 地址和密码
```

## 🔒 敏感信息保护

以下文件类型已被 `.gitignore` 排除，不会上传到 Git：

- **配置文件**: `RAG/config.py`, `history_data/db_engine.py`
- **数据库文件**: `*.db`, `*.sqlite`, `*.sqlite3`
- **日志文件**: `*.log`
- **数据文件**: `*.csv`, `*.xlsx`, `history_stock_data/`
- **模型文件**: `*.pkl`, `*.faiss`, `*.model`
- **虚拟环境**: `rag_stock_llm/`, `venv/`, `env/`
- **缓存文件**: `__pycache__/`, `*.pyc`, `cache/`

## 🚀 首次部署步骤

### 1. 克隆项目
```bash
git clone <your-repository-url>
cd 2022b49023+梁梦宇+基于RAG的股票问答系统
```

### 2. 创建虚拟环境
```bash
python -m venv rag_stock_llm
# Windows:
rag_stock_llm\Scripts\activate
# Linux/Mac:
source rag_stock_llm/bin/activate
```

### 3. 安装依赖
```bash
pip install -r requirements.txt
```

### 4. 配置敏感文件
```bash
# 复制配置文件模板
cp RAG/config.example.py RAG/config.py
cp history_data/db_engine.example.py history_data/db_engine.py

# 使用文本编辑器修改配置文件，填入真实的数据库密码和连接信息
```

### 5. 初始化数据库
```bash
# 运行数据库初始化脚本
# MySQL:
mysql -u root -p < sql/init.sql

# ClickHouse: 运行相关初始化代码
```

### 6. 运行项目
```bash
# Linux/Mac:
bash run.sh

# Windows:
python RAG/main.py
```

## 📝 环境变量方式（推荐）

除了直接修改配置文件，也可以使用环境变量：

### Windows (PowerShell):
```powershell
$env:MYSQL_PASSWORD="your_password"
$env:CLICKHOUSE_PASSWORD="your_password"
```

### Linux/Mac (Bash):
```bash
export MYSQL_PASSWORD="your_password"
export CLICKHOUSE_PASSWORD="your_password"
```

### 使用 .env 文件（开发环境）:
```bash
# 创建 .env 文件（已在 .gitignore 中）
MYSQL_PASSWORD=your_password
CLICKHOUSE_HOST=your_host
CLICKHOUSE_PASSWORD=your_password
```

## ⚠️ 安全提示

1. **永远不要**将包含真实密码的配置文件上传到 Git
2. **永远不要**在代码中硬编码密码
3. 使用强密码，定期更换
4. 生产环境建议使用环境变量或密钥管理服务
5. 如果不小心提交了敏感信息，请立即：
   - 更改所有相关密码
   - 使用 `git filter-branch` 或 `git filter-repo` 从历史中删除敏感信息
   - 强制推送新的历史记录

## 📧 联系方式

如有配置问题，请联系：
- 学号: 2022b49023
- 姓名: 梁梦宇

