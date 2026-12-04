#include "indexer.h"
#include "extractor.h"
#include "text_utils.h"
#include <iostream>
#include <chrono>

FileIndexer::FileIndexer(Database& db) : db_(db) {}

void FileIndexer::scan_root(int root_id, const std::filesystem::path& root_path) {
    if (!std::filesystem::exists(root_path)) {
        throw std::runtime_error("Root path does not exist: " + root_path.string());
    }

    if (!std::filesystem::is_directory(root_path)) {
        throw std::runtime_error("Root path is not a directory: " + root_path.string());
    }

    db_.clear_issues(root_id);
    int indexed_count = 0;

    for (const auto& entry : std::filesystem::recursive_directory_iterator(root_path)) {
        if (!entry.is_regular_file()) {
            continue;
        }

        std::string extension = entry.path().extension().string();
        if (!is_supported(extension)) {
            continue;
        }

        try {
            std::string text = TextExtractor::extract_from_file(entry.path());
            std::string normalized = TextUtils::normalize_text(text);

            IndexedDocument doc;
            doc.path = entry.path().string();
            doc.size = std::filesystem::file_size(entry.path());
            doc.modified_ns = std::chrono::system_clock::now().time_since_epoch().count();
            doc.text = text;
            doc.normalized = normalized;

            db_.insert_document(root_id, doc);
            indexed_count++;

            if (indexed_count % 100 == 0) {
                std::cout << "Indexed " << indexed_count << " files..." << std::endl;
            }
        } catch (const std::exception& e) {
            db_.insert_issue(root_id, entry.path().string(),
                           std::string("Failed to extract text: ") + e.what());
        }
    }

    std::cout << "Scan completed: " << indexed_count << " files indexed" << std::endl;
}

void FileIndexer::update_root(int root_id, const std::filesystem::path& root_path) {
    // For now, implement simple full re-scan
    // In production, would track modification times for incremental updates
    scan_root(root_id, root_path);
}

bool FileIndexer::is_supported(const std::string& extension) const {
    std::string ext_lower = extension;
    std::transform(ext_lower.begin(), ext_lower.end(), ext_lower.begin(),
                   [](unsigned char c) { return std::tolower(c); });

    for (const auto& supported : SUPPORTED_EXTENSIONS) {
        if (ext_lower == supported) {
            return true;
        }
    }
    return false;
}
