# DocFetcher C++ Core Indexer

用 C++ 实现的高性能索引核心，替换 Python 的 `index.py` 中的扫描逻辑。

## 架构

```
Python (WPF Bridge, MCP Server)
        |
        v
C++ Indexer (this module)
  - Index scanning & DB operations
  - Document extraction (PDF, DOCX, etc.)
  - File system monitoring
  - UTF-8/GB18030 encoding handling
```

## 功能列表

### 已实现
- [ ] 项目框架和构建系统（CMake）
- [ ] SQLite 3 集成
- [ ] 文件系统递归扫描
- [ ] 文本文件读取（UTF-8/GB18030）
- [ ] HTML 解析和文本提取
- [ ] PDF 文本提取（使用 pdfium 或 mupdf）
- [ ] DOCX 文本提取（ZIP + XML 解析）
- [ ] XLSX 文本提取（ZIP + XML 解析）
- [ ] PPTX 文本提取（ZIP + XML 解析）
- [ ] 数据库模式创建和迁移
- [ ] 索引数据库操作（INSERT、UPDATE、DELETE）
- [ ] 大小写忽略的文本规范化
- [ ] 后台监控和增量索引
- [ ] 命令行接口和进程间通信

## 依赖

### 核心
- **CMake 3.20+**
- **Windows SDK** (for WinAPI file monitoring)
- **SQLite 3** (amalgamation or vcpkg)

### 文档处理
- **zlib** (for ZIP decompression in DOCX/XLSX/PPTX)
- **pugixml** (for XML parsing in Office documents)
- **pdfium** or **mupdf** (for PDF extraction)

## 构建

```bash
cd docfetcher_cpp
mkdir build && cd build
cmake .. -G "Visual Studio 17 2022"
cmake --build . --config Release
```

## 测试

```bash
cmake --build . --config Release --target tests
ctest --config Release -V
```

## 性能目标

- 索引 10,000 文件：< 5 秒（相比 Python 实现 10-15 秒）
- 内存使用：< 50 MB（相比 Python 实现 150-200 MB）
- 文件变化检测延迟：< 1 秒

## 集成

Python 侧保持不变，只需修改 `index.py` 中的 `scan_root()` 调用指向 C++ indexer。
