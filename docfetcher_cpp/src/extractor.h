#pragma once

#include <string>
#include <vector>
#include <filesystem>

class TextExtractor {
public:
    // Extract text from various file formats
    static std::string extract_from_file(const std::filesystem::path& path);

private:
    // Format-specific extractors
    static std::string extract_text_file(const std::filesystem::path& path);
    static std::string extract_html_file(const std::filesystem::path& path);
    static std::string extract_pdf(const std::filesystem::path& path);
    static std::string extract_docx(const std::filesystem::path& path);
    static std::string extract_xlsx(const std::filesystem::path& path);
    static std::string extract_pptx(const std::filesystem::path& path);

    // Helper
    static std::string read_text_with_fallback(const std::filesystem::path& path);
};
