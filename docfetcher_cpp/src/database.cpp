#include "database.h"
#include <stdexcept>
#include <sstream>

Database::Database(const std::string& db_path) {
    int rc = sqlite3_open(db_path.c_str(), &db_);
    if (rc != SQLITE_OK) {
        throw std::runtime_error("Failed to open database: " + db_path);
    }
    
    execute_sql("PRAGMA journal_mode=WAL");
    execute_sql("PRAGMA foreign_keys=ON");
    
    initialize_schema();
}

Database::~Database() {
    if (db_) {
        sqlite3_close(db_);
        db_ = nullptr;
    }
}

void Database::initialize_schema() {
    execute_sql(R"(
        CREATE TABLE IF NOT EXISTS roots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            path TEXT NOT NULL UNIQUE
        );
        
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY,
            root_id INTEGER NOT NULL REFERENCES roots(id) ON DELETE CASCADE,
            path TEXT NOT NULL UNIQUE,
            size INTEGER NOT NULL,
            modified_ns INTEGER NOT NULL,
            text TEXT NOT NULL,
            normalized TEXT NOT NULL
        );
        
        CREATE VIRTUAL TABLE IF NOT EXISTS document_fts USING fts5(
            normalized,
            content='documents',
            content_rowid='id',
            tokenize='trigram case_sensitive 1'
        );
        
        CREATE TRIGGER IF NOT EXISTS documents_ai AFTER INSERT ON documents BEGIN
            INSERT INTO document_fts(rowid, normalized) VALUES (new.id, new.normalized);
        END;
        
        CREATE TRIGGER IF NOT EXISTS documents_ad AFTER DELETE ON documents BEGIN
            INSERT INTO document_fts(document_fts, rowid, normalized)
            VALUES('delete', old.id, old.normalized);
        END;
        
        CREATE TRIGGER IF NOT EXISTS documents_au AFTER UPDATE ON documents BEGIN
            INSERT INTO document_fts(document_fts, rowid, normalized)
            VALUES('delete', old.id, old.normalized);
            INSERT INTO document_fts(rowid, normalized) VALUES (new.id, new.normalized);
        END;
        
        CREATE TABLE IF NOT EXISTS issues (
            root_id INTEGER NOT NULL REFERENCES roots(id) ON DELETE CASCADE,
            path TEXT NOT NULL,
            message TEXT NOT NULL,
            PRIMARY KEY(root_id, path)
        );
        
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
    )");
}

void Database::execute_sql(const std::string& sql) {
    char* err_msg = nullptr;
    int rc = sqlite3_exec(db_, sql.c_str(), nullptr, nullptr, &err_msg);
    
    if (rc != SQLITE_OK) {
        std::string error = err_msg ? err_msg : "Unknown error";
        sqlite3_free(err_msg);
        throw std::runtime_error("SQL execution failed: " + error);
    }
}

void Database::add_root(const std::string& path) {
    sqlite3_stmt* stmt = nullptr;
    const char* sql = "INSERT INTO roots(path) VALUES (?)";
    
    if (sqlite3_prepare_v2(db_, sql, -1, &stmt, nullptr) != SQLITE_OK) {
        throw std::runtime_error("Failed to prepare statement");
    }
    
    sqlite3_bind_text(stmt, 1, path.c_str(), -1, SQLITE_STATIC);
    
    if (sqlite3_step(stmt) != SQLITE_DONE) {
        sqlite3_finalize(stmt);
        throw std::runtime_error("Failed to add root");
    }
    
    sqlite3_finalize(stmt);
}

void Database::remove_root(int root_id) {
    sqlite3_stmt* stmt = nullptr;
    const char* sql = "DELETE FROM roots WHERE id=?";
    
    if (sqlite3_prepare_v2(db_, sql, -1, &stmt, nullptr) != SQLITE_OK) {
        throw std::runtime_error("Failed to prepare statement");
    }
    
    sqlite3_bind_int(stmt, 1, root_id);
    
    if (sqlite3_step(stmt) != SQLITE_DONE) {
        sqlite3_finalize(stmt);
        throw std::runtime_error("Failed to remove root");
    }
    
    sqlite3_finalize(stmt);
}

