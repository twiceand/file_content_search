#include "extractor.h"

std::string TextExtractor::extract_from_file(const std::filesystem::path& path) {
    // TODO: Dispatch based on file extension
    return "";
}

std::string TextExtractor::extract_text_file(const std::filesystem::path& path) {
    // TODO: Implement
    return "";
}

std::string TextExtractor::extract_html_file(const std::filesystem::path& path) {
    // TODO: Implement HTML parsing
    return "";
}

std::string TextExtractor::extract_pdf(const std::filesystem::path& path) {
    // TODO: Implement PDF extraction
    return "";
}

std::string TextExtractor::extract_docx(const std::filesystem::path& path) {
    // TODO: Implement DOCX extraction (ZIP + XML)
    return "";
}

std::string TextExtractor::extract_xlsx(const std::filesystem::path& path) {
    // TODO: Implement XLSX extraction (ZIP + XML)
    return "";
}

std::string TextExtractor::extract_pptx(const std::filesystem::path& path) {
    // TODO: Implement PPTX extraction (ZIP + XML)
    return "";
}

std::string TextExtractor::read_text_with_fallback(const std::filesystem::path& path) {
    // TODO: Try UTF-8, fallback to GB18030
    return "";
}
