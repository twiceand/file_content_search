mod indexer;
mod extractor;
mod document;
mod error;

use std::io::{self, BufRead};
use serde_json::{json, Value};
use anyhow::Result;

use indexer::Indexer;

#[tokio::main]
async fn main() -> Result<()> {
    // Initialize logging
    tracing_subscriber::fmt::init();

    let db_path = std::env::args().nth(1).unwrap_or("docfetcher.tantivy".to_string());
    
    // Create indexer
    let mut indexer = Indexer::new(&db_path)?;
    
    // Read JSON commands from stdin
    let stdin = io::stdin();
    for line in stdin.lock().lines() {
        let line = match line {
            Ok(l) => l,
            Err(e) => {
                eprintln!("Error reading stdin: {}", e);
                continue;
            }
        };

        if line.trim().is_empty() {
            continue;
        }

        let response = match serde_json::from_str::<Value>(&line) {
            Ok(cmd) => handle_command(&mut indexer, cmd).await,
            Err(e) => json!({
                "status": "error",
                "message": format!("JSON parse error: {}", e)
            }),
        };

        // Write response to stdout
        println!("{}", response.to_string());
    }

    Ok(())
}

async fn handle_command(indexer: &mut Indexer, cmd: Value) -> Value {
    let command = match cmd.get("command").and_then(|v| v.as_str()) {
        Some(c) => c,
        None => return json!({"status": "error", "message": "Missing command field"}),
    };

    match command {
        "add_root" => {
            let path = match cmd.get("path").and_then(|v| v.as_str()) {
                Some(p) => p,
                None => return json!({"status": "error", "message": "Missing path field"}),
            };
            
            match indexer.add_root(path).await {
                Ok(_) => json!({"status": "ok", "message": "Root added successfully"}),
                Err(e) => json!({"status": "error", "message": e.to_string()}),
            }
        }

        "remove_root" => {
            let root_id = match cmd.get("root_id").and_then(|v| v.as_i64()) {
                Some(id) => id as usize,
                None => return json!({"status": "error", "message": "Missing root_id field"}),
            };
            
            match indexer.remove_root(root_id).await {
                Ok(_) => json!({"status": "ok", "message": "Root removed successfully"}),
                Err(e) => json!({"status": "error", "message": e.to_string()}),
            }
        }

        "get_roots" => {
            match indexer.get_roots().await {
                Ok(roots) => json!({
                    "status": "ok",
                    "roots": roots.iter().map(|(id, path)| {
                        json!({"id": id, "path": path})
                    }).collect::<Vec<_>>()
                }),
                Err(e) => json!({"status": "error", "message": e.to_string()}),
            }
        }

        "scan_root" => {
            let root_id = match cmd.get("root_id").and_then(|v| v.as_i64()) {
                Some(id) => id as usize,
                None => return json!({"status": "error", "message": "Missing root_id field"}),
            };

            let path = match cmd.get("path").and_then(|v| v.as_str()) {
                Some(p) => p,
                None => return json!({"status": "error", "message": "Missing path field"}),
            };

            match indexer.scan_root(root_id, path).await {
                Ok(_) => json!({"status": "ok", "message": "Root scanning completed"}),
                Err(e) => json!({"status": "error", "message": e.to_string()}),
            }
        }

        "search" => {
            let query = match cmd.get("query").and_then(|v| v.as_str()) {
                Some(q) => q,
                None => return json!({"status": "error", "message": "Missing query field"}),
            };

            let limit = cmd.get("limit").and_then(|v| v.as_u64()).unwrap_or(50) as usize;
            let offset = cmd.get("offset").and_then(|v| v.as_u64()).unwrap_or(0) as usize;

            match indexer.search(query, limit, offset).await {
                Ok(results) => json!({
                    "status": "ok",
                    "results": results.iter().map(|doc| {
                        json!({
                            "path": &doc.path,
                            "size": doc.size,
                            "modified_ns": doc.modified_ns
                        })
                    }).collect::<Vec<_>>(),
                    "count": results.len()
                }),
                Err(e) => json!({"status": "error", "message": e.to_string()}),
            }
        }

        "set_setting" => {
            let key = match cmd.get("key").and_then(|v| v.as_str()) {
                Some(k) => k,
                None => return json!({"status": "error", "message": "Missing key field"}),
            };

            let value = match cmd.get("value").and_then(|v| v.as_str()) {
                Some(v) => v,
                None => return json!({"status": "error", "message": "Missing value field"}),
            };

            match indexer.set_setting(key, value).await {
                Ok(_) => json!({"status": "ok", "message": "Setting saved"}),
                Err(e) => json!({"status": "error", "message": e.to_string()}),
            }
        }

        "get_setting" => {
            let key = match cmd.get("key").and_then(|v| v.as_str()) {
                Some(k) => k,
                None => return json!({"status": "error", "message": "Missing key field"}),
            };

            let default = cmd.get("default").and_then(|v| v.as_str()).unwrap_or("");

            match indexer.get_setting(key).await {
                Ok(value) => json!({
                    "status": "ok",
                    "value": value.unwrap_or_else(|| default.to_string())
                }),
                Err(e) => json!({"status": "error", "message": e.to_string()}),
            }
        }

        _ => json!({"status": "error", "message": format!("Unknown command: {}", command)}),
    }
}
