# C++ 开发环境设置指南

## 系统要求

- **操作系统**：Windows 10 或更新版本
- **编译器**：Visual Studio 2022 (v17.0+) 或 LLVM 15+
- **CMake**：3.20 或更新版本
- **Git**：用于版本控制

## 安装步骤

### 1. 安装 Visual Studio 2022

从 https://visualstudio.microsoft.com/vs/ 下载。

**必需工作负载**：
- Desktop development with C++
- C++ CMake tools for Windows

**可选组件**：
- C++ Address Sanitizer
- C++ Profiling tools

### 2. 安装 CMake

#### 方式 A：从官网下载
1. 访问 https://cmake.org/download/
2. 下载 "Windows x64 Installer"
3. 运行安装程序，勾选"Add CMake to the system PATH"

#### 方式 B：使用 Chocolatey
```powershell
choco install cmake --version=3.27.0
```

验证安装：
```powershell
cmake --version
# 应输出：cmake version 3.27.x
```

### 3. 安装 vcpkg

vcpkg 是 Windows 包管理器，用于自动管理 C++ 依赖。

```powershell
# 克隆 vcpkg 仓库
git clone https://github.com/Microsoft/vcpkg.git C:\vcpkg

# 执行引导脚本
cd C:\vcpkg
.\bootstrap-vcpkg.bat

# 将 vcpkg 添加到 PATH（可选，便于全局使用）
# 添加环境变量 VCPKG_ROOT=C:\vcpkg
```

### 4. 安装项目依赖

```powershell
cd C:\vcpkg

# 为 x64 Windows 安装依赖
.\vcpkg install sqlite3:x64-windows
.\vcpkg install zlib:x64-windows
.\vcpkg install pugixml:x64-windows
.\vcpkg install nlohmann-json:x64-windows

# 可选：PDF 支持（后期添加）
# .\vcpkg install pdfium:x64-windows
```

**验证安装**：
```powershell
# 检查已安装的包
.\vcpkg list

# 输出应包含：
# sqlite3:x64-windows    3.43.0
# zlib:x64-windows       1.3
# pugixml:x64-windows    1.13
# nlohmann-json:x64-windows  3.11.2
```

### 5. 配置 CMake 工具链

创建 `CMakePresets.json` 以自动配置 vcpkg 工具链：

```json
{
  "version": 3,
  "configurePresets": [
    {
      "name": "default",
      "generator": "Visual Studio 17 2022",
      "cacheVariables": {
        "CMAKE_TOOLCHAIN_FILE": "C:/vcpkg/scripts/buildsystems/vcpkg.cmake",
        "CMAKE_MSVC_RUNTIME_LIBRARY": "MultiThreadedDLL",
        "DOCFETCHER_BUILD_TESTS": "ON"
      },
      "binaryDir": "${sourceDir}/build"
    }
  ]
}
```

## 项目初始化

### 1. 克隆项目（已存在）

```powershell
cd C:\Users\yuwell\Desktop\DocFetcher\docfetcher_cpp
```

### 2. 创建项目目录结构

```powershell
# 已存在的目录
# docfetcher_cpp/
# ├── CMakeLists.txt
# ├── src/
# │   ├── main.cpp
# │   ├── indexer.h
# │   ├── extractor.h
# │   ├── database.h
# │   ├── text_utils.h
# │   └── file_monitor.h
# ├── tests/
# │   ├── test_indexer.cpp
# │   ├── test_extractor.cpp
# │   ├── test_database.cpp
# │   └── test_text_utils.cpp
# └── build/  (将被创建)
```

### 3. 初始编译

```powershell
# 配置项目
cmake --preset default

# 构建 Release 版本
cmake --build --preset default --config Release

# 构建 Debug 版本（用于调试）
cmake --build --preset default --config Debug
```

**成功标记**：
- `build/Release/docfetcher_indexer.exe` 存在
- `build/Release/docfetcher_tests.exe` 存在（如果启用测试）

## 开发工作流

### 编辑和编译

#### 使用 Visual Studio Code（推荐）

1. 打开文件夹
   ```powershell
   code C:\Users\yuwell\Desktop\DocFetcher\docfetcher_cpp
   ```

2. 安装 VS Code 扩展
   - C/C++ Extension Pack (by Microsoft)
   - CMake (by twxs)
   - CMake Tools (by Microsoft)

3. 配置 IntelliSense
   在 `.vscode/settings.json` 中：
   ```json
   {
     "C_Cpp.intelliSenseEngine": "Tag Parser",
     "cmake.sourceDirectory": "${workspaceFolder}",
     "cmake.buildDirectory": "${workspaceFolder}/build"
   }
   ```

4. 编译快捷键
   - **Ctrl+Shift+B**：编译当前配置
   - **F7**：编译
   - **F5**：调试（需配置 launch.json）

#### 使用 Visual Studio 2022

1. 打开文件夹 → `Open Folder` → 选择 `docfetcher_cpp`
2. VS 自动检测 CMakeLists.txt
3. 在"解决方案资源管理器"中查看项目树
4. **Ctrl+Shift+B**：构建
5. **Ctrl+F5**：运行

