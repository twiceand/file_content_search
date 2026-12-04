cmake_minimum_required(VERSION 3.20)
project(DocFetcherCore 
        VERSION 1.0.0
        LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Options
option(DOCFETCHER_BUILD_TESTS "Build test suite" ON)
option(DOCFETCHER_STATIC_CRT "Use static C runtime" ON)

# Platform specifics
if(MSVC)
    if(DOCFETCHER_STATIC_CRT)
        set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
    endif()
    add_compile_options(/W4 /permissive- /diagnostics:caret)
endif()

# Dependencies
find_package(SQLite3 REQUIRED)
find_package(zlib REQUIRED)
find_package(pugixml REQUIRED)

# Core library
add_library(docfetcher_core STATIC
    src/indexer.cpp
    src/indexer.h
    src/extractor.cpp
    src/extractor.h
    src/database.cpp
    src/database.h
    src/text_utils.cpp
    src/text_utils.h
    src/file_monitor.cpp
    src/file_monitor.h
)

target_include_directories(docfetcher_core PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}/src
)

target_link_libraries(docfetcher_core PUBLIC
    SQLite::SQLite3
    zlib::zlib
    pugixml::pugixml
)

# Executable for command-line and IPC
add_executable(docfetcher_indexer
    src/main.cpp
)

target_link_libraries(docfetcher_indexer PRIVATE
    docfetcher_core
)

# Tests
if(DOCFETCHER_BUILD_TESTS)
    enable_testing()
    add_executable(docfetcher_tests
        tests/test_extractor.cpp
        tests/test_database.cpp
        tests/test_indexer.cpp
        tests/test_text_utils.cpp
    )
    target_link_libraries(docfetcher_tests PRIVATE
        docfetcher_core
    )
    add_test(NAME docfetcher_tests COMMAND docfetcher_tests)
endif()

# Installation
install(TARGETS docfetcher_indexer
        RUNTIME DESTINATION bin)
