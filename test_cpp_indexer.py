"""
Test script for C++ indexer integration

This script demonstrates how to use the C++ indexer from Python
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path


def test_cpp_indexer():
    """Test C++ indexer with sample data"""
    
    # Find indexer executable
    docfetcher_root = Path(__file__).parent.parent
    indexer_exe = docfetcher_root / "docfetcher_cpp" / "build" / "Release" / "docfetcher_indexer.exe"
    
    if not indexer_exe.exists():
        print(f"Error: Indexer not found at {indexer_exe}")
        print("Please build the C++ project first:")
        print("  cd docfetcher_cpp")
        print("  .\\build.ps1")
        return False
    
    print(f"Found indexer: {indexer_exe}")
    
    # Create temporary database
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        
        # Create test documents
        test_dir = Path(tmpdir) / "documents"
        test_dir.mkdir()
        
        (test_dir / "file1.txt").write_text("Hello World\nThis is a test document")
        (test_dir / "file2.txt").write_text("Another test file with some content")
        (test_dir / "file3.md").write_text("# Markdown File\n\nThis is a markdown document with text")
        
        # Create subdirectory
        subdir = test_dir / "subdir"
        subdir.mkdir()
        (subdir / "file4.txt").write_text("Nested file content")
        
        print(f"\nCreated test documents in: {test_dir}")
        print(f"Database path: {db_path}")
        
        # Start indexer process
        try:
            process = subprocess.Popen(
                [str(indexer_exe), str(db_path)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
        except OSError as e:
            print(f"Error: Failed to start indexer: {e}")
            return False
        
        try:
            # Test: add_root
            print("\n=== Testing: add_root ===")
            request = {"command": "add_root", "path": str(test_dir)}
            process.stdin.write(json.dumps(request) + "\n")
            process.stdin.flush()
            response = json.loads(process.stdout.readline())
            print(f"Response: {json.dumps(response, indent=2)}")
            
            if response.get("status") != "ok":
                print("Error: Failed to add root")
                return False
            
            # Test: get_roots
            print("\n=== Testing: get_roots ===")
            request = {"command": "get_roots"}
            process.stdin.write(json.dumps(request) + "\n")
            process.stdin.flush()
            response = json.loads(process.stdout.readline())
            print(f"Response: {json.dumps(response, indent=2)}")
            
            if not response.get("roots"):
                print("Error: No roots returned")
                return False
            
            root_id = response["roots"][0]["id"]
            print(f"Root ID: {root_id}")
            
            # Test: scan_root
            print(f"\n=== Testing: scan_root ===")
            request = {"command": "scan_root", "root_id": root_id, "path": str(test_dir)}
            process.stdin.write(json.dumps(request) + "\n")
            process.stdin.flush()
            response = json.loads(process.stdout.readline())
            print(f"Response: {json.dumps(response, indent=2)}")
            
            if response.get("status") != "ok":
                print("Error: Failed to scan root")
                return False
            
            # Test: search
            print("\n=== Testing: search ===")
            request = {"command": "search", "query": "test", "limit": 10}
            process.stdin.write(json.dumps(request) + "\n")
            process.stdin.flush()
            response = json.loads(process.stdout.readline())
            print(f"Response: {json.dumps(response, indent=2)}")
            
            if response.get("status") != "ok":
                print("Error: Search failed")
                return False
            
            results = response.get("results", [])
            print(f"Found {len(results)} documents containing 'test'")
            
            # Test: get_setting / set_setting
            print("\n=== Testing: set_setting ===")
            request = {"command": "set_setting", "key": "test_key", "value": "test_value"}
            process.stdin.write(json.dumps(request) + "\n")
            process.stdin.flush()
            response = json.loads(process.stdout.readline())
            print(f"Response: {json.dumps(response, indent=2)}")
            
            print("\n=== Testing: get_setting ===")
            request = {"command": "get_setting", "key": "test_key"}
            process.stdin.write(json.dumps(request) + "\n")
            process.stdin.flush()
            response = json.loads(process.stdout.readline())
            print(f"Response: {json.dumps(response, indent=2)}")
            
            if response.get("value") != "test_value":
                print("Error: Setting value mismatch")
                return False
            
            print("\n✓ All tests passed!")
            return True
            
        except (json.JSONDecodeError, OSError) as e:
            print(f"Error: {e}")
            stderr = process.stderr.read()
            if stderr:
                print(f"Stderr: {stderr}")
            return False
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()


if __name__ == "__main__":
    success = test_cpp_indexer()
    sys.exit(0 if success else 1)
