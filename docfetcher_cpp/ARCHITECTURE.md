# C++ 核心架构设计

## 总体设计

### 核心模块

#### 1. Database (database.h/cpp)
**职责**：SQLite 数据库操作

**关键类**：
```cpp
class Database {
public:
    Database(const std::filesystem::path& db_path);
    
    // 根目录管理
    int add_root(const std::string& path);
    void remove_root(int root_id);
    std::vector<Root> get_roots();
    
    // 文档操作
    void insert_document(int root_id, const Document& doc);
    void update_document(int doc_id, const Document& doc);
    void delete_document(int doc_id);
    Document get_document(int doc_id);
    std::vector<Document> search(const std::string& query, int limit = 100);
    
    // 问题追踪
    void insert_issue(int root_id, const std::string& path, const std::string& message);
    void clear_issues(int root_id);
    
    // 配置
    void set_setting(const std::string& key, const std::string& value);
    std::string get_setting(const std::string& key, const std::string& default_value = "");
    
private:
    sqlite3* db;
    void init_schema();
};
```

**数据模型**：
- `roots` 表：索引目录
- `documents` 表：文档元数据和全文内容
- `document_fts` 表：FTS5 全文索引
- `issues` 表：索引过程中的错误
- `settings` 表：应用配置

**设计特点**：
- WAL 模式用于提高并发性能
- 外键约束保证数据一致性
- 自动触发器维护 FTS5 索引
- 参数化查询防止 SQL 注入

---

#### 2. TextUtils (text_utils.h/cpp)
**职责**：文本编码检测和规范化

**关键类**：
```cpp
class TextUtils {
public:
    // 编码检测
    static std::string detect_encoding(const std::vector<uint8_t>& data);
    
    // 编码转换
    static std::string decode_text(const std::vector<uint8_t>& data, 
                                   const std::string& encoding);
    
    // 规范化（小写 ASCII A-Z）
    static std::string normalize(const std::string& text);
    
    // UTF-8 验证
    static bool is_valid_utf8(const std::string& text);
    
private:
    static const std::string ENCODING_UTF8;
    static const std::string ENCODING_GB18030;
};
```

**实现细节**：

1. **编码检测**
   - UTF-8 BOM 检测 (EF BB BF)
   - GB18030 多字节特征识别
   - 统计分析（有效字节比例）
   - 返回最高置信度编码

2. **规范化**
   - ASCII 范围 [65-90] (A-Z) 转换为 [97-122] (a-z)
   - 其他字符保持原样
   - 用于全文搜索匹配

**设计特点**：
- 避免 std::wstring（Windows 特定）
- 统一使用 UTF-8 内部表示
- 高效的编码转换（避免重复转换）

---

#### 3. TextExtractor (extractor.h/cpp)
**职责**：从各种文件格式提取文本

**关键类**：
```cpp
class TextExtractor {
public:
    // 检查文件是否支持
    static bool is_supported(const std::string& extension);
    
    // 提取文本
    static std::string extract(const std::filesystem::path& file_path);
    
private:
    // 格式特定的提取器
    static std::string extract_text(const std::filesystem::path& path);
    static std::string extract_html(const std::filesystem::path& path);
    static std::string extract_pdf(const std::filesystem::path& path);
    static std::string extract_docx(const std::filesystem::path& path);
    static std::string extract_xlsx(const std::filesystem::path& path);
    static std::string extract_pptx(const std::filesystem::path& path);
};

// 支持的扩展名
const std::unordered_set<std::string> SUPPORTED_EXTENSIONS = {
    ".txt", ".md", ".json", ".xml", ".py", ".js", ".cpp",
    ".html", ".htm", ".pdf", ".docx", ".xlsx", ".pptx"
};
```

**实现关键**：

1. **文本文件** (.txt, .py, .json 等)
   - 直接读取文件内容
   - 使用 TextUtils 检测和转换编码

