cmake_minimum_required(VERSION 3.15)
project(DocFetcherCore 
        VERSION 1.0.0
        LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Options
option(DOCFETCHER_BUILD_TESTS "Build test suite" ON)

# Try to find packages, but don't fail if not found
find_package(SQLite3 QUIET)
find_package(ZLIB QUIET)
find_package(pugixml QUIET)
find_package(nlohmann_json QUIET)

# If packages not found, provide helpful message
if(NOT SQLite3_FOUND)
    message(WARNING "SQLite3 not found. Please install it:")
    message(WARNING "  Windows: vcpkg install sqlite3")
    message(WARNING "  Linux: sudo apt-get install libsqlite3-dev")
    message(WARNING "  macOS: brew install sqlite3")
endif()

# Core library
add_library(docfetcher_core STATIC
    src/text_utils.cpp
    src/text_utils.h
)

target_include_directories(docfetcher_core PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}/src
)

# Add optional libraries only if found
if(SQLite3_FOUND)
    target_sources(docfetcher_core PRIVATE
        src/database.cpp
        src/database.h
    )
    target_link_libraries(docfetcher_core PUBLIC SQLite::SQLite3)
endif()

if(ZLIB_FOUND AND pugixml_FOUND)
    target_sources(docfetcher_core PRIVATE
        src/extractor.cpp
        src/extractor.h
    )
    target_link_libraries(docfetcher_core PUBLIC ZLIB::ZLIB pugixml::pugixml)
endif()

target_sources(docfetcher_core PRIVATE
    src/indexer.cpp
    src/indexer.h
    src/file_monitor.cpp
    src/file_monitor.h
)

# Executable for command-line and IPC
if(SQLite3_FOUND AND nlohmann_json_FOUND AND ZLIB_FOUND AND pugixml_FOUND)
    add_executable(docfetcher_indexer
        src/main.cpp
    )

    target_link_libraries(docfetcher_indexer PRIVATE
        docfetcher_core
        nlohmann_json::nlohmann_json
    )
else()
    message(WARNING "Cannot build docfetcher_indexer executable. Missing dependencies:")
    if(NOT SQLite3_FOUND)
        message(WARNING "  - SQLite3")
    endif()
    if(NOT nlohmann_json_FOUND)
        message(WARNING "  - nlohmann_json")
    endif()
    if(NOT ZLIB_FOUND)
        message(WARNING "  - ZLIB")
    endif()
    if(NOT pugixml_FOUND)
        message(WARNING "  - pugixml")
    endif()
endif()

# Tests (optional)
if(DOCFETCHER_BUILD_TESTS AND SQLite3_FOUND)
    enable_testing()
    if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/tests")
        add_executable(docfetcher_tests
            tests/test_text_utils.cpp
        )
        target_link_libraries(docfetcher_tests PRIVATE
            docfetcher_core
        )
        add_test(NAME docfetcher_tests COMMAND docfetcher_tests)
    endif()
endif()

# Installation
if(TARGET docfetcher_indexer)
    install(TARGETS docfetcher_indexer
            RUNTIME DESTINATION bin)
endif()
