# 本地文档搜索

参考 [DocFetcher 官方说明](https://docfetcher.sourceforge.io/zh/) 实现的 Python Windows 桌面搜索工具。它不是 DocFetcher 的完整复刻，也不能直接使用 DocFetcher 的索引。

## 安装和运行

需要 Windows、.NET 10 SDK、Python 3.12 或更新版本（包含支持 FTS5 trigram 的 SQLite），以及 `requirements.txt` 中的依赖。已在 .NET 10、Python 3.15 和 SQLite 3.53 上验证。

在项目目录打开 PowerShell：

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

默认启动 WPF 界面，复用原有 Python 索引与后台进程，索引位置和数据不变。也可以在项目目录运行 `dotnet run --project WPF\DocFetcher.Wpf.csproj`；此方式优先使用项目内 `.venv`，否则使用 PATH 中的 `python`。可通过 `DOCFETCHER_PYTHON` 指定 Python 可执行文件，通过 `DOCFETCHER_ROOT` 指定项目目录。

选择“添加”，或将一个或多个文件夹拖入左侧“索引目录”区域，为需要搜索的目录建立索引。拖入文件、重复或互相包含的目录时会显示错误，其他有效目录仍会添加。首次索引需要时间；输入查询后按回车或点击“搜索”。可以按目录、文件类型和文件大小筛选结果，选择结果显示文本预览，双击结果或点击“打开原文件”可使用系统默认应用查看原始排版。

界面采用参考 VS Code 的深色主题；系统原生文件选择和提示对话框仍使用 Windows 的外观。
启动时启用 Windows 高 DPI 感知，以减少显示缩放造成的字体模糊；界面默认使用较易阅读的字号。

## 搜索和索引

- 整段输入作为连续文本匹配，支持中文，忽略英文 ASCII 字母大小写；不支持布尔、通配符、模糊查询或 OCR。少于三个字符的查询会扫描已提取的文本，可能较慢。
- 支持 UTF-8 或 GB18030 编码的常见文本、Markdown、源码和 HTML，以及 PDF、DOCX、XLSX、PPTX。具体文本后缀见 `docfetcher\extract.py`。不支持旧版 Office、压缩包和加密文档。
- PDF 扫描图片不会识别为文字；Excel 只读取文件中已有的单元格值，不计算公式；文档预览为提取的文字，不保证原始布局或包含所有对象。
- 程序只索引用户添加的目录，不跟踪符号链接或目录联接。不能添加重复或互相包含的目录。解析失败或目录不可访问时，通过“查看错误”展示详情，并保留已有索引；已确认删除的文件会从索引移除。移除索引目录不会删除原文件。
- 索引和提取的文档内容存储在 `%LOCALAPPDATA%\PythonDocFetcher`；这些数据可能包含敏感信息。后台日志也存放在该目录中。

## 后台更新

打开界面时会启动独立后台进程，约每五秒检查一次目录变化；关闭界面不会停止后台。使用“停止后台”可停止它，重新打开界面或点击“启动后台”可再次启动。“刷新索引”会请求后台尽快重新检查。

后台使用最多 4 个线程并行提取不同文件，数据库写入仍串行进行。实际加速取决于文件格式和磁盘性能；停止时会等待正在提取的文件处理完毕。

默认不设置登录自启动。勾选“登录时启动后台”后，仅为当前 Windows 用户配置启动项；取消勾选会移除本应用的启动项。启用自启动时，即使先前手动停止后台，下次登录仍会启动。后台关闭期间的变化会在下次启动时检查。如果移动项目或删除虚拟环境，应先取消自启动并停止后台。

## MCP 接口

安装依赖后，可通过标准输入输出启动只读 MCP 服务：

```powershell
.\.venv\Scripts\python.exe -m docfetcher.mcp_server
```

该命令由 MCP 客户端启动，不是交互式终端界面。先在桌面应用中添加并索引目录；服务只读取现有索引，不启动后台，也不能修改目录或原文件。搜索结果可能滞后于原文件，取决于后台索引更新状态。

例如，VS Code 的 Copilot 原生配置可使用以下 `mcpServers` 配置；将两个示例路径替换为本机项目路径：

```json
{
  "mcpServers": {
    "docfetcher": {
      "type": "stdio",
      "command": "C:\\path\\to\\DocFetcher\\.venv\\Scripts\\python.exe",
      "args": ["-m", "docfetcher.mcp_server"],
      "cwd": "C:\\path\\to\\DocFetcher",
      "tools": ["*"]
    }
  }
}
```

可通过 VS Code 的“Chat: Open Customizations”添加本地命令；也可按 [Copilot MCP 配置说明](https://code.visualstudio.com/docs/agents/reference/mcp-configuration)填写用户级 `mcp-config.json` 或工作区 `.mcp.json`。首次启动及工具调用可能需要用户授权。

提供 `list_index_directories`、`search_documents` 和 `read_indexed_document` 三个只读工具。搜索支持目录筛选和分页，每页最多 100 条；文档内容按字符分页，每次最多返回 20000 字符。读取的是索引中的提取文本，而不是直接读取任意文件。

**隐私提示：** 授权的 MCP 客户端可以读取所有已索引目录及其文档文本，客户端或其连接的模型可能进一步处理这些内容。仅向可信客户端开放，避免索引不希望共享的文件。

## 测试

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

测试使用临时目录，并会短暂创建测试后台进程、Tkinter 和 WPF 窗口；不会修改登录自启动设置。WPF 窗口测试需要 .NET 10 SDK。
