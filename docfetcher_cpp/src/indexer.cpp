#include "indexer.h"

FileIndexer::FileIndexer(Database& db) : db_(db) {}

void FileIndexer::scan_root(int root_id, const std::filesystem::path& root_path) {
    // TODO: Implement recursive directory scanning
}

void FileIndexer::update_root(int root_id, const std::filesystem::path& root_path) {
    // TODO: Implement incremental update
}

bool FileIndexer::is_supported(const std::string& extension) const {
    // TODO: Check if extension is in SUPPORTED_EXTENSIONS
    return false;
}
