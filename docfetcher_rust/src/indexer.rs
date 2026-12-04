use crate::document::{Document, SearchResult};
use crate::extractor::{extract_text, SUPPORTED_EXTENSIONS};
use crate::error::IndexError;
use anyhow::Result;

use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};
use tantivy::{Index, IndexWriter, ReloadPolicy, Searcher, Term};
use tantivy::schema::*;
use tokio::task;
use walkdir::WalkDir;

pub struct Indexer {
    index: Index,
    writer: Arc<Mutex<Option<IndexWriter>>>,
    roots: Arc<Mutex<HashMap<usize, String>>>,
    settings: Arc<Mutex<HashMap<String, String>>>,
    next_root_id: Arc<Mutex<usize>>,
}

impl Indexer {
    pub fn new(index_path: &str) -> Result<Self> {
        let path = Path::new(index_path);
        
        // Create or open index
        let index = if path.exists() {
            Index::open_in_dir(path)?
        } else {
            std::fs::create_dir_all(path)?;
            Self::create_index(path)?
        };

        Ok(Self {
            index,
            writer: Arc::new(Mutex::new(None)),
            roots: Arc::new(Mutex::new(HashMap::new())),
            settings: Arc::new(Mutex::new(HashMap::new())),
            next_root_id: Arc::new(Mutex::new(1)),
        })
    }

    fn create_index(path: &Path) -> Result<Index> {
        let mut schema_builder = Schema::builder();
        schema_builder.add_text_field("path", TEXT | STORED);
        schema_builder.add_text_field("text", TEXT);
        schema_builder.add_text_field("normalized", TEXT);
        schema_builder.add_u64_field("size", STORED);
        schema_builder.add_u64_field("modified_ns", STORED);
        schema_builder.add_text_field("root_path", STORED);

        let schema = schema_builder.build();
        let index = Index::create_in_dir(path, schema)?;
        Ok(index)
    }

    pub async fn add_root(&mut self, path: &str) -> Result<()> {
        let path = std::fs::canonicalize(path)
            .map_err(|_| IndexError::InvalidPath(path.to_string()))?;
        
        if !path.is_dir() {
            return Err(IndexError::InvalidPath(format!("{} is not a directory", path.display())).into());
        }

        let path_str = path.to_string_lossy().to_string();
        let mut roots = self.roots.lock().unwrap();
        let mut next_id = self.next_root_id.lock().unwrap();
        
        let id = *next_id;
        *next_id += 1;
        
        roots.insert(id, path_str);
        Ok(())
    }

    pub async fn remove_root(&mut self, root_id: usize) -> Result<()> {
        let mut roots = self.roots.lock().unwrap();
        roots.remove(&root_id)
            .ok_or_else(|| IndexError::NotFound.into())
            .map(|_| ())
    }

    pub async fn get_roots(&self) -> Result<Vec<(usize, String)>> {
        let roots = self.roots.lock().unwrap();
        Ok(roots.iter().map(|(id, path)| (*id, path.clone())).collect())
    }

    pub async fn scan_root(&mut self, _root_id: usize, path: &str) -> Result<()> {
        let root_path = PathBuf::from(path);
        
        if !root_path.exists() {
            return Err(IndexError::InvalidPath(format!("{} does not exist", path)).into());
        }

        // Initialize writer
        let mut writer = self.index.writer(50_000_000)?;
        
        let schema = self.index.schema();
        let path_field = schema.get_field("path")?;
        let text_field = schema.get_field("text")?;
        let normalized_field = schema.get_field("normalized")?;
        let size_field = schema.get_field("size")?;
        let modified_ns_field = schema.get_field("modified_ns")?;
        let root_path_field = schema.get_field("root_path")?;

        let root_path_str = root_path.to_string_lossy().to_string();
        let root_path_clone = root_path_str.clone();

        // Walk directory and collect files to index
        for entry in WalkDir::new(&root_path)
            .into_iter()
            .filter_map(|e| e.ok())
            .filter(|e| e.path().is_file())
        {
            let path = entry.path();
            let ext = path.extension()
                .and_then(|e| e.to_str())
                .unwrap_or("")
                .to_lowercase();
            
            let ext_with_dot = format!(".{}", ext);
            if !SUPPORTED_EXTENSIONS.contains(&ext_with_dot.as_str()) {
                continue;
            }

            // Extract text
            match extract_text(path).await {
                Ok(text) => {
                    let normalized = text.to_lowercase();
                    let stat = std::fs::metadata(path)?;
                    
                    let mut doc = tantivy::doc!(
                        path_field => path.to_string_lossy().to_string(),
                        text_field => text,
                        normalized_field => normalized,
                        size_field => stat.len(),
                        modified_ns_field => stat.modified()?.duration_since(std::time::UNIX_EPOCH)?.as_nanos() as u64,
                        root_path_field => root_path_clone.clone()
                    );
                    
                    writer.add_document(doc)?;
                }
                Err(e) => {
                    eprintln!("Failed to extract text from {}: {}", path.display(), e);
                }
            }
        }

        writer.commit()?;
        self.index.reload()?;
        
        Ok(())
    }

    pub async fn search(&self, query_str: &str, limit: usize, offset: usize) -> Result<Vec<SearchResult>> {
        let searcher = self.index.reader()?
            .searcher();
        
        let query_parser = tantivy::query::QueryParser::for_index(
            &self.index,
            vec![self.index.schema().get_field("text")?],
        );
        
        let query = query_parser.parse_query(query_str)
            .map_err(|e| IndexError::InvalidQuery(e.to_string()))?;
        
        let top_docs = searcher.search(&query, &tantivy::collector::TopDocs::with_limit(limit))?;
        
        let mut results = Vec::new();
        let schema = self.index.schema();
        let path_field = schema.get_field("path")?;
        let size_field = schema.get_field("size")?;
        let modified_ns_field = schema.get_field("modified_ns")?;

        for (_score, doc_address) in top_docs {
            let doc = searcher.doc(doc_address)?;
            
            let path = doc.get_first(path_field)
                .and_then(|v| v.as_text())
                .unwrap_or("")
                .to_string();
            
            let size = doc.get_first(size_field)
                .and_then(|v| v.as_u64())
                .unwrap_or(0);
            
            let modified_ns = doc.get_first(modified_ns_field)
                .and_then(|v| v.as_u64())
                .unwrap_or(0);
            
            results.push(SearchResult {
                path,
                size,
                modified_ns,
            });
        }

        Ok(results)
    }

    pub async fn set_setting(&self, key: &str, value: &str) -> Result<()> {
        let mut settings = self.settings.lock().unwrap();
        settings.insert(key.to_string(), value.to_string());
        Ok(())
    }

    pub async fn get_setting(&self, key: &str) -> Result<Option<String>> {
        let settings = self.settings.lock().unwrap();
        Ok(settings.get(key).cloned())
    }
}
