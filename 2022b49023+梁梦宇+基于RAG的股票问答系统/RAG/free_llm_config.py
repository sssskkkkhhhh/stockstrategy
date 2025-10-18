#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
免费LLM模型配置
支持多种免费LLM服务
"""

import os
from typing import Dict, Optional

class FreeLLMConfig:
    """免费LLM配置管理"""
    
    def __init__(self):
        self.configs = {
            # Ollama 本地模型
            "ollama": {
                "base_url": "http://localhost:11434/v1",
                "api_key": "ollama",  # Ollama不需要真实API key
                "model": "llama2:7b",
                "description": "本地Ollama模型，完全免费",
                "setup": "安装: curl -fsSL https://ollama.ai/install.sh | sh\n启动: ollama serve\n下载模型: ollama pull llama2"
            },
            
            # Groq 免费服务
            "groq": {
                "base_url": "https://api.groq.com/openai/v1",
                "api_key": os.getenv("GROQ_API_KEY", ""),
                "model": "llama2-70b-4096",
                "description": "Groq快速推理，免费额度充足",
                "setup": "注册: https://console.groq.com/\n获取API Key并设置环境变量: export GROQ_API_KEY=your_key"
            },
            
            # Together AI 免费服务
            "together": {
                "base_url": "https://api.together.xyz/v1",
                "api_key": os.getenv("TOGETHER_API_KEY", ""),
                "model": "meta-llama/Llama-2-7b-chat-hf",
                "description": "Together AI开源模型集合",
                "setup": "注册: https://together.ai/\n获取API Key并设置环境变量: export TOGETHER_API_KEY=your_key"
            },
            
            # DeepSeek 免费服务
            "deepseek": {
                "base_url": "https://api.deepseek.com/v1",
                "api_key": os.getenv("DEEPSEEK_API_KEY", ""),
                "model": "deepseek-chat",
                "description": "DeepSeek中文理解优秀",
                "setup": "注册: https://platform.deepseek.com/\n获取API Key并设置环境变量: export DEEPSEEK_API_KEY=your_key"
            }
        }
    
    def get_config(self, provider: str) -> Optional[Dict]:
        """获取指定提供商的配置"""
        return self.configs.get(provider)
    
    def get_available_providers(self) -> list:
        """获取可用的提供商列表"""
        available = []
        for provider, config in self.configs.items():
            if provider == "ollama":
                available.append(provider)  # Ollama总是可用（如果安装了）
            elif config["api_key"]:
                available.append(provider)
        return available
    
    def print_setup_guide(self):
        """打印设置指南"""
        print("=" * 80)
        print("免费LLM模型设置指南")
        print("=" * 80)
        
        for provider, config in self.configs.items():
            print(f"\n🔧 {provider.upper()}:")
            print(f"   描述: {config['description']}")
            print(f"   设置步骤:")
            for line in config['setup'].split('\n'):
                print(f"     {line}")
            print(f"   API URL: {config['base_url']}")
            print(f"   模型: {config['model']}")

def test_llm_connection(provider: str) -> bool:
    """测试LLM连接"""
    try:
        import openai
        from free_llm_config import FreeLLMConfig
        
        config_manager = FreeLLMConfig()
        config = config_manager.get_config(provider)
        
        if not config:
            print(f"❌ 不支持的提供商: {provider}")
            return False
        
        # 创建客户端
        client = openai.OpenAI(
            base_url=config["base_url"],
            api_key=config["api_key"]
        )
        
        # 测试请求
        response = client.chat.completions.create(
            model=config["model"],
            messages=[{"role": "user", "content": "你好，请简单介绍一下自己"}],
            max_tokens=100
        )
        
        print(f"✅ {provider} 连接成功!")
        print(f"   响应: {response.choices[0].message.content[:100]}...")
        return True
        
    except Exception as e:
        print(f"❌ {provider} 连接失败: {e}")
        return False

if __name__ == "__main__":
    config_manager = FreeLLMConfig()
    config_manager.print_setup_guide()
    
    print(f"\n📊 当前可用提供商:")
    available = config_manager.get_available_providers()
    if available:
        for provider in available:
            print(f"   ✅ {provider}")
    else:
        print("   ⚠️  暂无可用提供商，请按照上述指南设置")
