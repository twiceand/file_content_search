# C++ 核心索引 - Python 集成指南

## 概述

本指南说明如何将 C++ 实现的高性能索引核心与现有 Python WPF UI 集成。C++ 核心通过 JSON IPC 与 Python 进程通信，完全替换原有 Python 文本提取和数据库操作。

## 架构概览

```
┌─────────────────────────────────────────────────┐
│          WPF UI (Python + IronPython)           │
│        (wpf_bridge.py)                          │
└──────────────────┬──────────────────────────────┘
                   │ JSON 请求/响应
                   ▼
┌─────────────────────────────────────────────────┐
│        Python 适配层 (docfetcher/index.py)      │
│    - 进程管理                                    │
│    - JSON 序列化/反序列化                       │
│    - 错误处理和 fallback                        │
└──────────────────┬──────────────────────────────┘
                   │ 子进程 stdin/stdout
                   ▼
┌─────────────────────────────────────────────────┐
│        C++ 核心 (docfetcher_indexer.exe)        │
│    - 文本提取 (TextExtractor)                   │
│    - 数据库操作 (Database)                      │
│    - 索引扫描 (FileIndexer)                     │
│    - 文件监控 (FileMonitor)                     │
│    - 编码处理 (TextUtils)                       │
└─────────────────────────────────────────────────┘
```

## 通信协议

### JSON IPC 格式

#### 请求格式
```json
{
  "id": "scan_root_1",
  "method": "scan_root",
  "params": {
    "db_path": "C:\\Users\\user\\AppData\\Local\\PythonDocFetcher\\data.db",
    "root_id": 1,
    "root_path": "C:\\Users\\user\\Documents",
    "mode": "full"
  }
}
```

**支持的方法：**

1. **scan_root** - 完整扫描一个索引目录
   - 参数：
     - `db_path` (string): 数据库文件路径
     - `root_id` (int): 根目录 ID
     - `root_path` (string): 根目录完整路径
     - `mode` (string): "full" 或 "incremental"
   - 返回：
     ```json
     {
       "id": "scan_root_1",
       "ok": true,
       "result": {
         "indexed": 150,
         "failed": 2,
         "time_ms": 5234,
         "issues": [
           {
             "path": "C:\\Users\\user\\Documents\\broken.pdf",
             "message": "Invalid PDF: corrupted stream"
           }
         ]
       }
     }
     ```

2. **search_documents** - FTS5 全文搜索
   - 参数：
     - `db_path` (string): 数据库文件路径
     - `query` (string): 搜索查询（已规范化）
     - `limit` (int, optional): 返回结果数（默认 100）
   - 返回：
     ```json
     {
       "id": "search_1",
       "ok": true,
       "result": {
         "results": [
           {
             "doc_id": 123,
             "path": "C:\\Users\\user\\Documents\\file.txt",
             "size": 5432,
             "preview": "...matching context..."
           }
         ],
         "total": 150
       }
     }
     ```

3. **get_roots** - 获取所有索引目录
   - 参数：
     - `db_path` (string): 数据库文件路径
   - 返回：
     ```json
     {
       "id": "get_roots_1",
       "ok": true,
       "result": [
         {"id": 1, "path": "C:\\Users\\user\\Documents"},
         {"id": 2, "path": "C:\\Users\\user\\Downloads"}
       ]
     }
     ```

#### 错误响应格式
```json
{
  "id": "scan_root_1",
  "ok": false,
  "error": {
    "code": "FILE_NOT_FOUND",
    "message": "Directory not found: C:\\nonexistent\\path"
  }
}
```

**错误代码：**
- `INVALID_ARGS` - 无效的参数
- `FILE_NOT_FOUND` - 目录或文件不存在
- `DATABASE_ERROR` - SQLite 操作失败
- `ENCODE_ERROR` - 文本编码错误
- `EXTRACT_ERROR` - 文档提取失败
- `INTERNAL_ERROR` - 内部错误

## Python 适配层实现

### 1. 进程管理 (docfetcher/index.py)

