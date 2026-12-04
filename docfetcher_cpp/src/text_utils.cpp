#include "text_utils.h"
#include <algorithm>
#include <cctype>
#include <locale>

std::string TextUtils::normalize_text(const std::string& text) {
    std::string result = text;
    std::transform(result.begin(), result.end(), result.begin(),
                   [](unsigned char c) { return std::tolower(c); });
    return result;
}

std::string TextUtils::detect_and_decode(const std::vector<uint8_t>& data) {
    if (data.empty()) {
        return "";
    }

    // Try UTF-8 first
    if (is_valid_utf8(std::string(data.begin(), data.end()))) {
        return std::string(data.begin(), data.end());
    }

    // Fallback: treat as Latin-1 (single byte per character)
    std::string result;
    for (uint8_t byte : data) {
        result += static_cast<char>(byte);
    }
    return result;
}

bool TextUtils::is_valid_utf8(const std::string& str) {
    for (size_t i = 0; i < str.length(); ) {
        unsigned char c = str[i];

        if ((c & 0x80) == 0) {
            // Single-byte character (ASCII)
            i++;
        } else if ((c & 0xE0) == 0xC0) {
            // Two-byte character
            if (i + 1 >= str.length() || (str[i + 1] & 0xC0) != 0x80) {
                return false;
            }
            i += 2;
        } else if ((c & 0xF0) == 0xE0) {
            // Three-byte character
            if (i + 2 >= str.length() || (str[i + 1] & 0xC0) != 0x80 ||
                (str[i + 2] & 0xC0) != 0x80) {
                return false;
            }
            i += 3;
        } else if ((c & 0xF8) == 0xF0) {
            // Four-byte character
            if (i + 3 >= str.length() || (str[i + 1] & 0xC0) != 0x80 ||
                (str[i + 2] & 0xC0) != 0x80 || (str[i + 3] & 0xC0) != 0x80) {
                return false;
            }
            i += 4;
        } else {
            return false;
        }
    }
    return true;
}

std::string TextUtils::to_utf8_from_utf16(const std::u16string& utf16) {
    std::string utf8;
    for (char16_t c : utf16) {
        if (c < 0x80) {
            utf8 += static_cast<char>(c);
        } else if (c < 0x800) {
            utf8 += static_cast<char>(0xC0 | (c >> 6));
            utf8 += static_cast<char>(0x80 | (c & 0x3F));
        } else if (c < 0xDC00 || c >= 0xE000) {
            utf8 += static_cast<char>(0xE0 | (c >> 12));
            utf8 += static_cast<char>(0x80 | ((c >> 6) & 0x3F));
            utf8 += static_cast<char>(0x80 | (c & 0x3F));
        }
    }
    return utf8;
}
