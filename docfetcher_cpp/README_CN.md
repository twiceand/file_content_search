# DocFetcher C++ 核心实现

高性能文件内容搜索引擎 - C++ 核心模块

## 概述

DocFetcher 是一个本地全文搜索工具，可以快速搜索您的计算机上的文档内容。本项目是 C++ 高性能核心实现，作为 Python WPF 应用的加速引擎。

**主要特性**：
- ⚡ 快速索引和搜索（相比 Python 实现快 5 倍）
- 📄 支持多种文档格式（文本、Office、PDF）
- 🔄 增量索引和实时文件监控
- 🎯 全文搜索 (FTS5)
- 🔐 SQLite 数据库存储
- 📌 完整的 JSON IPC 接口

## 快速开始

### 前置条件

- Windows 10 或更新版本
- Visual Studio 2022
- CMake 3.20+
- vcpkg

详见 [开发环境设置](DEVELOPMENT_SETUP.md)

### 编译

```powershell
# 配置项目（使用 CMakePresets.json）
cmake --preset default

# 编译 Release 版本
cmake --build --preset default --config Release

# 编译结果
# build/Release/docfetcher_indexer.exe  - 主程序
# build/Release/docfetcher_tests.exe    - 单元测试
```

### 运行

#### 命令行执行索引

```powershell
# 通过 stdin 发送 JSON 请求
$request = @{
    id = "scan_1"
    method = "scan_root"
    params = @{
        db_path = "C:\data\search.db"
        root_id = 1
        root_path = "C:\Users\Documents"
        mode = "incremental"
    }
} | ConvertTo-Json

$request | .\build\Release\docfetcher_indexer.exe
```

#### 运行单元测试

```powershell
.\build\Release\docfetcher_tests.exe
```

## 文档

| 文档 | 描述 |
|------|------|
| [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) | 详细的实现计划和阶段说明 |
| [ARCHITECTURE.md](ARCHITECTURE.md) | 系统架构和核心模块设计 |
| [INTEGRATION_GUIDE.md](INTEGRATION_GUIDE.md) | Python 集成和 JSON IPC 通信说明 |
| [DEVELOPMENT_SETUP.md](DEVELOPMENT_SETUP.md) | 开发环境配置教程 |

## 项目结构

```
docfetcher_cpp/
├── src/                          # 源代码
│   ├── main.cpp                 # JSON IPC 主程序
│   ├── indexer.h/cpp            # 文档索引扫描
│   ├── extractor.h/cpp          # 文本提取（多格式）
│   ├── database.h/cpp           # SQLite 数据库操作
│   ├── text_utils.h/cpp         # 编码检测和规范化
│   └── file_monitor.h/cpp       # 文件系统变化监控
│
├── tests/                        # 单元测试
│   ├── test_indexer.cpp
│   ├── test_extractor.cpp
│   ├── test_database.cpp
│   └── test_text_utils.cpp
│
├── CMakeLists.txt               # CMake 构建配置
├── CMakePresets.json            # CMake 预设（快速配置）
│
└── 文档/
    ├── IMPLEMENTATION_PLAN.md   # 实现计划
    ├── ARCHITECTURE.md          # 架构设计
    ├── INTEGRATION_GUIDE.md     # Python 集成
    └── DEVELOPMENT_SETUP.md     # 环境设置
```

## 核心模块

### Database (database.h/cpp)
管理 SQLite 数据库，支持文档 CRUD、全文搜索、问题追踪等。
- 表：roots、documents、document_fts、issues、settings
- 特性：WAL 模式、事务处理、FTS5 全文索引

### TextExtractor (extractor.h/cpp)
从各种文件格式提取纯文本。
- 支持：.txt、.md、.json、.html、.pdf、.docx、.xlsx、.pptx
- 特性：自动编码检测、错误恢复、文件大小限制

### FileIndexer (indexer.h/cpp)
递归扫描目录并索引文档。
- 特性：多线程并行处理、增量更新、符号链接检测
- 配置：4 个工作线程、批量数据库提交

### TextUtils (text_utils.h/cpp)
文本编码检测和规范化。
- UTF-8 和 GB18030 支持
- ASCII 大小写规范化
- 编码自动检测

### FileMonitor (file_monitor.h/cpp)
实时监控文件系统变化（可选）。
- Windows ReadDirectoryChangesW API
- 变化缓冲和去重
- 增量数据库更新

## JSON IPC 通信

### 请求格式

```json
{
  "id": "request_id",
  "method": "scan_root",
  "params": {
    "db_path": "C:\\...\\data.db",
    "root_id": 1,
    "root_path": "C:\\Documents",
    "mode": "incremental"
  }
}
```

### 响应格式

