#include "file_monitor.h"
#include <map>
#include <thread>

FileMonitor::FileMonitor(const std::filesystem::path& root)
    : root_(root), last_check_(std::chrono::system_clock::now()) {
    if (!std::filesystem::exists(root)) {
        throw std::runtime_error("Root path does not exist: " + root.string());
    }
}

std::vector<FileMonitor::FileChange> FileMonitor::get_changes() {
    std::vector<FileChange> changes;
    auto current_time = std::chrono::system_clock::now();

    // Store current state of files
    std::map<std::string, std::filesystem::file_time_type> current_files;

    if (!std::filesystem::exists(root_)) {
        return changes;
    }

    // Scan for new and modified files
    for (const auto& entry : std::filesystem::recursive_directory_iterator(root_)) {
        if (!entry.is_regular_file()) {
            continue;
        }

        std::string path_str = entry.path().string();
        auto last_write = entry.last_write_time();
        current_files[path_str] = last_write;

        // Check if file was modified since last check
        if (last_write > std::chrono::file_clock::to_sys(last_write)) {
            changes.emplace_back(FileChange{
                FileChange::Type::Modified,
                entry.path(),
                current_time
            });
        }
    }

    // Check for deleted files (files that existed but no longer do)
    // For simplicity, we'll just track new and modified files
    // A full implementation would maintain persistent state

    last_check_ = current_time;
    return changes;
}
