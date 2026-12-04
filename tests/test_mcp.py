import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.server.mcpserver.exceptions import ToolError

from docfetcher.index import add_root, connect, scan_root
from docfetcher.mcp_server import open_index


ROOT = Path(__file__).resolve().parent.parent


class MCPTests(unittest.IsolatedAsyncioTestCase):
    async def test_stdio_tools_search_and_read_indexed_content(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            local = base / "local"
            store = local / "PythonDocFetcher"
            store.mkdir(parents=True)
            docs = base / "documents"
            docs.mkdir()
            for number in range(3):
                (docs / f"{number}.txt").write_text(f"Alpha 中文 {number}", encoding="utf-8")
            db = connect(store / "index.sqlite3")
            add_root(db, str(docs))
            root = db.execute("SELECT id,path FROM roots").fetchone()
            scan_root(db, root["id"], root["path"])
            root_id = root["id"]
            db.close()
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "docfetcher.mcp_server"],
                cwd=ROOT,
                env={"LOCALAPPDATA": str(local), "PYTHONDONTWRITEBYTECODE": "1"},
            )
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as client:
                    await client.initialize()
                    tools = await client.list_tools()
                    self.assertEqual({tool.name for tool in tools.tools},
                                     {"list_index_directories", "search_documents", "read_indexed_document"})
                    self.assertTrue(all(tool.annotations.read_only_hint for tool in tools.tools))
                    directories = await client.call_tool("list_index_directories")
                    self.assertFalse(directories.is_error)
                    self.assertEqual(directories.structured_content["result"][0]["id"], root_id)

                    first = await client.call_tool("search_documents", {
                        "query": "alpha 中文", "root_id": root_id, "limit": 2
                    })
                    self.assertFalse(first.is_error)
                    self.assertTrue(first.structured_content["has_more"])
                    results = first.structured_content["results"]
                    self.assertEqual(len(results), 2)
                    second = await client.call_tool("search_documents", {
                        "query": "alpha 中文", "root_id": root_id, "limit": 2, "offset": 2
                    })
                    self.assertEqual(len(second.structured_content["results"]), 1)
                    self.assertFalse(second.structured_content["has_more"])

                    document = await client.call_tool("read_indexed_document", {
                        "document_id": results[0]["id"], "offset": 6, "length": 2
                    })
                    self.assertFalse(document.is_error)
                    self.assertEqual(document.structured_content["text"], "中文")
                    self.assertTrue(document.structured_content["has_more"])

                    (docs / "new.txt").write_text("Alpha 新索引", encoding="utf-8")
                    db = connect(store / "index.sqlite3")
                    try:
                        scan_root(db, root_id, str(docs))
                    finally:
                        db.close()
                    updated = await client.call_tool("search_documents", {"query": "新索引"})
                    self.assertEqual(len(updated.structured_content["results"]), 1)

                    for name, args in (
                        ("search_documents", {"query": ""}),
                        ("search_documents", {"query": "alpha", "limit": 101}),
                        ("search_documents", {"query": "alpha", "root_id": 999999}),
                        ("read_indexed_document", {"document_id": 999999}),
                        ("read_indexed_document", {"document_id": 1, "offset": -1}),
                    ):
                        with self.subTest(name=name, args=args):
                            result = await client.call_tool(name, args)
                            self.assertTrue(result.is_error)

    def test_readonly_connection_and_missing_index(self):
        with tempfile.TemporaryDirectory() as temp:
            local = Path(temp)
            with mock.patch.dict(os.environ, {"LOCALAPPDATA": str(local)}):
                with self.assertRaisesRegex(ToolError, "索引不存在"):
                    open_index()
                self.assertFalse((local / "PythonDocFetcher").exists())
                store = local / "PythonDocFetcher"
                store.mkdir()
                db = connect(store / "index.sqlite3")
                db.close()
                db = open_index()
                try:
                    with self.assertRaises(sqlite3.OperationalError):
                        db.execute("INSERT INTO roots(path) VALUES ('forbidden')")
                finally:
                    db.close()


if __name__ == "__main__":
    unittest.main()
