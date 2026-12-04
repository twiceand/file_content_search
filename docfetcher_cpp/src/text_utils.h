#pragma once

#include <string>
#include <filesystem>

class TextUtils {
public:
    // Case-insensitive normalize (ASCII A-Z -> a-z)
    static std::string normalize_text(const std::string& text);

    // Encoding detection and conversion
    static std::string detect_and_decode(const std::vector<uint8_t>& data);

    // Unicode handling
    static bool is_valid_utf8(const std::string& str);
    static std::string to_utf8_from_utf16(const std::u16string& utf16);
};