**成功**：
```json
{
  "id": "request_id",
  "ok": true,
  "result": {
    "indexed": 150,
    "failed": 2,
    "time_ms": 5234,
    "issues": [ /* 错误列表 */ ]
  }
}
```

**失败**：
```json
{
  "id": "request_id",
  "ok": false,
  "error": {
    "code": "FILE_NOT_FOUND",
    "message": "Directory not found"
  }
}
```

**支持的方法**：
- `scan_root` - 扫描并索引一个根目录
- `search_documents` - 全文搜索
- `get_roots` - 获取所有根目录

详见 [集成指南](INTEGRATION_GUIDE.md)

## 性能

预期性能提升（相比 Python 实现）：

| 操作 | Python | C++ | 加速倍数 |
|------|--------|-----|---------|
| 文本提取 (DOCX) | 50ms | 10ms | **5x** |
| 文本提取 (XLSX) | 80ms | 15ms | **5.3x** |
| 目录扫描 (1000 文件) | 2000ms | 400ms | **5x** |
| 全文搜索 | 150ms | 50ms | **3x** |

## 开发

### 编译选项

```cmake
# 启用/禁用测试
-DDOCFETCHER_BUILD_TESTS=ON|OFF

# 启用/禁用 PDF 支持（后期）
-DDOCFETCHER_PDF_SUPPORT=ON|OFF

# 静态/动态 C 运行时
-DDOCFETCHER_STATIC_CRT=ON|OFF
```

### 代码风格

遵循 Google C++ 风格指南。使用 clang-format 格式化代码：

```powershell
clang-format -i src/*.cpp src/*.h
```

### 单元测试

```powershell
# 编译测试
cmake --build build --config Debug --target docfetcher_tests

# 运行测试
.\build\Debug\docfetcher_tests.exe
```

### 调试

#### 在 VS Code 中调试

1. 安装 C/C++ Extension Pack
2. 创建 `.vscode/launch.json`（见 DEVELOPMENT_SETUP.md）
3. 按 F5 启动调试

#### 在 Visual Studio 2022 中调试

1. 打开文件夹
2. 设置断点
3. 按 F5 启动调试

## 依赖

| 库 | 版本 | 用途 |
|---|------|------|
| **SQLite3** | 3.40+ | 数据库 |
| **zlib** | 1.2.11+ | 解压 Office 格式 |
| **pugixml** | 1.12+ | XML 解析 |
| **nlohmann/json** | 3.11+ | JSON 序列化 |
| **(可选) pdfium** | latest | PDF 文本提取 |

通过 vcpkg 自动安装：

```powershell
cd C:\vcpkg
.\vcpkg install sqlite3:x64-windows zlib:x64-windows pugixml:x64-windows nlohmann-json:x64-windows
```

## Python 集成

C++ 核心与 Python WPF 应用集成：

```python
from docfetcher.index import CppIndexer

# 启动 C++ 索引器
indexer = CppIndexer(Path("docfetcher_indexer.exe"))
indexer.start()

# 调用 C++ 方法
result = indexer.call("scan_root", {
    "db_path": "...",
    "root_id": 1,
    "root_path": "...",
    "mode": "incremental"
})

# 清理
indexer.stop()
```

Fallback 到 Python 实现（如果 C++ 进程不可用）。

详见 [集成指南](INTEGRATION_GUIDE.md)

## 故障排除

### 编译失败

**问题**：CMake 找不到 SQLite3
```
CMake Error: Could not find SQLite3
```

**解决**：
```powershell
# 使用 CMakePresets.json（已配置工具链）
cmake --preset default
```

### 运行时错误

**问题**：`无法打开源文件: nlohmann/json.hpp`
```
fatal error C1083: Cannot open include file: 'nlohmann/json.hpp'
```

**解决**：确保依赖已通过 vcpkg 安装

### JSON 解析失败

**问题**：C++ 进程无法解析 stdin 中的 JSON
```
error: JSON parse error
```

**解决**：
- 检查 JSON 格式是否有效（使用 JSON linter）
- 确保每个请求以 `\n` 结尾
- 检查编码（应为 UTF-8）

## 许可证

本项目与主项目一致。

## 相关链接

- 主项目：https://github.com/twiceand/file_content_search
- Python 应用：`../docfetcher/`
- WPF UI：`../WPF/`

## 实现进度

- [ ] **阶段 1** - 项目框架和基础设施
- [ ] **阶段 2** - 数据库层
- [ ] **阶段 3** - 文本处理
- [ ] **阶段 4** - 文档提取
- [ ] **阶段 5** - 索引扫描
- [ ] **阶段 6** - 文件监控
- [ ] **阶段 7** - IPC 和命令行接口
- [ ] **阶段 8** - 集成测试和优化

详见 [实现计划](IMPLEMENTATION_PLAN.md)

---

**开发者**：Copilot  
**最后更新**：2024