```python
import subprocess
import json
import sys
from pathlib import Path

class CppIndexer:
    def __init__(self, cpp_exe_path: Path):
        self.cpp_exe = cpp_exe_path
        self.process = None
    
    def start(self):
        """启动 C++ 索引器进程"""
        self.process = subprocess.Popen(
            [str(self.cpp_exe)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1
        )
    
    def call(self, method: str, params: dict) -> dict:
        """同步调用 C++ 方法"""
        request = {
            "id": f"{method}_{id(params)}",
            "method": method,
            "params": params
        }
        
        # 发送请求
        self.process.stdin.write(json.dumps(request) + '\n')
        self.process.stdin.flush()
        
        # 读取响应
        response_line = self.process.stdout.readline()
        response = json.loads(response_line)
        
        if not response.get("ok"):
            raise RuntimeError(f"C++ indexer error: {response.get('error', {}).get('message')}")
        
        return response.get("result")
    
    def stop(self):
        """停止 C++ 索引器进程"""
        if self.process:
            self.process.terminate()
            self.process.wait(timeout=5)
            self.process = None
```

### 2. scan_root() 修改

修改 `docfetcher/index.py` 中的 `scan_root()` 函数以调用 C++ 核心：

```python
def scan_root(db: sqlite3.Connection, root_id: int, 
              cpp_indexer: CppIndexer = None) -> dict:
    """
    索引目录。如果 C++ 核心可用则使用，否则 fallback 到 Python。
    
    返回：{indexed: int, failed: int, issues: list}
    """
    root_path = db.execute(
        "SELECT path FROM roots WHERE id=?", 
        (root_id,)
    ).fetchone()
    
    if not root_path:
        raise ValueError(f"Root {root_id} not found")
    
    root_path = root_path[0]
    db_path = data_path()
    
    # 尝试使用 C++ 核心
    if cpp_indexer:
        try:
            result = cpp_indexer.call("scan_root", {
                "db_path": str(db_path),
                "root_id": root_id,
                "root_path": root_path,
                "mode": "incremental"
            })
            
            # 记录问题
            for issue in result.get("issues", []):
                db.execute(
                    "INSERT INTO issues(root_id, path, message) "
                    "VALUES (?, ?, ?) ON CONFLICT DO UPDATE SET message=excluded.message",
                    (root_id, issue["path"], issue["message"])
                )
            db.commit()
            
            return {
                "indexed": result["indexed"],
                "failed": result["failed"],
                "time_ms": result.get("time_ms", 0)
            }
        except Exception as e:
            print(f"C++ indexer failed, falling back to Python: {e}", file=sys.stderr)
            # Fallback 到 Python 实现
    
    # Python fallback 实现（原有代码）
    return _scan_root_python(db, root_id)


def _scan_root_python(db: sqlite3.Connection, root_id: int) -> dict:
    """Python 实现的索引扫描（原有代码）"""
    # ... 原有的 scan_root 实现 ...
```

### 3. 初始化和清理

修改 `app.py` 中的初始化：

```python
from docfetcher.index import CppIndexer, data_path

class DocFetcherApp:
    def __init__(self):
        self.cpp_indexer = None
        self._init_cpp_indexer()
    
    def _init_cpp_indexer(self):
        """初始化 C++ 索引器（可选）"""
        # 检查 C++ 二进制是否存在
        cpp_exe = Path(__file__).parent / "docfetcher_cpp" / "build" / "Release" / "docfetcher_indexer.exe"
        
        if cpp_exe.exists():
            try:
                self.cpp_indexer = CppIndexer(cpp_exe)
                self.cpp_indexer.start()
                print("C++ indexer started successfully")
            except Exception as e:
                print(f"Failed to start C++ indexer, using Python fallback: {e}")
                self.cpp_indexer = None
        else:
            print("C++ indexer not found, using Python fallback")
    
    def cleanup(self):
        """清理资源"""
        if self.cpp_indexer:
            self.cpp_indexer.stop()
```

## C++ 核心命令行接口

### main.cpp 实现要点