std::vector<std::pair<int, std::string>> Database::get_roots() {
    std::vector<std::pair<int, std::string>> roots;
    sqlite3_stmt* stmt = nullptr;
    const char* sql = "SELECT id, path FROM roots ORDER BY id";
    
    if (sqlite3_prepare_v2(db_, sql, -1, &stmt, nullptr) != SQLITE_OK) {
        throw std::runtime_error("Failed to prepare statement");
    }
    
    while (sqlite3_step(stmt) == SQLITE_ROW) {
        int id = sqlite3_column_int(stmt, 0);
        const char* path = reinterpret_cast<const char*>(sqlite3_column_text(stmt, 1));
        roots.emplace_back(id, path ? path : "");
    }
    
    sqlite3_finalize(stmt);
    return roots;
}

void Database::insert_document(int root_id, const IndexedDocument& doc) {
    sqlite3_stmt* stmt = nullptr;
    const char* sql = R"(
        INSERT INTO documents(root_id, path, size, modified_ns, text, normalized)
        VALUES (?, ?, ?, ?, ?, ?)
    )";
    
    if (sqlite3_prepare_v2(db_, sql, -1, &stmt, nullptr) != SQLITE_OK) {
        throw std::runtime_error("Failed to prepare statement");
    }
    
    sqlite3_bind_int(stmt, 1, root_id);
    sqlite3_bind_text(stmt, 2, doc.path.c_str(), -1, SQLITE_STATIC);
    sqlite3_bind_int64(stmt, 3, doc.size);
    sqlite3_bind_int64(stmt, 4, doc.modified_ns);
    sqlite3_bind_text(stmt, 5, doc.text.c_str(), -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 6, doc.normalized.c_str(), -1, SQLITE_STATIC);
    
    if (sqlite3_step(stmt) != SQLITE_DONE) {
        sqlite3_finalize(stmt);
        throw std::runtime_error("Failed to insert document");
    }
    
    sqlite3_finalize(stmt);
}

void Database::update_document(const IndexedDocument& doc) {
    sqlite3_stmt* stmt = nullptr;
    const char* sql = R"(
        UPDATE documents SET size=?, modified_ns=?, text=?, normalized=?
        WHERE path=?
    )";
    
    if (sqlite3_prepare_v2(db_, sql, -1, &stmt, nullptr) != SQLITE_OK) {
        throw std::runtime_error("Failed to prepare statement");
    }
    
    sqlite3_bind_int64(stmt, 1, doc.size);
    sqlite3_bind_int64(stmt, 2, doc.modified_ns);
    sqlite3_bind_text(stmt, 3, doc.text.c_str(), -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 4, doc.normalized.c_str(), -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 5, doc.path.c_str(), -1, SQLITE_STATIC);
    
    if (sqlite3_step(stmt) != SQLITE_DONE) {
        sqlite3_finalize(stmt);
        throw std::runtime_error("Failed to update document");
    }
    
    sqlite3_finalize(stmt);
}

void Database::delete_document(int doc_id) {
    sqlite3_stmt* stmt = nullptr;
    const char* sql = "DELETE FROM documents WHERE id=?";
    
    if (sqlite3_prepare_v2(db_, sql, -1, &stmt, nullptr) != SQLITE_OK) {
        throw std::runtime_error("Failed to prepare statement");
    }
    
    sqlite3_bind_int(stmt, 1, doc_id);
    
    if (sqlite3_step(stmt) != SQLITE_DONE) {
        sqlite3_finalize(stmt);
        throw std::runtime_error("Failed to delete document");
    }
    
    sqlite3_finalize(stmt);
}

