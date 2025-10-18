# Git 上传前检查清单

## ✅ 上传前必须检查的项目

### 1. 配置文件检查

- [ ] 确认 `.gitignore` 已更新（包含所有敏感配置）
- [ ] 确认 `RAG/config.py` 已被 git 忽略
- [ ] 确认 `history_data/db_engine.py` 已被 git 忽略
- [ ] 已创建 `RAG/config.example.py` 示例文件
- [ ] 已创建 `history_data/db_engine.example.py` 示例文件
- [ ] 已创建 `SETUP_CONFIG_GUIDE.md` 配置说明文档

### 2. 敏感文件检查

运行以下命令检查是否有敏感文件将被提交：

```bash
# 查看将要提交的文件
git status

# 搜索可能包含密码的文件
git grep -i "password.*=.*['\"]" -- "*.py"

# 搜索可能包含 API key 的文件
git grep -i "api.*key.*=.*['\"]" -- "*.py"
```

确认以下文件**不在**待提交列表中：
- [ ] `RAG/config.py`
- [ ] `history_data/db_engine.py`
- [ ] `user_memory.db`
- [ ] `*.log` 文件
- [ ] `*.pkl` / `*.faiss` 模型文件
- [ ] `rag_stock_llm/` 虚拟环境目录
- [ ] `history_data/history_stock_data/` 数据目录
- [ ] `history_data/agg_data/*.csv` 数据文件

### 3. 示例文件检查

确认以下示例文件**在**待提交列表中：
- [ ] `RAG/config.example.py`
- [ ] `history_data/db_engine.example.py`
- [ ] `SETUP_CONFIG_GUIDE.md`
- [ ] `GIT_UPLOAD_CHECKLIST.md`
- [ ] `.gitignore` (已更新)

### 4. 文档检查

- [ ] `README.md` 已更新
- [ ] 项目说明完整
- [ ] 安装步骤清晰
- [ ] 配置说明准确

### 5. 代码质量检查

- [ ] 移除调试代码和 print 语句（非必要的）
- [ ] 移除注释掉的代码
- [ ] 代码格式规范
- [ ] 重要功能有注释说明

## 🔍 Git 上传命令

### 方式 1: 标准上传流程

```bash
# 1. 查看当前状态
git status

# 2. 添加所有修改的文件（.gitignore 会自动过滤）
git add .

# 3. 查看将要提交的文件（再次确认）
git status

# 4. 提交更改
git commit -m "Initial commit: 智能股票策略问答系统"

# 5. 添加远程仓库（首次）
git remote add origin <your-repository-url>

# 6. 推送到远程仓库
git push -u origin main
# 或者如果是 master 分支：
# git push -u origin master
```

### 方式 2: 检查后上传

```bash
# 1. 查看将要被忽略的文件
git status --ignored

# 2. 查看将要提交的文件差异
git diff --cached

# 3. 确认无误后提交
git commit -m "描述你的更改"

# 4. 推送
git push
```

## 🚨 如果不小心提交了敏感信息

### 立即处理步骤：

```bash
# 1. 从 Git 历史中移除敏感文件（使用 filter-repo）
# 安装 git-filter-repo:
pip install git-filter-repo

# 2. 移除特定文件
git filter-repo --path RAG/config.py --invert-paths
git filter-repo --path history_data/db_engine.py --invert-paths

# 3. 强制推送（⚠️ 危险操作，会重写历史）
git push origin --force --all

# 4. 立即更改所有暴露的密码！
```

### 预防措施：

1. **在 `.git/hooks/pre-commit` 中添加检查脚本**
   ```bash
   #!/bin/sh
   # 检查是否包含敏感信息
   if git diff --cached --name-only | grep -E "RAG/config.py|history_data/db_engine.py"; then
       echo "❌ 错误：正在尝试提交敏感配置文件！"
       exit 1
   fi
   ```

2. **使用 git-secrets 工具**
   ```bash
   # 安装
   git secrets --install
   
   # 添加密码检测规则
   git secrets --add 'password.*=.*["\'].*["\']'
   git secrets --add 'api.*key.*=.*["\'].*["\']'
   ```

## 📊 最终检查命令

在上传前运行这个完整检查：

```bash
# Windows PowerShell:
Write-Host "=== Git 上传前检查 ===" -ForegroundColor Green
Write-Host "1. 检查 git 状态..." -ForegroundColor Yellow
git status

Write-Host "`n2. 检查敏感文件是否被忽略..." -ForegroundColor Yellow
if (Test-Path "RAG/config.py") {
    git check-ignore RAG/config.py
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✅ RAG/config.py 已被忽略" -ForegroundColor Green
    } else {
        Write-Host "❌ RAG/config.py 未被忽略！" -ForegroundColor Red
    }
}

if (Test-Path "history_data/db_engine.py") {
    git check-ignore history_data/db_engine.py
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✅ history_data/db_engine.py 已被忽略" -ForegroundColor Green
    } else {
        Write-Host "❌ history_data/db_engine.py 未被忽略！" -ForegroundColor Red
    }
}

Write-Host "`n3. 检查示例文件是否存在..." -ForegroundColor Yellow
if (Test-Path "RAG/config.example.py") {
    Write-Host "✅ RAG/config.example.py 存在" -ForegroundColor Green
} else {
    Write-Host "❌ RAG/config.example.py 不存在" -ForegroundColor Red
}

if (Test-Path "history_data/db_engine.example.py") {
    Write-Host "✅ history_data/db_engine.example.py 存在" -ForegroundColor Green
} else {
    Write-Host "❌ history_data/db_engine.example.py 不存在" -ForegroundColor Red
}

Write-Host "`n=== 检查完成 ===" -ForegroundColor Green
```

```bash
# Linux/Mac Bash:
echo "=== Git 上传前检查 ==="
echo "1. 检查 git 状态..."
git status

echo -e "\n2. 检查敏感文件是否被忽略..."
if [ -f "RAG/config.py" ]; then
    if git check-ignore RAG/config.py > /dev/null 2>&1; then
        echo "✅ RAG/config.py 已被忽略"
    else
        echo "❌ RAG/config.py 未被忽略！"
    fi
fi

if [ -f "history_data/db_engine.py" ]; then
    if git check-ignore history_data/db_engine.py > /dev/null 2>&1; then
        echo "✅ history_data/db_engine.py 已被忽略"
    else
        echo "❌ history_data/db_engine.py 未被忽略！"
    fi
fi

echo -e "\n3. 检查示例文件是否存在..."
[ -f "RAG/config.example.py" ] && echo "✅ RAG/config.example.py 存在" || echo "❌ RAG/config.example.py 不存在"
[ -f "history_data/db_engine.example.py" ] && echo "✅ history_data/db_engine.example.py 存在" || echo "❌ history_data/db_engine.example.py 不存在"

echo -e "\n=== 检查完成 ==="
```

## 📝 提交信息建议

好的提交信息示例：
```
feat: 实现基于 RAG 的股票策略问答系统

- 实现策略知识库构建和向量化存储
- 集成 LLM 进行自然语言问答
- 添加用户权限管理和历史记录功能
- 配置 ClickHouse 进行历史数据存储
- 完善文档和配置示例
```

## ✨ 完成！

确认所有检查项都通过后，就可以安全地上传到 Git 了！

---

**重要提醒：**
- ⚠️ 上传前务必完成所有检查项
- ⚠️ 确保所有密码和敏感信息已从代码中移除
- ⚠️ 如有疑问，请再次检查 `.gitignore` 文件

