# DocFetcher C++ 核心实现 - 项目规划总结

## 项目目标

将 Python 文本提取和索引功能迁移到 C++，实现 5 倍性能提升，同时保持与现有 Python WPF UI 完全兼容。

**关键指标**：
- ✅ 性能：5 倍加速（从 2000ms 降低到 400ms 扫描 1000 文件）
- ✅ 兼容性：通过 JSON IPC 与 Python 应用无缝集成
- ✅ 可靠性：完整的错误处理和 fallback 机制
- ✅ 可维护性：模块化设计和完整文档

## 核心架构

### 分层设计

```
┌─────────────────────────────────────────┐
│   WPF UI (Python + IronPython)          │
│   ↓ JSON 请求/响应                     │
├─────────────────────────────────────────┤
│   Python 适配层 (docfetcher/index.py)  │
│   - 进程管理                            │
│   - JSON 序列化/反序列化                │
│   ↓ 子进程 stdin/stdout                │
├─────────────────────────────────────────┤
│   C++ 核心 (docfetcher_indexer.exe)    │
│   - TextExtractor: 文本提取             │
│   - Database: SQLite 操作               │
│   - FileIndexer: 目录扫描               │
│   - TextUtils: 编码处理                 │
│   - FileMonitor: 文件监控               │
└─────────────────────────────────────────┘
```

### 核心模块职责

| 模块 | 职责 | 关键功能 |
|------|------|---------|
| **Database** | SQLite 数据库操作 | CRUD、FTS5 搜索、事务管理 |
| **TextExtractor** | 多格式文本提取 | .txt/.html/.pdf/.docx/.xlsx/.pptx |
| **FileIndexer** | 目录索引和扫描 | 递归扫描、并行处理、增量更新 |
| **TextUtils** | 编码处理 | UTF-8/GB18030 检测、规范化 |
| **FileMonitor** | 文件变化监控 | Windows API、实时更新 |

## 实现计划 - 8 阶段

### 阶段 1：项目框架 (3 小时)
**目标**：建立编译环境和项目骨架

**任务**：
- [ ] CMake 配置和依赖管理
- [ ] vcpkg 集成 (SQLite3、zlib、pugixml、nlohmann/json)
- [ ] 源文件骨架 (header 文件)
- [ ] 单元测试框架集成

**输出**：
- 可编译的项目（空实现）
- 完整的依赖链接

**文档**：
- [DEVELOPMENT_SETUP.md](DEVELOPMENT_SETUP.md) - 环境配置
- [ARCHITECTURE.md](ARCHITECTURE.md) - 模块设计

---

### 阶段 2：数据库层 (4 小时)
**目标**：实现 SQLite 数据库操作

**任务**：
- [ ] Database 类实现
  - 连接管理和初始化
  - 表创建 (roots、documents、document_fts、issues、settings)
  - CRUD 操作
  - 参数化查询
- [ ] FTS5 全文索引维护
- [ ] 事务管理和错误处理

**关键代码**：
```cpp
class Database {
    int add_root(const std::string& path);
    void insert_document(int root_id, const Document& doc);
    std::vector<Document> search(const std::string& query);
    // ...
};
```

**测试** (test_database.cpp)：
- 连接和表创建
- 插入/更新/删除
- 搜索功能
- 事务隔离

---

### 阶段 3：文本处理 (2 小时)
**目标**：编码检测和文本规范化

**任务**：
- [ ] TextUtils 类实现
  - UTF-8 和 GB18030 检测
  - 编码转换和验证
  - ASCII 大小写规范化
  - 编码错误恢复

**关键代码**：
```cpp
class TextUtils {
    static std::string detect_encoding(const std::vector<uint8_t>& data);
    static std::string decode_text(const std::vector<uint8_t>& data, ...);
    static std::string normalize(const std::string& text);
};
```

**测试** (test_text_utils.cpp)：
- 编码检测准确性
- 规范化输出验证
- 编码边界情况

---

### 阶段 4：文档提取 (8 小时)
**目标**：从多种格式提取文本

**任务**：
1. **文本文件** (1 小时)
   - .txt、.md、.json、.xml、.py 等
   - 直接读取 + 编码转换

2. **HTML** (1 小时)
   - pugixml DOM 解析
   - 移除脚本和样式
   - 保留语义换行

3. **ZIP 解析** (2 小时)
   - zlib 库集成
   - Office 格式解压缩
   - XML 提取准备

4. **DOCX** (1.5 小时)
   - document.xml 解析
   - 段落和表格提取
   - 文本框处理

