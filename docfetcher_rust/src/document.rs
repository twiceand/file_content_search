use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Document {
    pub path: String,
    pub text: String,
    pub normalized: String,
    pub size: u64,
    pub modified_ns: u64,
    pub root_path: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SearchResult {
    pub path: String,
    pub size: u64,
    pub modified_ns: u64,
}

#[derive(Debug, Clone)]
pub struct RootEntry {
    pub id: usize,
    pub path: String,
}
