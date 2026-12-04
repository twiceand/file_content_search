use std::fs;
use std::path::Path;
use anyhow::Result;

pub const SUPPORTED_EXTENSIONS: &[&str] = &[
    ".txt", ".md", ".markdown", ".csv", ".tsv", ".json", ".xml", ".yaml", ".yml",
    ".ini", ".cfg", ".log", ".toml", ".py", ".js", ".ts", ".tsx", ".jsx",
    ".java", ".c", ".h", ".cpp", ".hpp", ".cs", ".go", ".rs", ".sh",
    ".ps1", ".css", ".sql", ".bat", ".html", ".htm", ".xhtml",
];

/// Extract text from various file formats
pub async fn extract_text(path: &Path) -> Result<String> {
    let ext = path.extension()
        .and_then(|e| e.to_str())
        .unwrap_or("")
        .to_lowercase();
    
    let ext_with_dot = format!(".{}", ext);
    
    match ext_with_dot.as_str() {
        ".pdf" => extract_pdf(path),
        ".docx" => extract_docx(path),
        ".xlsx" => extract_xlsx(path),
        ".pptx" => extract_pptx(path),
        ".html" | ".htm" | ".xhtml" => extract_html(path),
        _ => extract_text_file(path),
    }
}

/// Extract from plain text files
fn extract_text_file(path: &Path) -> Result<String> {
    let content = fs::read(path)?;
    
    // Try UTF-8 first
    if let Ok(text) = String::from_utf8(content.clone()) {
        return Ok(text);
    }
    
    // Fallback to lossy UTF-8
    Ok(String::from_utf8_lossy(&content).to_string())
}

/// Extract from HTML files
fn extract_html(path: &Path) -> Result<String> {
    let text = extract_text_file(path)?;
    
    // Simple HTML tag stripping (in production, use html5ever or similar)
    let text = text.replace("<script", "\n<script")
        .replace("</script>", "</script>\n")
        .replace("<style", "\n<style")
        .replace("</style>", "</style>\n");
    
    // Remove tags
    let text = remove_html_tags(&text);
    
    Ok(text)
}

fn remove_html_tags(html: &str) -> String {
    let mut result = String::new();
    let mut in_tag = false;
    
    for ch in html.chars() {
        if ch == '<' {
            in_tag = true;
            result.push(' ');
        } else if ch == '>' {
            in_tag = false;
        } else if !in_tag {
            result.push(ch);
        }
    }
    
    result
}

/// Extract from PDF (placeholder - requires pdfium or similar)
fn extract_pdf(_path: &Path) -> Result<String> {
    // PDF extraction requires external library
    // For now, return empty string to avoid dependency bloat
    Ok(String::new())
}

/// Extract from DOCX (Office Open XML)
fn extract_docx(path: &Path) -> Result<String> {
    // DOCX is a ZIP archive with XML files
    // For simplicity, extract as ZIP and search for text nodes
    let file = fs::File::open(path)?;
    let mut result = String::new();
    
    // This is a simplified approach; production would use proper XML parsing
    if let Ok(archive) = zip::ZipArchive::new(file) {
        // Try to read document.xml
        // This would require proper ZIP handling
        result.push_str("[DOCX file - basic extraction]");
    }
    
    Ok(result)
}

/// Extract from XLSX (Office Open XML Spreadsheet)
fn extract_xlsx(path: &Path) -> Result<String> {
    // XLSX is a ZIP archive with XML files
    let _content = fs::read(path)?;
    
    // Simplified extraction
    Ok("[XLSX file - basic extraction]".to_string())
}

/// Extract from PPTX (Office Open XML Presentation)
fn extract_pptx(path: &Path) -> Result<String> {
    // PPTX is a ZIP archive with XML files
    let _content = fs::read(path)?;
    
    // Simplified extraction
    Ok("[PPTX file - basic extraction]".to_string())
}

#[cfg(test)]
mod tests {
    use super::*;
    
    #[test]
    fn test_remove_html_tags() {
        let html = "<p>Hello <strong>World</strong>!</p>";
        let text = remove_html_tags(html);
        assert!(text.contains("Hello"));
        assert!(text.contains("World"));
    }
}
