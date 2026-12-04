# C++ 核心快速开始指南

## 5 分钟快速入门

### 1. 检查前置条件

```powershell
# 检查 Visual Studio 2022
Get-Command "msbuild"

# 检查 CMake
cmake --version

# 检查 Git
git --version
```

如果任何命令失败，参考 [开发环境设置](DEVELOPMENT_SETUP.md)

### 2. 安装依赖

```powershell
# 假设已安装 vcpkg
cd C:\vcpkg
.\vcpkg install sqlite3:x64-windows zlib:x64-windows pugixml:x64-windows nlohmann-json:x64-windows

# 验证安装
.\vcpkg list | grep -E "sqlite3|zlib|pugixml|nlohmann"
```

### 3. 编译项目

```powershell
cd C:\Users\yuwell\Desktop\DocFetcher\docfetcher_cpp

# 配置（使用预设）
cmake --preset default

# 编译 Release
cmake --build --preset default --config Release

# 验证成功
Test-Path "build/Release/docfetcher_indexer.exe"
# 应输出 True
```

### 4. 运行测试

```powershell
# 编译测试
cmake --build build --config Release --target docfetcher_tests

# 运行
.\build\Release\docfetcher_tests.exe

# 或使用 CTest
cd build && ctest --output-on-failure
```

### 5. 测试 JSON IPC

```powershell
# 创建测试数据库
$dbPath = "C:\temp\test.db"

# 创建 JSON 请求
$request = @{
    id = "test_1"
    method = "scan_root"
    params = @{
        db_path = $dbPath
        root_id = 1
        root_path = "C:\Users\yuwell\Desktop\DocFetcher\docfetcher"
        mode = "full"
    }
} | ConvertTo-Json -Depth 10

# 发送请求
$request | .\build\Release\docfetcher_indexer.exe

# 应该看到 JSON 响应
# {"id":"test_1","ok":true,"result":{...}}
```

## 常用命令

### 编译

```powershell
# 配置（首次）
cmake --preset default

# 编译 Release
cmake --build --preset default --config Release

# 编译 Debug
cmake --build --preset default --config Debug

# 清理
cmake --build build --target clean
# 或
Remove-Item -Recurse build
```

### 测试

```powershell
# 编译所有测试
cmake --build build --config Release --target docfetcher_tests

# 运行单个测试
.\build\Release\docfetcher_tests.exe

# 运行特定测试（如果支持）
.\build\Release\docfetcher_tests.exe --filter="DatabaseTest*"

# CTest 运行
cd build
ctest --output-on-failure -V
```

### 调试

```powershell
# 编译 Debug 版本
cmake --build --preset default --config Debug

# 在 VS Code 中按 F5 调试

# 或命令行调试（需要 gdb）
gdb .\build\Debug\docfetcher_tests.exe
```

### 代码风格

```powershell
# 安装 clang-format（如果未安装）
choco install llvm

# 格式化所有源文件
Get-ChildItem -Recurse -Include "*.cpp", "*.h" | ForEach-Object { 
    clang-format -i $_.FullName 
}

# 检查格式（不修改）
clang-format --dry-run src/indexer.cpp
```

## 文件导航

### 源代码
| 文件 | 目的 |
|------|------|
| `src/main.cpp` | JSON IPC 入口点 |
| `src/database.*` | SQLite 数据库操作 |
| `src/extractor.*` | 文本提取（多格式） |
| `src/indexer.*` | 目录扫描和索引 |
| `src/text_utils.*` | 编码处理 |
| `src/file_monitor.*` | 文件系统监控 |

### 测试
| 文件 | 测试内容 |
|------|---------|
| `tests/test_database.cpp` | Database 类 |
| `tests/test_extractor.cpp` | TextExtractor 类 |
| `tests/test_indexer.cpp` | FileIndexer 类 |
| `tests/test_text_utils.cpp` | TextUtils 类 |

### 文档
| 文件 | 内容 |
|------|------|
| `README_CN.md` | 项目总览 |
| `QUICK_START.md` | 本文件 |
| `DEVELOPMENT_SETUP.md` | 环境配置详解 |
| `ARCHITECTURE.md` | 系统架构设计 |
| `INTEGRATION_GUIDE.md` | Python 集成说明 |
| `IMPLEMENTATION_PLAN.md` | 详细实现计划 |
| `PROJECT_SUMMARY.md` | 项目规划总结 |

## 常见问题

### Q: 编译时 CMake 找不到依赖

**A:**
```powershell
# 检查 CMakePresets.json 中的 vcpkg 路径
# 确保 CMAKE_TOOLCHAIN_FILE 指向正确的 vcpkg.cmake

# 重新配置
cmake --preset default -Wdev

# 如果仍然失败，手动指定
cmake -B build -G "Visual Studio 17 2022" -A x64 `
  -DCMAKE_TOOLCHAIN_FILE="C:\vcpkg\scripts\buildsystems\vcpkg.cmake"