```cpp
#include <iostream>
#include <nlohmann/json.hpp>
#include "indexer.h"
#include "database.h"

using json = nlohmann::json;

int main() {
    // 禁用缓冲以支持实时 IPC
    std::cin.tie(nullptr);
    std::cout.tie(nullptr);
    
    std::string line;
    while (std::getline(std::cin, line)) {
        try {
            json request = json::parse(line);
            json response = handle_request(request);
            std::cout << response.dump() << std::endl;
        } catch (const std::exception& e) {
            json error_response = {
                {"ok", false},
                {"error", {
                    {"code", "INTERNAL_ERROR"},
                    {"message", e.what()}
                }}
            };
            std::cout << error_response.dump() << std::endl;
        }
    }
    
    return 0;
}

json handle_request(const json& request) {
    std::string method = request["method"];
    json params = request["params"];
    std::string id = request["id"];
    
    json result;
    
    try {
        if (method == "scan_root") {
            // 实现扫描逻辑
            auto db = Database(params["db_path"]);
            auto indexer = FileIndexer(&db);
            auto stats = indexer.scan(params["root_id"], params["root_path"]);
            
            result = {
                {"id", id},
                {"ok", true},
                {"result", {
                    {"indexed", stats.indexed_count},
                    {"failed", stats.failed_count},
                    {"time_ms", stats.duration_ms},
                    {"issues", json::array()}
                }}
            };
        }
        else if (method == "search_documents") {
            // 搜索逻辑
            // ...
        }
        else if (method == "get_roots") {
            // 获取根目录列表
            // ...
        }
        else {
            throw std::runtime_error("Unknown method: " + method);
        }
    }
    catch (const std::exception& e) {
        result = {
            {"id", id},
            {"ok", false},
            {"error", {
                {"code", "EXTRACT_ERROR"},
                {"message", e.what()}
            }}
        };
    }
    
    return result;
}
```

## 构建和部署

### 构建步骤

#### 前置条件
1. Visual Studio 2022 C++ 工具
2. CMake 3.20+
3. vcpkg 包管理器

#### 安装依赖
```powershell
vcpkg install sqlite3:x64-windows zlib:x64-windows pugixml:x64-windows nlohmann-json:x64-windows --triplet x64-windows
```

#### 构建 C++ 核心
```powershell
cd C:\Users\yuwell\Desktop\DocFetcher\docfetcher_cpp
cmake -B build -G "Visual Studio 17 2022" -A x64 -DCMAKE_TOOLCHAIN_FILE="C:\vcpkg\scripts\buildsystems\vcpkg.cmake"
cmake --build build --config Release
```

### 部署

1. 复制编译的 `.exe` 到 Python 项目
   ```powershell
   Copy-Item "docfetcher_cpp\build\Release\docfetcher_indexer.exe" "docfetcher\indexer\docfetcher_indexer.exe"
   ```

2. Python 应用自动检测并启用 C++ 核心

3. 如果 C++ 核心不可用或崩溃，自动降级到 Python fallback

## 性能指标

### 预期性能提升（相比 Python）

| 操作 | Python | C++ | 加速倍数 |
|------|--------|-----|---------|
| 文本提取 (DOCX) | 50ms | 10ms | 5x |
| 文本提取 (XLSX) | 80ms | 15ms | 5.3x |
| 数据库提交 | 100ms | 20ms | 5x |
| 目录扫描 (1000 文件) | 2000ms | 400ms | 5x |
| 全文搜索 | 150ms | 50ms | 3x |

### 基准测试

在 `tests/` 目录中运行基准测试：

```powershell
cd docfetcher_cpp
cmake --build build --config Release
.\build\Release\docfetcher_tests.exe
```

## 故障排除

### C++ 进程崩溃

1. 检查错误日志
   ```powershell
   # C++ 错误写入 stderr
   Get-Content "C:\Users\yuwell\AppData\Local\Temp\docfetcher_cpp.log"
   ```

2. 启用调试模式
   ```powershell
   # 修改 docfetcher/index.py 中的 Popen 参数
   stderr=open("cpp_stderr.log", "w")  # 保存 stderr
   ```

3. 检查数据库访问权限
   - 确保 C++ 进程可以访问 `%LOCALAPPDATA%\PythonDocFetcher\data.db`

### 编码问题

如果提取的文本包含乱码：

1. 检查文件实际编码
   ```python
   # 在 extract.py 中添加调试
   print(f"File encoding detected: {detected_encoding}")
   ```

2. 更新 `TextUtils::detect_encoding()` 检测逻辑

### 性能下降

1. 检查索引大小
   ```sql
   SELECT COUNT(*) FROM documents;
   SELECT SUM(size) FROM documents;
   ```

2. 优化数据库
   ```sql
   VACUUM;
   ANALYZE;
   REINDEX document_fts;
   ```

## 下一步

1. **实现阶段 1-3** - 完成 CMake、Database、TextUtils
2. **实现阶段 4** - 文档提取（逐个格式）
3. **实现阶段 5** - 索引扫描和并行化
4. **集成测试** - 验证 Python-C++ 通信
5. **性能优化** - 基准测试和热点优化
