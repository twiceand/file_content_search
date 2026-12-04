#pragma once

#include "database.h"
#include <filesystem>
#include <vector>

class FileIndexer {
public:
    explicit FileIndexer(Database& db);

    // Scan a root directory and index all supported files
    void scan_root(int root_id, const std::filesystem::path& root_path);

    // Update index for changed files
    void update_root(int root_id, const std::filesystem::path& root_path);

private:
    Database& db_;

    static constexpr std::array<std::string_view, 50> SUPPORTED_EXTENSIONS = {
        ".txt", ".md", ".markdown", ".csv", ".tsv", ".json", ".xml", ".yaml",
        ".yml", ".ini", ".cfg", ".log", ".py", ".js", ".ts", ".tsx", ".jsx",
        ".java", ".c", ".h", ".cpp", ".hpp", ".cs", ".go", ".rs", ".sh",
        ".ps1", ".css", ".sql", ".bat", ".toml",
        ".html", ".htm", ".xhtml",
        ".pdf", ".docx", ".xlsx", ".pptx"
    };

    bool is_supported(const std::string& extension) const;
};
