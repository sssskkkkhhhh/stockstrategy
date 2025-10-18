#!/bin/bash

# 策略RAG问答系统运行脚本

echo "启动策略RAG问答系统..."

# 检查Python环境
if ! command -v python3 &> /dev/null; then
    echo "Python3 未安装"
    exit 1
fi

# 检查依赖包
python3 -c "
try:
    import sentence_transformers, faiss, gradio, pandas, numpy
    print('依赖包检查通过')
except ImportError as e:
    print(f'缺少依赖包: {e}')
    exit(1)
"

# 启动系统
echo "启动Web服务..."
python3 main.py --mode web --port 7860

echo "系统已启动"
echo "访问地址: http://localhost:7860"