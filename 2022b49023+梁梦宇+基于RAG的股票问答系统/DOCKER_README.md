# 基于RAG技术的智能股票策略问答系统

## 🚀 快速开始

### Docker部署（推荐）

```bash
# 1. 克隆项目
git clone https://github.com/your-username/stock-rag-system.git
cd stock-rag-system

# 2. 启动服务
docker-compose up -d

# 3. 访问系统
# Web界面: http://localhost:7860
# 管理后台: http://localhost:3000 (Grafana)
# 监控面板: http://localhost:9090 (Prometheus)
```

### 本地开发

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 启动数据库
docker-compose up -d mysql clickhouse redis

# 3. 初始化系统
python RAG/main.py --mode build

# 4. 启动Web界面
python RAG/main.py --mode web
```

## 📋 系统特性

- **🧠 智能问答**: 基于RAG技术，支持自然语言查询股票策略相关问题
- **📊 实时数据**: 集成ClickHouse数据库，获取最新的股票数据和技术指标
- **🔍 语义检索**: 基于策略语义知识库，支持智能检索和匹配
- **📈 技术分析**: 支持100+种技术指标计算和K线形态识别
- **🎯 策略识别**: 内置10+种经典投资策略，支持策略信号生成
- **💬 多轮对话**: 基于Gradio的Web界面，支持上下文对话

## ⚠️ 风险提示

- 本系统仅供参考，不构成投资建议
- 股市有风险，投资需谨慎
- 请结合基本面分析进行综合判断

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情

