#!/bin/bash

# 策略RAG问答系统安装脚本

echo "安装策略RAG问答系统..."

# 检查Python版本
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "Python版本: $python_version"

# 安装依赖包
echo "安装依赖包..."
pip3 install sentence-transformers faiss-cpu gradio pandas numpy

# 检查安装结果
echo "检查安装结果..."
python3 -c "
import sentence_transformers
import faiss
import gradio
import pandas
import numpy
print('所有依赖包安装成功')
"

# 创建必要目录
echo "�� 创建必要目录..."
mkdir -p logs
mkdir -p data
mkdir -p models

# 设置权限
chmod +x main.py

echo "安装完成！"
echo "运行命令: python3 main.py"
echo "Web界面: http://localhost:7861"