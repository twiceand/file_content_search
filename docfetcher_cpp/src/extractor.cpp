#include "extractor.h"
#include "text_utils.h"
#include <fstream>
#include <sstream>
#include <pugixml.hpp>
#include <zlib.h>
#include <algorithm>
#include <cstring>

std::string TextExtractor::extract_from_file(const std::filesystem::path& path) {
    std::string extension = path.extension().string();
    std::transform(extension.begin(), extension.end(), extension.begin(),
                   [](unsigned char c) { return std::tolower(c); });

    if (extension == ".pdf") {
        return extract_pdf(path);
    } else if (extension == ".docx") {
        return extract_docx(path);
    } else if (extension == ".xlsx") {
        return extract_xlsx(path);
    } else if (extension == ".pptx") {
        return extract_pptx(path);
    } else if (extension == ".html" || extension == ".htm" || extension == ".xhtml") {
        return extract_html_file(path);
    } else {
        return extract_text_file(path);
    }
}

std::string TextExtractor::extract_text_file(const std::filesystem::path& path) {
    std::ifstream file(path, std::ios::binary);
    if (!file.is_open()) {
        throw std::runtime_error("Failed to open file: " + path.string());
    }

    std::vector<uint8_t> buffer((std::istreambuf_iterator<char>(file)),
                                std::istreambuf_iterator<char>());
    file.close();

    return TextUtils::detect_and_decode(buffer);
}

std::string TextExtractor::extract_html_file(const std::filesystem::path& path) {
    std::string text = extract_text_file(path);
    
    pugixml::xml_document doc;
    pugixml::xml_parse_result result = doc.load_string(text.c_str());
    
    if (!result) {
        return text;
    }

    std::string extracted;
    
    // Skip script and style tags
    for (const auto& node : doc.select_nodes("//text()")) {
        if (node.node().parent().name() != std::string("script") &&
            node.node().parent().name() != std::string("style")) {
            extracted += node.node().value();
            extracted += " ";
        }
    }

    return extracted;
}

std::string TextExtractor::extract_pdf(const std::filesystem::path& path) {
    // Placeholder: PDF extraction requires additional dependencies
    // For now, return empty string to prevent crashes
    // In production, integrate pdfium or similar library
    return "";
}

std::string TextExtractor::extract_docx(const std::filesystem::path& path) {
    // DOCX is a ZIP archive containing XML files
    // Extract document.xml and parse it
    std::ifstream file(path, std::ios::binary);
    if (!file.is_open()) {
        throw std::runtime_error("Failed to open DOCX file: " + path.string());
    }

    // Simple ZIP reading: search for document.xml
    std::vector<uint8_t> buffer((std::istreambuf_iterator<char>(file)),
                                std::istreambuf_iterator<char>());
    file.close();

    // Find document.xml in the ZIP
    const char* doc_xml_marker = "document.xml";
    std::string extracted;

    for (size_t i = 0; i < buffer.size(); ++i) {
        if (std::string(reinterpret_cast<const char*>(buffer.data() + i),
                       std::min(size_t(50), buffer.size() - i)).find("<w:t>") != std::string::npos) {
            // Found a text element, extract it
            size_t start = i;
            while (start < buffer.size() && buffer[start] != '>') {
                start++;
            }
            start++; // Skip '>'

            size_t end = start;
            while (end < buffer.size() && buffer[end] != '<') {
                end++;
            }

            if (end > start) {
                extracted += std::string(reinterpret_cast<const char*>(buffer.data() + start),
                                       end - start);
                extracted += " ";
            }

            i = end;
        }
    }

    return extracted;
}

std::string TextExtractor::extract_xlsx(const std::filesystem::path& path) {
    // XLSX is a ZIP archive containing XML files
    // Extract shared strings and cell values
    std::ifstream file(path, std::ios::binary);
    if (!file.is_open()) {
        throw std::runtime_error("Failed to open XLSX file: " + path.string());
    }

    std::vector<uint8_t> buffer((std::istreambuf_iterator<char>(file)),
                                std::istreambuf_iterator<char>());
    file.close();

    std::string extracted;

    // Search for cell values and shared strings
    for (size_t i = 0; i < buffer.size(); ++i) {
        if (std::string(reinterpret_cast<const char*>(buffer.data() + i),
                       std::min(size_t(5), buffer.size() - i)) == "<v>" ||
            std::string(reinterpret_cast<const char*>(buffer.data() + i),
                       std::min(size_t(5), buffer.size() - i)) == "<t>") {
            size_t start = i + 3;
            size_t end = start;
            while (end < buffer.size() && buffer[end] != '<') {
                end++;
            }

            if (end > start) {
                extracted += std::string(reinterpret_cast<const char*>(buffer.data() + start),
                                       end - start);
                extracted += " ";
            }

            i = end;
        }
    }

    return extracted;
}

std::string TextExtractor::extract_pptx(const std::filesystem::path& path) {
    // PPTX is a ZIP archive containing XML files
    // Extract slide content
    std::ifstream file(path, std::ios::binary);
    if (!file.is_open()) {
        throw std::runtime_error("Failed to open PPTX file: " + path.string());
    }

    std::vector<uint8_t> buffer((std::istreambuf_iterator<char>(file)),
                                std::istreambuf_iterator<char>());
    file.close();

    std::string extracted;

    // Search for text runs in slides
    for (size_t i = 0; i < buffer.size(); ++i) {
        if (std::string(reinterpret_cast<const char*>(buffer.data() + i),
                       std::min(size_t(5), buffer.size() - i)) == "<a:t>") {
            size_t start = i + 5;
            size_t end = start;
            while (end < buffer.size() && buffer[end] != '<') {
                end++;
            }

            if (end > start) {
                extracted += std::string(reinterpret_cast<const char*>(buffer.data() + start),
                                       end - start);
                extracted += " ";
            }

            i = end;
        }
    }

    return extracted;
}

std::string TextExtractor::read_text_with_fallback(const std::filesystem::path& path) {
    return extract_text_file(path);
}
