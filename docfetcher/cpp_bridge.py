"""
Integration layer to call C++ indexer from Python
"""
import json
import subprocess
import os
import sys
from pathlib import Path
from typing import Dict, List, Any, Optional

class CppIndexerProcess:
    """Manages communication with C++ indexer process"""
    
    def __init__(self, indexer_exe: str, db_path: str = "docfetcher.db"):
        """
        Initialize C++ indexer process
        
        Args:
            indexer_exe: Path to docfetcher_indexer.exe
            db_path: Path to SQLite database
        """
        self.indexer_exe = Path(indexer_exe)
        self.db_path = db_path
        self.process: Optional[subprocess.Popen] = None
        
        if not self.indexer_exe.exists():
            raise FileNotFoundError(f"Indexer not found: {indexer_exe}")
    
    def start(self):
        """Start the indexer process"""
        if self.process is not None:
            return
        
        try:
            self.process = subprocess.Popen(
                [str(self.indexer_exe), self.db_path],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                encoding='utf-8'
            )
        except OSError as e:
            raise RuntimeError(f"Failed to start indexer: {e}")
    
    def stop(self):
        """Stop the indexer process"""
        if self.process is not None:
            try:
                self.process.terminate()
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
            self.process = None
    
    def execute_command(self, command: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute a command in the indexer process
        
        Args:
            command: Command dictionary
            
        Returns:
            Response from indexer
        """
        if self.process is None:
            self.start()
        
        try:
            # Send command as JSON
            self.process.stdin.write(json.dumps(command) + '\n')
            self.process.stdin.flush()
            
            # Read response
            response_line = self.process.stdout.readline()
            if not response_line:
                raise RuntimeError("Indexer process closed unexpectedly")
            
            response = json.loads(response_line)
            return response
        except (json.JSONDecodeError, OSError) as e:
            raise RuntimeError(f"Failed to execute command: {e}")
    
    def add_root(self, path: str) -> Dict[str, Any]:
        """Add a root directory to index"""
        return self.execute_command({
            "command": "add_root",
            "path": path
        })
    
    def remove_root(self, root_id: int) -> Dict[str, Any]:
        """Remove a root directory"""
        return self.execute_command({
            "command": "remove_root",
            "root_id": root_id
        })
    
    def get_roots(self) -> List[Dict[str, Any]]:
        """Get all root directories"""
        response = self.execute_command({
            "command": "get_roots"
        })
        return response.get("roots", [])
    
    def scan_root(self, root_id: int, path: str) -> Dict[str, Any]:
        """Scan and index a root directory"""
        return self.execute_command({
            "command": "scan_root",
            "root_id": root_id,
            "path": path
        })
    
    def search(self, query: str, limit: int = 50, offset: int = 0) -> Dict[str, Any]:
        """Search for documents"""
        response = self.execute_command({
            "command": "search",
            "query": query,
            "limit": limit,
            "offset": offset
        })
        return {
            "results": response.get("results", []),
            "count": response.get("count", 0)
        }
    
    def set_setting(self, key: str, value: str) -> Dict[str, Any]:
        """Set a setting"""
        return self.execute_command({
            "command": "set_setting",
            "key": key,
            "value": value
        })
    
    def get_setting(self, key: str, default: str = "") -> str:
        """Get a setting"""
        response = self.execute_command({
            "command": "get_setting",
            "key": key,
            "default": default
        })
        return response.get("value", default)
    
    def __enter__(self):
        self.start()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()