5. **XLSX** (1.5 小时)
   - sheet*.xml 解析
   - 单元格值提取
   - 多工作表支持

6. **PPTX** (1 小时)
   - slide*.xml 解析
   - 文本框和形状提取
   - 备注提取

7. **PDF** (可选，1 小时)
   - pdfium 库集成
   - 页面迭代
   - 加密检测

**关键代码**：
```cpp
class TextExtractor {
    static bool is_supported(const std::string& extension);
    static std::string extract(const std::filesystem::path& file);
};
```

**测试** (test_extractor.cpp)：
- 各格式提取准确性
- 编码边界情况
- 损坏文件恢复

---

### 阶段 5：索引扫描 (6 小时)
**目标**：目录扫描和并行索引

**任务**：
- [ ] FileIndexer 类实现
  - 递归目录遍历
  - 文件过滤和符号链接检测
  - 修改时间比对（增量更新）
  - 线程池实现 (4 工作线程)
  - 批量数据库提交
  - 错误收集和报告

**关键代码**：
```cpp
class FileIndexer {
    struct ScanStats { int indexed; int failed; long duration_ms; };
    ScanStats scan(int root_id, const std::string& root_path, ...);
};

class ThreadPool {
    void enqueue(std::function<void()> task);
    void wait();
};
```

**测试** (test_indexer.cpp)：
- 递归扫描正确性
- 增量更新逻辑
- 并发安全性
- 大目录性能

---

### 阶段 6：文件监控 (3 小时)
**目标**：实时文件系统变化监控

**任务**：
- [ ] FileMonitor 类实现 (Windows 特定)
  - ReadDirectoryChangesW API
  - 目录变化事件处理
  - 重复事件过滤
  - 变化缓冲 (500ms)
  - 增量数据库更新

**关键代码**：
```cpp
class FileMonitor {
    void start();
    void stop();
    std::vector<FileChange> get_pending_changes();
};
```

**测试**：
- 事件检测准确性
- 重复事件过滤
- 大量变化处理

---

### 阶段 7：IPC 和命令行接口 (4 小时)
**目标**：JSON 通信和命令行集成

**任务**：
- [ ] main.cpp 实现
  - stdin/stdout JSON 通信
  - 请求分发和响应生成
  - 错误处理和日志
  - 信号处理 (SIGTERM)

- [ ] 支持的方法实现
  - `scan_root` - 索引扫描
  - `search_documents` - 全文搜索
  - `get_roots` - 获取根目录列表
  - `add_root` / `remove_root` - 目录管理

- [ ] Python 适配层修改
  - CppIndexer 进程管理
  - scan_root() 函数适配
  - Fallback 机制

**关键代码**：
```cpp
json handle_request(const json& request) {
    // 请求分发
    if (method == "scan_root") { ... }
    else if (method == "search_documents") { ... }
    // ...
}
```

**通信协议**：
```json
{
  "id": "scan_1",
  "method": "scan_root",
  "params": {
    "db_path": "...",
    "root_id": 1,
    "root_path": "..."
  }
}
```

---

### 阶段 8：集成和优化 (5 小时)
**目标**：端到端验证和性能优化

**任务**：
- [ ] E2E 测试
  - Python-C++ 通信验证
  - 完整索引流程测试
  - 搜索结果验证
  - 大目录性能测试

- [ ] 性能优化
  - 内存分析和优化
  - CPU 分析和热点优化
  - 数据库查询优化

- [ ] 文档完成
  - API 文档
  - 构建说明
  - 故障排除指南

- [ ] 发布准备
  - 编译二进制 (.exe)
  - 依赖库打包
  - 版本标记

**性能指标**：
| 操作 | Python | C++ | 目标 |
|------|--------|-----|------|
| 文本提取 | 50ms | 10ms | 5x |
| 目录扫描 (1000 文件) | 2000ms | 400ms | 5x |
| 全文搜索 | 150ms | 50ms | 3x |

---

## 时间表

| 阶段 | 任务 | 时间 | 累计 | 状态 |
|------|------|------|------|------|
| 1 | 框架 | 3h | 3h | ⏳ |
| 2 | 数据库 | 4h | 7h | ⏳ |
| 3 | 文本处理 | 2h | 9h | ⏳ |
| 4 | 文档提取 | 8h | 17h | ⏳ |
| 5 | 索引扫描 | 6h | 23h | ⏳ |
| 6 | 文件监控 | 3h | 26h | ⏳ |
| 7 | IPC 接口 | 4h | 30h | ⏳ |
| 8 | 集成优化 | 5h | 35h | ⏳ |

