# 🚀 快速开始指南

## 第一步：准备环境

### 系统要求
- **Windows 10/11**（WPF 用户界面）或 **Linux/macOS**（Python 后端）
- **Rust 1.70+**（用于编译搜索引擎）
- **Python 3.10+**（应用框架）
- **.NET 6+**（WPF UI 可选）

### 安装 Rust（如果没有）
```bash
# Windows/Linux/macOS
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh

# 验证安装
rustc --version
cargo --version
```

## 第二步：编译 Rust 搜索引擎

```bash
# 进入项目目录
cd C:\Users\yuwell\Desktop\DocFetcher

# 编译 Rust 索引器（发布版本）
cd docfetcher_rust
cargo build --release

# 验证编译成功
.\target\release\docfetcher-indexer --version
```

**预期输出**:
```
DocFetcher Rust Indexer v0.1.0
Built with Tantivy search engine
```

**编译时间**: 首次约 3-5 分钟（取决于网络）

## 第三步：设置 Python 环境

```bash
# 返回项目根目录
cd ..

# 创建虚拟环境
python -m venv venv

# 激活虚拟环境
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt
```

## 第四步：运行应用

### 方案 A：WPF 用户界面（推荐 Windows 用户）
```bash
# 确保 Rust 二进制在 PATH 中
# 编辑 WPF/PythonBridge.cs，设置正确的 Rust 二进制路径：
# SET_INDEXER_PATH: "C:\Users\yuwell\Desktop\DocFetcher\docfetcher_rust\target\release\docfetcher-indexer.exe"

# 在 Visual Studio 中打开
start WPF\file_content_search.sln

# 编译并运行
# Ctrl+F5
```

### 方案 B：Python 命令行（快速测试）
```bash
# 激活虚拟环境（如果还没有）
venv\Scripts\activate

# 运行 Python 应用
python docfetcher/app.py

# 或使用命令行工具
python docfetcher/cli.py --help
```

## 第五步：创建第一个索引

### 通过 WPF UI
1. 启动应用 → "Settings" 或 "Preferences"
2. 点击 "Add Index Directory" 按钮
3. 选择要索引的文件夹（例如 `C:\Users\yuwell\Documents`）
4. 点击 "Start Indexing"
5. 等待索引完成（查看进度条）

### 通过 Python CLI
```bash
# 添加索引目录
python docfetcher/cli.py --add-root "C:\Users\yuwell\Documents"

# 执行索引扫描
python docfetcher/cli.py --scan

# 执行搜索
python docfetcher/cli.py --search "关键词"
```

### 通过 JSON IPC（高级用户）
```bash
# 启动 Rust 索引器进程（后台）
# 或通过 Python Bridge 自动启动

# 发送 JSON 命令
echo '{"command":"add_root","path":"C:\\Users\\yuwell\\Documents"}' | .\docfetcher_rust\target\release\docfetcher-indexer.exe

# 执行扫描
echo '{"command":"scan_root","path":"C:\\Users\\yuwell\\Documents"}' | .\docfetcher_rust\target\release\docfetcher-indexer.exe
```

## 第六步：执行搜索

### UI 中搜索
1. 在搜索框中输入关键词
2. 按 Enter 或点击搜索按钮
3. 结果实时显示

### 命令行搜索
```bash
# 简单搜索
python docfetcher/cli.py --search "python"

# 高级搜索（短语）
python docfetcher/cli.py --search '"exact phrase"'

# AND 查询
python docfetcher/cli.py --search "python AND machine"

# OR 查询
python docfetcher/cli.py --search "python OR java"
```

## 性能测试

### 基准测试 1：索引速度
```bash
# 准备 1GB 测试数据
# 然后运行
time python docfetcher/cli.py --scan

# 预期结果
# Rust + Tantivy: ~5 分钟
# 比 SQLite 快 9 倍 ✅
```

### 基准测试 2：搜索速度
```bash
# 对 100 万文档执行 10 次搜索
python docfetcher/benchmark.py --documents 1000000 --queries 10

# 预期结果
# 简单查询: ~15ms
# 短语查询: ~35ms
# AND 查询: ~55ms
```

