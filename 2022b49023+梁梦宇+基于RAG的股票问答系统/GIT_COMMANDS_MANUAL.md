# Git 上传手动操作指南

由于自动化脚本可能遇到编码问题，这里提供手动执行的命令步骤。

## 🎯 方式一：使用命令提示符（CMD）

**打开 CMD（不是 PowerShell）**，然后按顺序执行以下命令：

### 步骤 1：进入项目目录
```cmd
cd "C:\Users\Administrator\Desktop\2022b49023+梁梦宇+基于RAG的股票问答系统"
```

### 步骤 2：检查 Git 状态
```cmd
git status
```
**重要提示**: 确认 `RAG\config.py` 和 `history_data\db_engine.py` **不在**列表中！

### 步骤 3：验证敏感文件已被忽略（可选但建议）
```cmd
git check-ignore RAG\config.py
git check-ignore history_data\db_engine.py
```
如果这两个命令输出文件路径，说明已被正确忽略。

### 步骤 4：添加所有文件
```cmd
git add .
```

### 步骤 5：再次检查状态
```cmd
git status
```
**再次确认**: 敏感文件不在将要提交的列表中。

### 步骤 6：提交更改
```cmd
git commit -m "feat: 添加配置文件保护和示例模板"
```

### 步骤 7：检查远程仓库（首次上传需要）
```cmd
git remote -v
```

如果没有输出，需要添加远程仓库：
```cmd
git remote add origin https://github.com/你的用户名/你的仓库名.git
```
或：
```cmd
git remote add origin git@github.com:你的用户名/你的仓库名.git
```

### 步骤 8：推送到远程仓库
```cmd
git push -u origin main
```
或者如果你的默认分支是 master：
```cmd
git push -u origin master
```

---

## 🎯 方式二：使用 Git Bash（推荐）

**打开 Git Bash**，然后执行：

```bash
# 1. 进入项目目录
cd "/c/Users/Administrator/Desktop/2022b49023+梁梦宇+基于RAG的股票问答系统"

# 2. 检查状态
git status

# 3. 验证敏感文件已被忽略
git check-ignore RAG/config.py
git check-ignore history_data/db_engine.py

# 4. 添加文件
git add .

# 5. 再次检查
git status

# 6. 提交
git commit -m "feat: 添加配置文件保护和示例模板

- 更新 .gitignore 排除敏感配置文件
- 添加配置文件示例模板
- 添加项目配置指南和上传检查清单"

# 7. 检查远程仓库
git remote -v

# 如果没有远程仓库，添加一个：
# git remote add origin <你的仓库地址>

# 8. 推送
git push -u origin main
# 或
# git push -u origin master
```

---

## 🎯 方式三：使用 VSCode 内置 Git

如果你使用 VSCode：

1. **打开源代码管理面板**（Ctrl+Shift+G）

2. **查看更改列表**
   - 确认 `RAG/config.py` 和 `history_data/db_engine.py` **不在**列表中
   - 应该看到：
     - `.gitignore`（已修改）
     - `RAG/config.example.py`（新文件）
     - `history_data/db_engine.example.py`（新文件）
     - `SETUP_CONFIG_GUIDE.md`（新文件）
     - `GIT_UPLOAD_CHECKLIST.md`（新文件）
     - 其他辅助文件

3. **暂存所有更改**
   - 点击更改旁边的 "+" 号，或点击顶部的 "全部暂存"

4. **输入提交消息**
   ```
   feat: 添加配置文件保护和示例模板

   - 更新 .gitignore 排除敏感配置文件
   - 添加配置文件示例模板
   - 添加项目配置指南和上传检查清单
   ```

5. **提交**
   - 点击 "提交" 按钮（✓）

6. **推送**
   - 点击 "..." 菜单 → "推送"
   - 如果是首次推送，可能需要设置上游分支

---

## ⚠️ 安全检查清单

在执行 `git push` 之前，**务必确认**：

- [ ] `RAG\config.py` 不在待提交列表中
- [ ] `history_data\db_engine.py` 不在待提交列表中
- [ ] `user_memory.db` 不在待提交列表中
- [ ] `*.log` 文件不在待提交列表中
- [ ] `rag_stock_llm\` 虚拟环境目录不在待提交列表中
- [ ] `RAG\config.example.py` **在**待提交列表中
- [ ] `history_data\db_engine.example.py` **在**待提交列表中
- [ ] `.gitignore` 已更新

---

## 🔍 如何检查是否安全

### 方法 1：使用 git status
```cmd
git status
```
查看输出，确认敏感文件不在 "Changes to be committed" 或 "Untracked files" 中。

### 方法 2：使用 git check-ignore
```cmd
git check-ignore RAG\config.py
```
如果输出文件路径，说明已被忽略（安全）。
如果没有输出，说明未被忽略（危险！）。

### 方法 3：使用 git ls-files
```cmd
git ls-files | findstr config.py
```
应该只看到 `RAG/config.example.py`，不应该有 `RAG/config.py`。

---

## 🚨 如果遇到问题

### 问题 1：找不到 git 命令
**解决方案**: 安装 Git for Windows
- 下载: https://git-scm.com/download/win
- 安装后重启命令行

### 问题 2：推送失败（需要身份验证）
**解决方案**: 配置 Git 凭据
```cmd
git config --global user.name "你的姓名"
git config --global user.email "你的邮箱"
```

### 问题 3：推送被拒绝（no upstream branch）
**解决方案**: 设置上游分支
```cmd
git push -u origin main
```
或
```cmd
git push -u origin master
```

### 问题 4：不小心添加了敏感文件
**解决方案**: 从暂存区移除
```cmd
git reset HEAD RAG\config.py
```

---

## 📞 需要帮助？

如果遇到其他问题：
1. 查看错误信息
2. 检查 Git 配置
3. 确认远程仓库地址正确
4. 检查网络连接

---

**祝上传顺利！🎉**