### 运行测试

```powershell
# 编译测试
cmake --build build --config Release --target docfetcher_tests

# 运行测试
.\build\Release\docfetcher_tests.exe

# 或使用 CTest
cd build
ctest --output-on-failure
```

### 调试

#### VS Code 调试配置 (.vscode/launch.json)

```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Debug Tests",
      "type": "cppdbg",
      "request": "launch",
      "program": "${workspaceFolder}/build/Debug/docfetcher_tests.exe",
      "args": [],
      "stopAtEntry": false,
      "cwd": "${workspaceFolder}",
      "environment": [],
      "externalConsole": false,
      "MIMode": "gdb",
      "miDebuggerPath": "gdb.exe",
      "setupCommands": [
        {
          "description": "Enable pretty-printing for gdb",
          "text": "-enable-pretty-printing",
          "ignoreFailures": true
        }
      ]
    }
  ]
}
```

#### 在 Visual Studio 2022 中调试

1. 设置断点（单击行号）
2. 右键点击可执行文件 → "Set as Startup Item"
3. **F5** 启动调试
4. 步进 (F10)、步入 (F11)、单步输出 (Shift+F11)
5. 在"监视"窗口检查变量

### 代码风格和检查

#### ClangFormat 配置

创建 `.clang-format`：

```yaml
---
Language: Cpp
BasedOnStyle: Google
ColumnLimit: 100
IndentWidth: 4
UseTab: Never
BreakBeforeBraces: Attach
PointerAlignment: Left
```

**格式化代码**：
```powershell
# 格式化单个文件
clang-format -i src/indexer.cpp

# 格式化所有源文件
Get-ChildItem -Recurse -Include *.cpp, *.h | ForEach-Object { clang-format -i $_ }
```

#### 静态分析

使用 MSVC Code Analysis：

```powershell
# 在构建时启用代码分析
cmake --build build --config Debug -- /analyze
```

在 CMakeLists.txt 中启用：
```cmake
if(MSVC)
    add_compile_options(/analyze)
endif()
```

## 常见问题

### 问题 1：CMake 找不到 vcpkg

**症状**：
```
CMake Error at CMakeLists.txt:11 (find_package):
  By not providing "FindSQLite3.cmake" in CMAKE_MODULE_PATH...
```

**解决**：
```powershell
# 确保使用正确的工具链文件
cmake --preset default  # 使用 CMakePresets.json
# 或
cmake -B build -G "Visual Studio 17 2022" -A x64 `
  -DCMAKE_TOOLCHAIN_FILE="C:\vcpkg\scripts\buildsystems\vcpkg.cmake"
```

### 问题 2：编译错误"无法打开源文件"

**症状**：
```
fatal error: nlohmann/json.hpp: No such file or directory
```

**解决**：
```powershell
# 验证依赖已安装
cd C:\vcpkg
.\vcpkg list | Select-String "nlohmann"

# 重新安装如果需要
.\vcpkg install nlohmann-json:x64-windows
```

### 问题 3：调试器不停在断点

**解决**：
1. 确保编译 Debug 版本：`cmake --build build --config Debug`
2. 检查编译选项中有 `/Zi` (调试信息生成)
3. 重启 VS Code 或 Visual Studio

### 问题 4：性能分析

使用 Visual Studio 性能分析工具：

```powershell
# 编译时启用性能分析支持
cmake -DCMAKE_CXX_FLAGS_RELEASE="/O2 /Zi" -B build

# 运行性能分析
"C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\Profiler\VSPerf.exe" /launch:build\Release\docfetcher_indexer.exe
```

## 持续集成 (可选)

### GitHub Actions

创建 `.github/workflows/build.yml`：

```yaml
name: C++ Build

on: [push, pull_request]

jobs:
  build:
    runs-on: windows-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Setup CMake
        uses: jwlawson/actions-setup-cmake@v1
        with:
          cmake-version: '3.27'
      
      - name: Setup vcpkg
        run: |
          git clone https://github.com/Microsoft/vcpkg.git C:\vcpkg
          C:\vcpkg\bootstrap-vcpkg.bat
      
      - name: Install Dependencies
        run: |
          C:\vcpkg\vcpkg install sqlite3:x64-windows zlib:x64-windows pugixml:x64-windows nlohmann-json:x64-windows
      
      - name: Configure
        run: cmake --preset default
      
      - name: Build
        run: cmake --build --preset default --config Release
      
      - name: Test
        run: |
          cd build
          ctest --output-on-failure
```

## 资源和参考

- **CMake 文档**：https://cmake.org/cmake/help/latest/
- **vcpkg 包列表**：https://vcpkg.io/en/packages.html
- **SQLite C API**：https://www.sqlite.org/appfileformat.html
- **nlohmann/json 文档**：https://json.nlohmann.me/
- **pugixml 教程**：https://pugixml.org/docs/manual.html
- **Windows API 参考**：https://docs.microsoft.com/en-us/windows/win32/

## 下一步

1. ✅ 完成开发环境设置
2. 创建项目骨架代码（header 文件）
3. 实现 Database 类
4. 编写单元测试
5. 实现其他核心模块