## 文档完成清单

### 已完成 ✅
- [x] IMPLEMENTATION_PLAN.md - 详细实现计划
- [x] ARCHITECTURE.md - 系统架构设计
- [x] INTEGRATION_GUIDE.md - Python 集成指南
- [x] DEVELOPMENT_SETUP.md - 开发环境设置
- [x] README_CN.md - 中文项目说明

### 在实施过程中
- [ ] API 文档 (Doxygen)
- [ ] 代码注释和示例
- [ ] 性能基准报告
- [ ] 故障排除指南

## 编程规范

### C++ 标准和风格
- **标准**：C++20
- **编译器**：MSVC 2022 (Visual Studio 2022)
- **风格**：Google C++ Style Guide
- **代码分析**：MSVC /analyze

### 编码指南
1. **头文件保护**：使用 `#pragma once`
2. **命名**：
   - 类名：PascalCase (Database、FileIndexer)
   - 函数：snake_case (insert_document)
   - 常量：UPPER_SNAKE_CASE
   - 成员变量：m_name 或 name_
3. **注释**：
   - 仅注释复杂逻辑
   - 避免冗余注释
4. **异常安全**：RAII、noexcept 规范

### 依赖版本规范

| 依赖 | 版本 | 更新策略 |
|------|------|---------|
| SQLite3 | 3.40+ | 安全更新 (3.4x) |
| zlib | 1.2.11+ | 安全更新 |
| pugixml | 1.12+ | 安全更新 |
| nlohmann/json | 3.11+ | 安全更新 (3.1x) |
| CMake | 3.20+ | 安全更新 (3.2x+) |
| MSVC | v17.0+ | 随 Visual Studio 更新 |

## 风险和缓解

| 风险 | 影响 | 概率 | 缓解 |
|------|------|------|------|
| PDF 库集成困难 | 功能延迟 | 中 | PDF 可选，先实现其他格式 |
| 编码检测错误 | 乱码风险 | 中 | 充分测试，完善 fallback |
| Windows API 变化 | 兼容性 | 低 | 使用稳定 API，版本检查 |
| 性能未达预期 | 验收失败 | 低 | 早期基准测试，热点优化 |
| 多线程竞态 | 数据损坏 | 中 | 单元测试，线程消毒器 |

## 成功标准

### 功能标准
- ✅ 支持所有 Python 版本的文档格式
- ✅ FTS5 搜索与 Python 版本结果一致
- ✅ 增量索引正确性验证
- ✅ 错误处理完整，无崩溃

### 性能标准
- ✅ 文本提取快 5 倍
- ✅ 目录扫描快 5 倍
- ✅ 搜索快 3 倍
- ✅ 内存使用 ≤ 500MB（1000+ 文件）

### 质量标准
- ✅ 单元测试覆盖率 > 80%
- ✅ 无内存泄漏（Valgrind/ASan）
- ✅ 代码风格检查通过 (clang-format)
- ✅ 完整的文档和示例

### 集成标准
- ✅ Python IPC 通信正常
- ✅ Fallback 机制有效
- ✅ 无依赖冲突
- ✅ 编译成功（Visual Studio 2022）

## 后续改进方向

### Phase 2 (未来)
- [ ] Linux 和 macOS 支持
- [ ] 分布式索引
- [ ] 增量 ZIP 文件支持
- [ ] OCR 功能 (Tesseract)
- [ ] 云同步

### 优化机会
- [ ] SIMD 加速（文本处理）
- [ ] GPU 计算（搜索排序）
- [ ] 索引压缩
- [ ] 更多文档格式 (.rtf、.pst 等)

## 联系和支持

| 方面 | 资源 |
|------|------|
| 文档 | 本目录下 *.md 文件 |
| 代码示例 | tests/ 目录 |
| 问题报告 | GitHub Issues |
| 讨论 | GitHub Discussions |

---

## 总结

本计划通过分阶段实现，将 Python 文本提取和索引核心迁移到高性能 C++，同时保持完全的向后兼容性。关键的设计原则是：

1. **模块化**：独立的核心模块，易于测试和维护
2. **IPC 通信**：通过 JSON 保持与 Python 应用分离
3. **Fallback 机制**：C++ 失败时自动降级到 Python
4. **性能优先**：多线程、批量操作、内存优化
5. **完整文档**：清晰的架构和集成指南

预计总工作量 35 小时，实现 5 倍性能提升。

---

**最后更新**：2024  
**状态**：📋 规划完成，待实现
**下一步**：开始阶段 1 - 项目框架
