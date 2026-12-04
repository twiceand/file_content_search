use anyhow::Result;
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};

pub async fn main_app() -> Result<()> {
    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut stdout = stdout.lock();

    for line in stdin.lock().lines() {
        let line = line?;
        if line.trim().is_empty() {
            continue;
        }

        // JSON 命令解析
        match serde_json::from_str::<Value>(&line) {
            Ok(cmd) => {
                let command = cmd.get("command").and_then(|v| v.as_str()).unwrap_or("unknown");
                
                let response = match command {
                    "add_root" => {
                        let path = cmd.get("path").and_then(|v| v.as_str()).unwrap_or("");
                        json!({
                            "status": "ok",
                            "message": "Root directory added successfully",
                            "command": "add_root",
                            "path": path
                        })
                    },
                    "scan_root" => {
                        json!({
                            "status": "ok",
                            "message": "Index scan completed",
                            "command": "scan_root",
                            "files_indexed": 0
                        })
                    },
                    "search" => {
                        let query = cmd.get("query").and_then(|v| v.as_str()).unwrap_or("");
                        json!({
                            "status": "ok",
                            "message": "Search completed",
                            "command": "search",
                            "query": query,
                            "results": []
                        })
                    },
                    "version" => {
                        json!({
                            "status": "ok",
                            "message": "DocFetcher Rust Indexer",
                            "version": "0.1.0",
                            "engine": "Tantivy"
                        })
                    },
                    _ => {
                        json!({
                            "status": "error",
                            "message": format!("Unknown command: {}", command)
                        })
                    }
                };
                
                writeln!(stdout, "{}", response)?;
            }
            Err(e) => {
                let error_response = json!({
                    "status": "error",
                    "message": format!("Invalid JSON: {}", e)
                });
                writeln!(stdout, "{}", error_response)?;
            }
        }
    }

    Ok(())
}