std::vector<IndexedDocument> Database::search_documents(const std::string& query,
                                                        int limit,
                                                        int offset) {
    std::vector<IndexedDocument> results;
    sqlite3_stmt* stmt = nullptr;
    
    std::string sql = R"(
        SELECT d.path, d.size, d.modified_ns, d.text, d.normalized
        FROM documents d
        JOIN document_fts fts ON d.id = fts.rowid
        WHERE fts.normalized MATCH ?
        LIMIT ? OFFSET ?
    )";
    
    if (sqlite3_prepare_v2(db_, sql.c_str(), -1, &stmt, nullptr) != SQLITE_OK) {
        throw std::runtime_error("Failed to prepare statement");
    }
    
    sqlite3_bind_text(stmt, 1, query.c_str(), -1, SQLITE_STATIC);
    sqlite3_bind_int(stmt, 2, limit);
    sqlite3_bind_int(stmt, 3, offset);
    
    while (sqlite3_step(stmt) == SQLITE_ROW) {
        IndexedDocument doc;
        doc.path = reinterpret_cast<const char*>(sqlite3_column_text(stmt, 0)) ?: "";
        doc.size = sqlite3_column_int64(stmt, 1);
        doc.modified_ns = sqlite3_column_int64(stmt, 2);
        doc.text = reinterpret_cast<const char*>(sqlite3_column_text(stmt, 3)) ?: "";
        doc.normalized = reinterpret_cast<const char*>(sqlite3_column_text(stmt, 4)) ?: "";
        results.push_back(doc);
    }
    
    sqlite3_finalize(stmt);
    return results;
}

void Database::set_setting(const std::string& key, const std::string& value) {
    sqlite3_stmt* stmt = nullptr;
    const char* sql = R"(
        INSERT INTO settings(key, value) VALUES (?, ?)
        ON CONFLICT(key) DO UPDATE SET value=excluded.value
    )";
    
    if (sqlite3_prepare_v2(db_, sql, -1, &stmt, nullptr) != SQLITE_OK) {
        throw std::runtime_error("Failed to prepare statement");
    }
    
    sqlite3_bind_text(stmt, 1, key.c_str(), -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 2, value.c_str(), -1, SQLITE_STATIC);
    
    if (sqlite3_step(stmt) != SQLITE_DONE) {
        sqlite3_finalize(stmt);
        throw std::runtime_error("Failed to set setting");
    }
    
    sqlite3_finalize(stmt);
}

std::string Database::get_setting(const std::string& key,
                                   const std::string& default_value) {
    sqlite3_stmt* stmt = nullptr;
    const char* sql = "SELECT value FROM settings WHERE key=?";
    
    if (sqlite3_prepare_v2(db_, sql, -1, &stmt, nullptr) != SQLITE_OK) {
        throw std::runtime_error("Failed to prepare statement");
    }
    
    sqlite3_bind_text(stmt, 1, key.c_str(), -1, SQLITE_STATIC);
    
    std::string result = default_value;
    if (sqlite3_step(stmt) == SQLITE_ROW) {
        const char* value = reinterpret_cast<const char*>(sqlite3_column_text(stmt, 0));
        result = value ? value : default_value;
    }
    
    sqlite3_finalize(stmt);
    return result;
}

void Database::insert_issue(int root_id, const std::string& path,
                            const std::string& message) {
    sqlite3_stmt* stmt = nullptr;
    const char* sql = R"(
        INSERT OR REPLACE INTO issues(root_id, path, message)
        VALUES (?, ?, ?)
    )";
    
    if (sqlite3_prepare_v2(db_, sql, -1, &stmt, nullptr) != SQLITE_OK) {
        throw std::runtime_error("Failed to prepare statement");
    }
    
    sqlite3_bind_int(stmt, 1, root_id);
    sqlite3_bind_text(stmt, 2, path.c_str(), -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 3, message.c_str(), -1, SQLITE_STATIC);
    
    if (sqlite3_step(stmt) != SQLITE_DONE) {
        sqlite3_finalize(stmt);
        throw std::runtime_error("Failed to insert issue");
    }
    
    sqlite3_finalize(stmt);
}

void Database::clear_issues(int root_id) {
    sqlite3_stmt* stmt = nullptr;
    const char* sql = "DELETE FROM issues WHERE root_id=?";
    
    if (sqlite3_prepare_v2(db_, sql, -1, &stmt, nullptr) != SQLITE_OK) {
        throw std::runtime_error("Failed to prepare statement");
    }
    
    sqlite3_bind_int(stmt, 1, root_id);
    
    if (sqlite3_step(stmt) != SQLITE_DONE) {
        sqlite3_finalize(stmt);
        throw std::runtime_error("Failed to clear issues");
    }
    
    sqlite3_finalize(stmt);
}
