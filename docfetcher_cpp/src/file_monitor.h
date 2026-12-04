#pragma once

#include <filesystem>
#include <vector>
#include <chrono>

class FileMonitor {
public:
    struct FileChange {
        enum class Type { Added, Modified, Deleted };
        Type type;
        std::filesystem::path path;
        std::chrono::system_clock::time_point time;
    };

    explicit FileMonitor(const std::filesystem::path& root);
    
    // Get list of changed files since last check
    std::vector<FileChange> get_changes();

private:
    std::filesystem::path root_;
    std::chrono::system_clock::time_point last_check_;
};
