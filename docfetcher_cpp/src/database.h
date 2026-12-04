#pragma once

#include <string>
#include <vector>
#include <sqlite3.h>

struct IndexedDocument {
    std::string path;
    int64_t size;
    int64_t modified_ns;
    std::string text;
    std::string normalized;
};

class Database {
public:
    explicit Database(const std::string& db_path);
    ~Database();

    // Schema management
    void initialize_schema();

    // Root operations
    void add_root(const std::string& path);
    void remove_root(int root_id);
    std::vector<std::pair<int, std::string>> get_roots();

    // Document operations
    void insert_document(int root_id, const IndexedDocument& doc);
    void update_document(const IndexedDocument& doc);
    void delete_document(int doc_id);
    std::vector<IndexedDocument> search_documents(const std::string& query, 
                                                   int limit = 100, 
                                                   int offset = 0);

    // Settings
    void set_setting(const std::string& key, const std::string& value);
    std::string get_setting(const std::string& key, const std::string& default_value = "");

    // Issues
    void insert_issue(int root_id, const std::string& path, const std::string& message);
    void clear_issues(int root_id);

private:
    sqlite3* db_ = nullptr;
    
    void execute_sql(const std::string& sql);
};
