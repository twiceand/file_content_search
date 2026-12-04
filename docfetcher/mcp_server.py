import sqlite3
from contextlib import closing

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from .index import data_path, search


server = MCPServer(
    "DocFetcher",
    instructions="只读访问本机 DocFetcher 索引。文档内容可能包含敏感信息。",
)
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False,
                            idempotentHint=True, openWorldHint=False)


def open_index() -> sqlite3.Connection:
    path = data_path() / "index.sqlite3"
    if not path.is_file():
        raise ToolError("索引不存在；请先运行桌面应用并添加索引目录。")
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=30)
    db.row_factory = sqlite3.Row
    return db


@server.tool(annotations=READ_ONLY)
def list_index_directories() -> list[dict[str, object]]:
    """列出已索引目录的 ID 和路径。"""
    with closing(open_index()) as db:
        return [dict(row) for row in db.execute("SELECT id,path FROM roots ORDER BY path")]


@server.tool(annotations=READ_ONLY)
def search_documents(query: str, root_id: int | None = None,
                     limit: int = 50, offset: int = 0) -> dict[str, object]:
    """搜索索引文本。query 为连续文本，支持中文，忽略英文大小写。

    root_id 可限制索引目录；limit 为 1 到 100，offset 为非负结果偏移。
    """
    if not query:
        raise ToolError("搜索词不能为空。")
    if root_id is not None and root_id <= 0:
        raise ToolError("目录 ID 必须大于零。")
    if not 1 <= limit <= 100 or offset < 0:
        raise ToolError("limit 必须为 1 到 100，offset 必须为非负数。")
    with closing(open_index()) as db:
        if root_id is not None and not db.execute("SELECT 1 FROM roots WHERE id=?", (root_id,)).fetchone():
            raise ToolError("索引目录不存在。")
        rows = search(db, query, root_id=root_id, limit=limit + 1, offset=offset)
    return {"results": [dict(row) for row in rows[:limit]],
            "offset": offset, "has_more": len(rows) > limit}


@server.tool(annotations=READ_ONLY)
def read_indexed_document(document_id: int, offset: int = 0,
                          length: int = 10000) -> dict[str, object]:
    """按搜索结果中的文档 ID 分段读取已索引文本；不读取原始文件。

    offset 为从零开始的字符偏移，length 为 1 到 20000 个字符。
    """
    if document_id <= 0:
        raise ToolError("文档 ID 必须大于零。")
    if offset < 0 or not 1 <= length <= 20000:
        raise ToolError("offset 必须为非负数，length 必须为 1 到 20000。")
    with closing(open_index()) as db:
        row = db.execute("SELECT path,text FROM documents WHERE id=?", (document_id,)).fetchone()
    if row is None:
        raise ToolError("文档不存在或已从索引移除。")
    text = row["text"]
    return {"document_id": document_id, "path": row["path"], "text": text[offset:offset + length],
            "offset": offset, "total_length": len(text), "has_more": offset + length < len(text)}


def main() -> None:
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