```

### Q: 编译成功但运行时找不到 DLL

**A:**
```powershell
# vcpkg 生成的库通常自动链接
# 如果缺少 DLL，检查：
1. 编译是否为 Release/Debug 配置一致
2. vcpkg 是否安装了相应配置
3. PATH 是否包含库目录

# 临时解决：复制 DLL
Copy-Item "C:\vcpkg\installed\x64-windows\bin\*.dll" ".\build\Release"
```

### Q: 测试失败，提示文件不存在

**A:**
```powershell
# 确保测试工作目录正确
# tests 中的文件路径应使用绝对路径或 __FILE__ 相对路径

# 检查当前工作目录
Get-Location

# 从正确目录运行测试
cd C:\Users\yuwell\Desktop\DocFetcher\docfetcher_cpp
.\build\Release\docfetcher_tests.exe
```

### Q: JSON 通信发送请求后无响应

**A:**
```powershell
# 确保：
1. JSON 格式有效（使用 JSON 验证工具）
2. 每行以 \n 结尾
3. 请求有 id、method、params 字段
4. 参数类型匹配（字符串用双引号）

# 测试用例
$request = @{
    id = "test"
    method = "get_roots"
    params = @{ db_path = "C:\test.db" }
} | ConvertTo-Json

# 确保没有额外空格或换行
$request | Write-Host

# 通过管道发送
$request | .\build\Release\docfetcher_indexer.exe
```

## 性能调优

### 编译优化

```cmake
# 在 CMakeLists.txt 中启用优化
if(MSVC)
    # 添加
    add_compile_options(/O2 /GL)  # 全局优化
    add_link_options(/LTCG)        # 链接时代码生成
endif()
```

### 运行时分析

```powershell
# 使用 Windows 性能分析工具
# 记录性能跟踪
wpr -start GeneralProfile
.\build\Release\docfetcher_indexer.exe < test_input.json
wpr -stop trace.etl

# 在 Windows 性能分析器中打开 trace.etl
wpa trace.etl
```

### 内存分析

```powershell
# 编译时启用 Address Sanitizer（需要 MSVC 17.1+）
cmake -B build -DCMAKE_CXX_FLAGS="/fsanitize=address"
cmake --build build

# 运行可执行文件
.\build\docfetcher_tests.exe  # 内存错误会被报告
```

## 集成检查清单

### Python 集成前

- [ ] C++ 二进制编译成功 (.exe)
- [ ] 单元测试通过
- [ ] JSON IPC 通信正常
- [ ] 支持所有必需的方法
- [ ] 错误处理完整

### 集成步骤

```python
# 1. 复制可执行文件
Copy-Item "docfetcher_cpp/build/Release/docfetcher_indexer.exe" `
          "docfetcher/indexer/"

# 2. 修改 docfetcher/index.py
# 添加 CppIndexer 类和 fallback 机制

# 3. 修改 app.py 初始化
# cpp_indexer = CppIndexer(...)
# cpp_indexer.start()

# 4. 测试 Python 应用
python app.py

# 5. 验证性能提升
# 对比索引时间（应该快 5 倍左右）
```

## 下一步

1. **阅读文档**
   - [ARCHITECTURE.md](ARCHITECTURE.md) - 理解系统设计
   - [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) - 了解实现步骤

2. **开始开发**
   - 参考 [开发环境设置](DEVELOPMENT_SETUP.md) 配置 IDE
   - 在 `src/` 目录中创建实现文件

3. **编写测试**
   - 在 `tests/` 目录中添加测试用例
   - 确保测试覆盖关键功能

4. **集成**
   - 参考 [集成指南](INTEGRATION_GUIDE.md)
   - 修改 Python 适配层

## 获取帮助

| 问题类别 | 参考文档 |
|---------|---------|
| 编译/构建 | DEVELOPMENT_SETUP.md |
| 架构设计 | ARCHITECTURE.md |
| 功能实现 | IMPLEMENTATION_PLAN.md |
| Python 集成 | INTEGRATION_GUIDE.md |
| JSON 通信 | INTEGRATION_GUIDE.md > 通信协议 |
| 性能优化 | PROJECT_SUMMARY.md > 后续改进 |

## 联系方式

- **GitHub Issues**：报告 bug 和提功能请求
- **代码示例**：见 `tests/` 目录
- **API 文档**：见头文件注释（Doxygen 生成中）

---

**快速参考完成！** 🎉

现在你可以：
1. ✅ 编译项目
2. ✅ 运行测试
3. ✅ 理解架构
4. ✅ 开始开发

祝编码愉快！
