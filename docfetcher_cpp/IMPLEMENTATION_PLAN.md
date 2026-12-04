# C++ 核心索引实现计划

## 阶段 1：项目框架和基础设施（优先级：P0）

### 1.1 构建系统
- [ ] CMake 配置（Visual Studio 2022 生成器）
- [ ] vcpkg 集成管理依赖
  - SQLite3
  - zlib
  - pugixml
  - (可选) pdfium/mupdf
- [ ] 编译选项优化（/O2、/W4、C++20）
- [ ] 单元测试框架集成

### 1.2 核心基础设施
- [ ] JSON 编码/解码库集成（nlohmann/json）
- [ ] 日志系统
- [ ] 异常和错误处理
- [ ] 编码检测工具（UTF-8 vs GB18030）

## 阶段 2：数据库层（优先级：P1）

### 2.1 Database 类实现
- [ ] SQLite 连接管理和事务处理
- [ ] 表创建 SQL（同 Python 版本的模式）
- [ ] 参数化查询执行
- [ ] 错误处理和日志

### 2.2 数据库操作
- [ ] `add_root()` - 添加索引目录
- [ ] `remove_root()` - 移除索引目录
- [ ] `get_roots()` - 查询索引目录列表
- [ ] `insert_document()` - 插入文档记录
- [ ] `update_document()` - 更新文档记录
- [ ] `delete_document()` - 删除文档记录
- [ ] `search_documents()` - FTS5 搜索
- [ ] `set_setting()` / `get_setting()` - 配置存储
- [ ] `insert_issue()` / `clear_issues()` - 错误追踪

**测试集**：test_database.cpp
- 创建连接和表
- 插入/查询/更新/删除操作
- 事务隔离
- 错误恢复

## 阶段 3：文本处理（优先级：P1）

### 3.1 TextUtils 类实现
- [ ] 大小写规范化（ASCII A-Z → a-z）
- [ ] UTF-8 验证
- [ ] GB18030 解码回退
- [ ] UTF-16 转 UTF-8（Windows 文件路径等）

### 3.2 编码转换
- [ ] 自动检测文件编码（BOM、统计分析）
- [ ] 错误处理（无效字节序列）
- [ ] 性能优化（避免多次转换）

**测试集**：test_text_utils.cpp
- ASCII 规范化
- UTF-8/GB18030 混合文本
- 无效编码边界情况

## 阶段 4：文档提取（优先级：P1）

### 4.1 TextExtractor 基础
- [ ] 文件扩展名分发
- [ ] 通用文本文件读取（.txt、.py、.json 等）
- [ ] HTML 解析和清理（去除标签、`<script>`、`<style>`）

### 4.2 Office 文档提取
- [ ] **DOCX**：ZIP 解析 + document.xml 提取
  - 段落、表格、文本框
- [ ] **XLSX**：ZIP 解析 + sheet*.xml 提取
  - 单元格值（仅已存在值，不计算公式）
  - 多个工作表
- [ ] **PPTX**：ZIP 解析 + slide*.xml 提取
  - 文本框、标题、备注

### 4.3 PDF 提取（可选但推荐）
- [ ] 集成 pdfium（轻量、快速）或 mupdf（备选）
- [ ] 页面迭代和文本提取
- [ ] 加密检测

**测试集**：test_extractor.cpp
- 各文件格式的提取准确性
- 编码边界情况
- 损坏文件的优雅失败

## 阶段 5：索引扫描（优先级：P2）

### 5.1 FileIndexer 类实现
- [ ] 递归目录遍历
- [ ] 符号链接和联接检测（跳过）
- [ ] 文件过滤（支持的扩展名）
- [ ] 并行提取（线程池，INDEX_WORKERS=4）

### 5.2 增量索引
- [ ] 文件修改时间比对
- [ ] 新增文件检测
- [ ] 删除文件清理
- [ ] 重复和包含关系检查

### 5.3 性能优化
- [ ] 线程池实现（std::thread / std::jthread）
- [ ] 批量数据库提交（减少事务开销）
- [ ] 内存高效流处理