## 常见问题排查

### Q1: "找不到 docfetcher-indexer"
```bash
# 解决方案
# 1. 确认 Rust 编译成功
cargo build --release

# 2. 设置 PATH 环境变量
set PATH=%PATH%;C:\Users\yuwell\Desktop\DocFetcher\docfetcher_rust\target\release

# 3. 或在代码中使用完整路径
# cpp_bridge.py 第 10 行改为：
# INDEXER_PATH = r"C:\Users\yuwell\Desktop\DocFetcher\docfetcher_rust\target\release\docfetcher-indexer.exe"
```

### Q2: "Python 模块导入错误"
```bash
# 解决方案
# 1. 确保虚拟环境激活
venv\Scripts\activate

# 2. 重新安装依赖
pip install --upgrade pip
pip install -r requirements.txt

# 3. 检查 Python 版本
python --version
# 应该是 3.10 或更新
```

### Q3: "WPF 应用启动失败"
```bash
# 解决方案
# 1. 检查 .NET 版本
dotnet --version
# 应该是 6.0 或更新

# 2. 在 Visual Studio 中重新生成
# Build → Clean Solution
# Build → Build Solution

# 3. 检查 PythonBridge.cs 中的路径设置
# 确保指向正确的 Rust 二进制
```

### Q4: "索引很慢（没有性能提升）"
```bash
# 解决方案
# 1. 确认使用了 Rust 版本（不是 Python SQLite）
# 检查进程：Windows 任务管理器 → 看 "docfetcher-indexer" 进程

# 2. 确保编译了发布版本
cargo build --release  # 注意 --release 标志

# 3. 增加日志输出
RUST_LOG=debug python docfetcher/app.py

# 4. 检查硬盘性能（SSD vs HDD）
# Rust 在 SSD 上性能最好
```

### Q5: "内存占用过高"
```bash
# 解决方案
# 1. 减少索引目录范围
# 只索引必要的文件夹

# 2. 增大虚拟内存
# Windows: 控制面板 → 高级系统设置 → 性能选项 → 虚拟内存

# 3. 检查文件类型过滤
# 在 docfetcher_rust/src/extractor.rs 中排除不需要的格式
```

## 下一步操作

✅ **完成基本设置后**：

1. **配置索引目录**
   - 添加常用文件夹
   - 设置排除规则（.git, node_modules 等）

2. **优化搜索体验**
   - 学习高级查询语法
   - 创建搜索快捷方式

3. **启用自动更新**
   - 配置文件监控
   - 设置增量索引时间表

4. **集成到工作流**
   - 添加快捷键绑定
   - 配置右键菜单集成

## 文档导航

- **[PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md)** - 完整项目架构
- **[RUST_TANTIVY_GUIDE.md](RUST_TANTIVY_GUIDE.md)** - Rust 索引器详细指南
- **[README.md](README.md)** - 项目信息
- **[docfetcher_rust/README.md](docfetcher_rust/README.md)** - Rust 组件文档

## 获取帮助

```bash
# 查看 Rust 索引器帮助
./docfetcher_rust/target/release/docfetcher-indexer --help

# 查看 Python CLI 帮助
python docfetcher/cli.py --help

# 启用详细日志
RUST_LOG=trace python docfetcher/app.py
```

## 性能提示

### ⚡ 优化索引速度
- 使用 SSD 硬盘（NVMe 最佳）
- 增加 RAM（16GB+ 推荐）
- 启用硬件加速（如支持）

### 🔍 优化搜索速度
- 使用具体的关键词（避免单字符查询）
- 利用短语搜索（`"exact phrase"`）
- 使用过滤器缩小搜索范围

### 💾 减少磁盘占用
- 排除二进制文件（.exe, .dll, .so）
- 排除缓存目录（.cache, node_modules）
- 只索引文本文件

---

**🎉 恭喜！** 你已成功安装和配置 DocFetcher。  
现在开始索引和搜索吧！

**有问题？** 查看 [RUST_TANTIVY_GUIDE.md](RUST_TANTIVY_GUIDE.md) 中的常见问题部分。