2. **HTML**
   - 使用 pugixml 解析 DOM
   - 移除 `<script>` 和 `<style>` 标签
   - 保留 `<p>`, `<div>`, `<li>` 等语义换行

3. **PDF**
   - 使用 pdfium 或 mupdf 库
   - 逐页提取文本
   - 处理加密 PDF（报错）

4. **Office (DOCX/XLSX/PPTX)**
   - 解析为 ZIP 文件
   - 提取 XML：
     - **DOCX**: document.xml (段落、表格、文本框)
     - **XLSX**: sheet*.xml (单元格值)
     - **PPTX**: slide*.xml (文本框、形状、备注)
   - 解析 XML 获取文本内容

**设计特点**：
- 异常安全（损坏文件不会崩溃）
- 文件大小检查（限制内存使用）
- 超时机制（防止卡住）

---

#### 4. FileIndexer (indexer.h/cpp)
**职责**：目录扫描和文档索引

**关键类**：
```cpp
class FileIndexer {
public:
    FileIndexer(Database* db);
    
    struct ScanStats {
        int indexed_count = 0;
        int failed_count = 0;
        long long duration_ms = 0;
    };
    
    // 扫描一个索引目录
    ScanStats scan(int root_id, const std::string& root_path, 
                   const std::string& mode = "incremental");
    
private:
    Database* db;
    ThreadPool thread_pool;
    
    // 递归扫描
    void scan_directory(int root_id, const std::filesystem::path& dir_path);
    
    // 处理单个文件
    void process_file(int root_id, const std::filesystem::path& file_path);
    
    // 增量更新
    bool should_reindex(const Document& existing, const std::filesystem::path& file_path);
};

// 线程池实现
class ThreadPool {
public:
    ThreadPool(size_t num_workers = 4);
    
    template<typename F>
    void enqueue(F&& task);
    
    void wait();
    
private:
    std::vector<std::thread> workers;
    std::queue<std::function<void()>> tasks;
    std::mutex queue_mutex;
    std::condition_variable cv;
};
```

**扫描流程**：

1. **全量扫描 (mode="full")**
   - 删除根目录下的所有现存文档
   - 递归遍历所有文件
   - 提取和索引每个文件

2. **增量扫描 (mode="incremental")**
   - 获取根目录现存文档列表
   - 遍历文件系统
   - 对比修改时间：
     - 新文件 → 插入
     - 已修改 → 更新
     - 已删除 → 从 DB 移除

**性能优化**：
- **并行处理**：4 个工作线程并发提取文本
- **批量提交**：每 100 个文档提交一次事务
- **延迟删除**：累积删除请求，最后批量执行
- **符号链接检测**：避免无限循环

---

#### 5. FileMonitor (file_monitor.h/cpp)
**职责**：监控文件系统变化

**关键类**：
```cpp
class FileMonitor {
public:
    FileMonitor(Database* db, int root_id);
    
    // 启动监控
    void start();
    void stop();
    
    // 获取待处理的变化
    std::vector<FileChange> get_pending_changes();
    
private:
    Database* db;
    int root_id;
    
    // Windows ReadDirectoryChangesW
    HANDLE dir_handle;
    std::thread monitor_thread;
    std::vector<FileChange> pending_changes;
    std::mutex changes_mutex;
};

struct FileChange {
    enum Type { ADDED, MODIFIED, DELETED };
    Type type;
    std::filesystem::path path;
};
```

**实现方式** (仅 Windows)：
- 使用 `ReadDirectoryChangesW` API
- 递归监控所有子目录
- 变化缓冲 500ms 去重
- 后台线程异步处理

---

### 通信协议

#### Request/Response 格式

**通用结构**：
```json
{
  "id": "unique_request_id",
  "method": "method_name",
  "params": { /* 方法特定参数 */ }
}
```

**Success Response**：
```json
{
  "id": "unique_request_id",
  "ok": true,
  "result": { /* 方法返回结果 */ }
}
```

**Error Response**：
```json
{
  "id": "unique_request_id",
  "ok": false,
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable error message"
  }
}
```

