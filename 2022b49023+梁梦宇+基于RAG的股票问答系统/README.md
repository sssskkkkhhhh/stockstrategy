# 🤖 基于RAG技术的智能股票策略问答系统

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![Docker](https://img.shields.io/badge/Docker-20.10+-blue.svg)](https://www.docker.com/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

## 📋 项目简介

这是一个基于RAG（检索增强生成）技术的智能股票策略问答系统，能够理解自然语言问题，检索相关策略，并提供专业的投资建议。系统集成了实时股票数据、技术指标分析、K线形态识别等功能，为投资者提供智能化的投资决策支持。

## ✨ 核心特性

- **🧠 智能问答**: 基于RAG技术，支持自然语言查询股票策略相关问题
- **📊 实时数据**: 集成ClickHouse数据库，获取最新的股票数据和技术指标
- **🔍 语义检索**: 基于策略语义知识库，支持智能检索和匹配
- **📈 技术分析**: 支持100+种技术指标计算和K线形态识别
- **🎯 策略识别**: 内置10+种经典投资策略，支持策略信号生成
- **💬 多轮对话**: 基于Gradio的Web界面，支持上下文对话
- **📱 响应式设计**: 支持桌面端和移动端访问
- **🐳 容器化部署**: 完整的Docker支持，一键部署

## 🏗️ 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│                        用户界面层                            │
├─────────────────────────────────────────────────────────────┤
│  Web界面  │  移动端  │  API接口  │  管理后台  │
├─────────────────────────────────────────────────────────────┤
│                        业务逻辑层                            │
├─────────────────────────────────────────────────────────────┤
│  问答引擎  │  策略分析  │  数据计算  │  用户管理  │
├─────────────────────────────────────────────────────────────┤
│                        数据访问层                            │
├─────────────────────────────────────────────────────────────┤
│  ClickHouse  │  MySQL  │  Redis  │  FAISS  │
├─────────────────────────────────────────────────────────────┤
│                        基础设施层                            │
├─────────────────────────────────────────────────────────────┤
│  容器化  │  负载均衡  │  监控告警  │  日志系统  │
└─────────────────────────────────────────────────────────────┘
```

## 🚀 快速开始

### 环境要求

- Python 3.8+
- Docker 20.10+
- Docker Compose 2.0+
- 8GB+ 内存
- 100GB+ 存储空间

### 方式一：Docker部署（推荐）

1. **克隆项目**
```bash
git clone https://github.com/your-username/stock-rag-system.git
cd stock-rag-system
```

2. **启动服务**
```bash
docker-compose up -d
```

3. **访问系统**
- Web界面: http://localhost:7860
- 管理后台: http://localhost:3000 (Grafana)
- 监控面板: http://localhost:9090 (Prometheus)

### 方式二：本地开发

1. **创建虚拟环境**
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
venv\Scripts\activate  # Windows
```

2. **安装依赖**
```bash
pip install -r requirements.txt
```

3. **配置数据库**
```bash
# 启动MySQL和ClickHouse
docker-compose up -d mysql clickhouse redis
```

4. **初始化系统**
```bash
python RAG/main.py --mode build
```

5. **启动Web界面**
```bash
python RAG/main.py --mode web
```

## 📚 使用指南

### 支持的问题类型

#### 1. 策略查询
- "底部反转形态有哪些？"
- "MACD金叉策略怎么样？"
- "超卖反弹信号可靠吗？"

#### 2. 市场分析
- "当前市场情绪如何？"
- "最近有什么强势信号？"
- "整体市场趋势怎么样？"

#### 3. 策略比较
- "比较一下锤头反转和射击之星"
- "哪个策略更可靠？"
- "推荐一个短线策略"

#### 4. 具体股票
- "300750有什么信号？"
- "宁德时代适合买入吗？"

### 使用技巧

1. **自然语言提问**: 用日常语言描述你的需求
2. **具体化问题**: 越具体的问题，回答越准确
3. **结合标签**: 可以提到"短线"、"中线"、"强势"等标签
4. **多轮对话**: 可以基于前面的回答继续提问

## 🔧 技术实现

### 核心模块

1. **StrategyKnowledgeBuilder**: 策略知识库构建器
2. **StrategyRAGSystem**: RAG检索系统
3. **StrategyLLMExplainer**: LLM解释系统
4. **StrategyQAInterface**: Web交互界面

### 技术栈

- **后端框架**: Python 3.9, FastAPI
- **Web界面**: Gradio
- **向量模型**: sentence-transformers
- **向量索引**: FAISS
- **数据库**: ClickHouse, MySQL, Redis
- **容器化**: Docker, Docker Compose
- **监控**: Prometheus, Grafana

### 数据流程

```
用户问题 → 问题理解 → 语义检索 → 策略匹配 → 数据查询 → 结果生成 → 用户展示
    ↓         ↓         ↓         ↓         ↓         ↓
  自然语言   向量化    知识库    策略库    数据库    格式化
```

## 📊 策略类型

### 技术指标策略
- 超卖反弹策略
- 超买回调策略
- MACD金叉/死叉策略

### K线形态策略
- 锤头反转策略
- 射击之星策略
- 十字星反转策略

### 综合策略
- 突破动量策略
- 整理破位策略
- 放量突破策略

## 📁 项目结构

```
stock-rag-system/
├── RAG/                    # RAG问答系统核心
│   ├── main.py            # 主启动脚本
│   ├── strategy_rag_system.py      # RAG检索系统
│   ├── strategy_llm_explainer.py   # LLM解释系统
│   └── strategy_qa_interface.py    # Web交互界面
├── instock/               # 股票分析核心模块
│   ├── core/              # 核心算法
│   │   ├── strategy/      # 交易策略
│   │   ├── indicator/     # 技术指标
│   │   └── pattern/       # K线形态
│   └── clickhouse_job/    # 数据处理作业
├── history_data/          # 历史数据处理
├── bin/                   # 启动脚本
├── config/                # 配置文件
├── Dockerfile            # Docker构建文件
├── docker-compose.yml    # Docker编排文件
└── requirements.txt      # Python依赖
```

## 🔧 配置说明

### 环境变量

```bash
# 数据库配置
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_DATABASE=stock_rag
MYSQL_USER=root
MYSQL_PASSWORD=password

# ClickHouse配置
CLICKHOUSE_HOST=localhost
CLICKHOUSE_PORT=8123
CLICKHOUSE_DATABASE=stock_data

# Redis配置
REDIS_HOST=localhost
REDIS_PORT=6379

# 应用配置
APP_HOST=0.0.0.0
APP_PORT=7860
DEBUG=False
```

## 📈 性能指标

- **响应时间**: < 5秒（问答查询）
- **并发用户**: 100+ 用户同时在线
- **数据处理**: > 1000条记录/秒
- **系统可用性**: > 99.5%

## ⚠️ 风险提示

- 本系统仅供参考，不构成投资建议
- 股市有风险，投资需谨慎
- 请结合基本面分析进行综合判断
- 建议控制仓位，设置止损位

## 🤝 贡献指南

欢迎提交Issue和Pull Request！

1. Fork 本项目
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 打开 Pull Request

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情

## 📞 联系方式

- 项目主页: https://github.com/sssskkkkhhhh/stock-rag-system
- 问题反馈: https://github.com/sssskkkkhhhh/stock-rag-system/issues
- 邮箱: 2780411639@example.com

## 🙏 致谢

- [sentence-transformers](https://www.sbert.net/) - 语义向量模型
- [FAISS](https://github.com/facebookresearch/faiss) - 向量检索库
- [Gradio](https://gradio.app/) - Web界面框架
- [ClickHouse](https://clickhouse.com/) - 列式数据库
- [baostock](http://baostock.com/) - 股票数据源

---

**⭐ 如果这个项目对你有帮助，请给个Star支持一下！**