**测试集**：test_indexer.cpp
- 递归扫描正确性
- 增量更新逻辑
- 并发安全性
- 大目录性能基准

## 阶段 6：文件监控（优先级：P2）

### 6.1 FileMonitor 类实现
- [ ] Windows ReadDirectoryChangesW API
- [ ] 目录变化事件处理
- [ ] 重复事件过滤
- [ ] 缓冲和批处理

### 6.2 后台监控集成
- [ ] 定时检查周期（~2秒）
- [ ] 变化收集和去重
- [ ] 增量数据库更新

## 阶段 7：IPC 和命令行接口（优先级：P2）

### 7.1 Main 函数
- [ ] 命令行参数解析
  - `--db <path>` - 数据库文件
  - `--root-id <id>` - 索引目录 ID
  - `--root-path <path>` - 索引目录路径
  - `--mode scan|update|search` - 操作模式
- [ ] 信号处理（优雅关闭）

### 7.2 JSON IPC 协议
- [ ] stdin 读取 JSON 请求
  ```json
  {"method": "scan_root", "params": {"root_id": 1, "root_path": "C:\\Users\\...\\Documents"}}
  ```
- [ ] stdout 返回 JSON 结果
  ```json
  {"ok": true, "result": {"indexed": 150, "failed": 2, "time_ms": 5234}}
  ```
- [ ] stderr 错误日志

### 7.3 Python 适配层
- [ ] 修改 `docfetcher/index.py` 中 `scan_root()` 调用
- [ ] 保持向后兼容（fallback to Python if C++ 不可用）

## 阶段 8：集成测试和优化（优先级：P3）

### 8.1 E2E 测试
- [ ] 创建临时测试数据库
- [ ] 完整索引流程验证
- [ ] 搜索结果验证
- [ ] 性能基准对比（vs Python）

### 8.2 性能优化
- [ ] 内存分析（Valgrind / Windows Performance Toolkit）
- [ ] CPU 分析和热点优化
- [ ] 数据库查询优化

### 8.3 文档和打包
- [ ] API 文档
- [ ] 构建说明
- [ ] 发布二进制（.exe）

## 时间估计

| 阶段 | 任务 | 估计 (小时) | 状态 |
|------|------|-----------|------|
| 1 | 框架和基础 | 3 | ⏳ 待开始 |
| 2 | 数据库层 | 4 | ⏳ 待开始 |
| 3 | 文本处理 | 2 | ⏳ 待开始 |
| 4 | 文档提取 | 8 | ⏳ 待开始 |
| 5 | 索引扫描 | 6 | ⏳ 待开始 |
| 6 | 文件监控 | 3 | ⏳ 待开始 |
| 7 | IPC 和命令行 | 4 | ⏳ 待开始 |
| 8 | 集成和优化 | 5 | ⏳ 待开始 |
| **总计** | | **35** | |

## 风险和缓解

| 风险 | 影响 | 缓解 |
|------|------|------|
| PDF 库集成复杂 | 高 | 可选 PDF 支持，先实现其他格式 |
| Windows API 不熟悉 | 中 | 文件监控可后期实现，先用轮询 |
| 多线程调试困难 | 中 | 充分单元测试，可选的串行模式 |
| Python 兼容性 | 中 | C++ 失败时 fallback 到 Python |

## 下一步

1. **环境准备**
   - 安装 Visual Studio 2022 C++ 工具
   - 安装 CMake 3.20+
   - 安装 vcpkg
   - 配置依赖：sqlite3、zlib、pugixml、nlohmann/json

2. **开始阶段 1**
   - 完成 CMakeLists.txt
   - 编译成功（空实现）
   - 配置 CI/CD（可选）

3. **并行阶段 2 和 3**
   - 实现 Database 类
   - 实现 TextUtils 类
   - 编写对应测试

4. **完成阶段 4**
   - 实现 TextExtractor（逐个格式）
   - 集成文档提取依赖

5. **集成到 Python**
   - 修改 wpf_bridge.py 调用 C++ indexer
   - 端到端验证