#### 支持的方法

##### 1. scan_root
```json
{
  "method": "scan_root",
  "params": {
    "db_path": "C:\\...\\data.db",
    "root_id": 1,
    "root_path": "C:\\Users\\user\\Documents",
    "mode": "incremental"
  }
}
```

**返回**：
```json
{
  "result": {
    "indexed": 150,
    "failed": 2,
    "time_ms": 5234,
    "issues": [
      {
        "path": "C:\\...\\broken.pdf",
        "message": "Invalid PDF header"
      }
    ]
  }
}
```

##### 2. search_documents
```json
{
  "method": "search_documents",
  "params": {
    "db_path": "C:\\...\\data.db",
    "query": "python pandas",
    "limit": 100
  }
}
```

**返回**：
```json
{
  "result": {
    "results": [
      {
        "doc_id": 123,
        "path": "C:\\...\\file.py",
        "size": 5432,
        "excerpt": "...matching context..."
      }
    ],
    "total": 1500
  }
}
```

---

### 错误处理

**错误代码**：
- `INVALID_ARGS` - 参数类型或值无效
- `FILE_NOT_FOUND` - 文件/目录不存在
- `PERMISSION_DENIED` - 权限不足
- `DATABASE_ERROR` - SQLite 操作失败
- `ENCODE_ERROR` - 文本编码/解码失败
- `EXTRACT_ERROR` - 文档提取失败
- `TIMEOUT` - 操作超时
- `INTERNAL_ERROR` - 未预期的错误

**处理策略**：
- 文件级别错误：记录到 `issues` 表，继续处理其他文件
- 数据库错误：回滚事务，返回错误
- 进程级错误：返回错误 JSON，优雅退出

---

### 性能考虑

#### 1. 内存管理
- 文本内容直接存储在数据库中（不缓存）
- 大文件流式处理（避免全量加载）
- 线程本地存储用于临时缓冲

#### 2. 数据库性能
- WAL 模式：提高写入并发性能
- 事务批处理：减少提交开销
- FTS5 增量更新：通过触发器自动维护
- 定期 VACUUM 和 ANALYZE

#### 3. 并发安全
- 数据库连接池（C++ SQLite 是线程安全的）
- 任务队列保护（std::mutex）
- 条件变量同步（std::condition_variable）

---

## 编译配置

### 依赖版本

| 库 | 版本 | 用途 |
|---|------|------|
| SQLite3 | 3.40+ | 数据库 |
| zlib | 1.2.11+ | ZIP 解压 (Office 格式) |
| pugixml | 1.12+ | XML 解析 |
| nlohmann/json | 3.11+ | JSON 序列化 |
| pdfium | (optional) | PDF 提取 |

### CMake 配置

```cmake
# C++ 标准
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# MSVC 优化
if(MSVC)
    add_compile_options(/O2 /W4)
    set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
endif()

# 依赖
find_package(SQLite3 REQUIRED)
find_package(zlib REQUIRED)
find_package(pugixml REQUIRED)
```

---

## 测试策略

### 单元测试

**test_database.cpp**
- SQLite 连接
- 表创建和初始化
- CRUD 操作
- 事务隔离
- FTS5 搜索

**test_text_utils.cpp**
- UTF-8 验证
- GB18030 解码
- 编码检测
- 规范化

**test_extractor.cpp**
- 文本提取 (.txt)
- HTML 解析和清理
- ZIP 解析 (Office 格式)
- 错误处理（损坏文件）

**test_indexer.cpp**
- 递归目录扫描
- 文件过滤
- 修改时间比对
- 增量更新
- 并发安全性

### 集成测试
- 完整索引流程（扫描 → 提取 → 存储）
- Python-C++ IPC 通信
- 大目录性能基准
- 编码边界情况

### 性能基准
- 文本提取速度（各格式）
- 数据库查询速度
- 目录扫描吞吐量
- 内存使用情况
