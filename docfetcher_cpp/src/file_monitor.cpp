#include "file_monitor.h"

FileMonitor::FileMonitor(const std::filesystem::path& root)
    : root_(root), last_check_(std::chrono::system_clock::now()) {}

std::vector<FileMonitor::FileChange> FileMonitor::get_changes() {
    // TODO: Implement change detection using Windows API
    return {};
}
