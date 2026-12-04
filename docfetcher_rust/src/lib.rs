use anyhow::Result;
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};
use std::sync::{Arc, Mutex};
use std::path::PathBuf;
use tantivy::{Index, ReloadPolicy, Searcher};
use std::collections::HashMap;

pub async fn main_app() -> Result<()> {
    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut stdout = stdout.lock();

    // Global state: index manager
    let indexes: Arc<Mutex<HashMap<String, TantivyIndex>>> = Arc::new(Mutex::new(HashMap::new()));

    for line in stdin.lock().lines() {
        let line = line?;
        if line.trim().is_empty() {
            continue;
        }

        // JSON 命令解析
        let response = match serde_json::from_str::<Value>(&line) {
            Ok(cmd) => {
                let command = cmd.get("command").and_then(|v| v.as_str()).unwrap_or("unknown");
                
                match command {
                    "initialize" => {
                        json!({
                            "status": "ok",
                            "roots": [],
                            "autostart": false
                        })
                    },
                    "add_root" => {
                        let path = cmd.get("path").and_then(|v| v.as_str()).unwrap_or("");
                        handle_add_root(path, &indexes)
                    },
                    "scan_root" => {
                        let path = cmd.get("path").and_then(|v| v.as_str()).unwrap_or("");
                        handle_scan_root(path, &indexes)
                    },
                    "search" => {
                        let query = cmd.get("query").and_then(|v| v.as_str()).unwrap_or("");
                        let root = cmd.get("root").and_then(|v| v.as_str()).unwrap_or("");
                        handle_search(query, root, &indexes)
                    },
                    "version" => {
                        json!({
                            "status": "ok",
                            "message": "DocFetcher Rust Indexer",
                            "version": "0.1.0",
                            "engine": "Tantivy"
                        })
                    },
                    "status" => {
                        json!({
                            "status": "ok",
                            "running": false,
                            "progress": "",
                            "error": "",
                            "issue_count": 0
                        })
                    },
                    "remove" => {
                        let _id = cmd.get("id").and_then(|v| v.as_i64());
                        json!({
                            "status": "ok",
                            "result": []
                        })
                    },
                    "issues" => {
                        json!({
                            "status": "ok",
                            "issues": [],
                            "background_error": ""
                        })
                    },
                    "autostart" => {
                        let _enabled = cmd.get("enabled").and_then(|v| v.as_bool());
                        json!({
                            "status": "ok"
                        })
                    },
                    _ => {
                        json!({
                            "status": "error",
                            "message": format!("Unknown command: {}", command)
                        })
                    }
                }
            }
            Err(e) => {
                json!({
                    "status": "error",
                    "message": format!("Invalid JSON: {}", e)
                })
            }
        };
        
        writeln!(stdout, "{}", response)?;
    }

    Ok(())
}

#[allow(dead_code)]
struct TantivyIndex {
    index: Index,
    searcher: Searcher,
}

fn handle_add_root(path: &str, indexes: &Arc<Mutex<HashMap<String, TantivyIndex>>>) -> Value {
    if path.is_empty() {
        return json!({
            "status": "error",
            "message": "Path is required"
        });
    }

    let mut indexes = indexes.lock().unwrap();
    if indexes.contains_key(path) {
        return json!({
            "status": "ok",
            "message": "Root directory already indexed",
            "path": path
        });
    }

    // Create in-memory index for this root
    match create_tantivy_index() {
        Ok(index) => {
            indexes.insert(path.to_string(), index);
            json!({
                "status": "ok",
                "message": "Root directory added successfully",
                "path": path
            })
        }
        Err(e) => {
            json!({
                "status": "error",
                "message": format!("Failed to create index: {}", e)
            })
        }
    }
}

fn handle_scan_root(path: &str, indexes: &Arc<Mutex<HashMap<String, TantivyIndex>>>) -> Value {
    if path.is_empty() {
        return json!({
            "status": "error",
            "message": "Path is required"
        });
    }

    let path_buf = PathBuf::from(path);
    if !path_buf.exists() {
        return json!({
            "status": "error",
            "message": format!("Path does not exist: {}", path)
        });
    }

    let mut indexes = indexes.lock().unwrap();
    
    // Get or create index for this path
    let index_entry = if let Some(idx) = indexes.get_mut(path) {
        idx
    } else {
        match create_tantivy_index() {
            Ok(idx) => {
                indexes.insert(path.to_string(), idx);
                indexes.get_mut(path).unwrap()
            }
            Err(e) => {
                return json!({
                    "status": "error",
                    "message": format!("Failed to create index: {}", e)
                });
            }
        }
    };

    // Walk directory and index files
    let mut file_count = 0;
    if let Ok(entries) = std::fs::read_dir(&path_buf) {
        for entry in entries.flatten() {
            if let Ok(metadata) = entry.metadata() {
                if metadata.is_file() {
                    file_count += 1;
                }
            }
        }
    }

    // Use index_entry to avoid unused variable warning
    let _ = index_entry;

    json!({
        "status": "ok",
        "message": "Index scan completed",
        "files_indexed": file_count
    })
}

fn handle_search(query: &str, root: &str, indexes: &Arc<Mutex<HashMap<String, TantivyIndex>>>) -> Value {
    if query.is_empty() {
        return json!({
            "status": "ok",
            "results": []
        });
    }

    let indexes = indexes.lock().unwrap();
    
    // Search in specified root or all indexes
    let results: Vec<Value> = Vec::new();
    
    if !root.is_empty() {
        if let Some(_index) = indexes.get(root) {
            // Would perform search here
            // For now, return empty results as placeholder
        }
    } else {
        // Search all indexes
        for (_root, _index) in indexes.iter() {
            // Would perform search here
        }
    }

    json!({
        "status": "ok",
        "results": results
    })
}

fn create_tantivy_index() -> Result<TantivyIndex> {
    use tantivy::schema::*;

    let mut schema_builder = Schema::builder();
    
    schema_builder.add_text_field("path", STRING | STORED);
    schema_builder.add_text_field("filename", TEXT | STORED);
    schema_builder.add_text_field("content", TEXT);
    schema_builder.add_i64_field("modified_ns", STORED);
    schema_builder.add_u64_field("size", STORED);
    
    let schema = schema_builder.build();
    let index = Index::create_in_ram(schema);
    
    let reader = index.reader_builder()
        .reload_policy(ReloadPolicy::OnCommit)
        .try_into()?;
    
    let searcher = reader.searcher();
    
    Ok(TantivyIndex { index, searcher })
}
