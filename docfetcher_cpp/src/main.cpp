#include <iostream>
#include <string>
#include <memory>
#include <nlohmann/json.hpp>
#include "database.h"
#include "indexer.h"

using json = nlohmann::json;

int main(int argc, char* argv[]) {
    try {
        // If database path is provided as argument, use it
        std::string db_path = "docfetcher.db";
        if (argc > 1) {
            db_path = argv[1];
        }

        Database db(db_path);
        FileIndexer indexer(db);

        std::string line;
        while (std::getline(std::cin, line)) {
            if (line.empty()) {
                continue;
            }

            try {
                json request = json::parse(line);
                json response;

                std::string command = request.value("command", "");

                if (command == "add_root") {
                    std::string path = request["path"];
                    db.add_root(path);
                    response["status"] = "ok";
                    response["message"] = "Root added successfully";
                } 
                else if (command == "remove_root") {
                    int root_id = request["root_id"];
                    db.remove_root(root_id);
                    response["status"] = "ok";
                    response["message"] = "Root removed successfully";
                }
                else if (command == "get_roots") {
                    auto roots = db.get_roots();
                    json roots_array = json::array();
                    for (const auto& [id, path] : roots) {
                        roots_array.push_back({{"id", id}, {"path", path}});
                    }
                    response["status"] = "ok";
                    response["roots"] = roots_array;
                }
                else if (command == "scan_root") {
                    int root_id = request["root_id"];
                    std::string path = request["path"];
                    indexer.scan_root(root_id, path);
                    response["status"] = "ok";
                    response["message"] = "Root scanning completed";
                }
                else if (command == "search") {
                    std::string query = request["query"];
                    int limit = request.value("limit", 50);
                    int offset = request.value("offset", 0);
                    
                    auto results = db.search_documents(query, limit, offset);
                    json results_array = json::array();
                    for (const auto& doc : results) {
                        results_array.push_back({
                            {"path", doc.path},
                            {"size", doc.size},
                            {"modified_ns", doc.modified_ns}
                        });
                    }
                    response["status"] = "ok";
                    response["results"] = results_array;
                    response["count"] = results.size();
                }
                else if (command == "set_setting") {
                    std::string key = request["key"];
                    std::string value = request["value"];
                    db.set_setting(key, value);
                    response["status"] = "ok";
                    response["message"] = "Setting saved";
                }
                else if (command == "get_setting") {
                    std::string key = request["key"];
                    std::string default_value = request.value("default", "");
                    std::string value = db.get_setting(key, default_value);
                    response["status"] = "ok";
                    response["value"] = value;
                }
                else {
                    response["status"] = "error";
                    response["message"] = "Unknown command: " + command;
                }

                std::cout << response.dump() << std::endl;
            } 
            catch (const json::exception& e) {
                json error_response;
                error_response["status"] = "error";
                error_response["message"] = std::string("JSON parsing error: ") + e.what();
                std::cout << error_response.dump() << std::endl;
            }
            catch (const std::exception& e) {
                json error_response;
                error_response["status"] = "error";
                error_response["message"] = e.what();
                std::cout << error_response.dump() << std::endl;
            }
        }

        return 0;
    } 
    catch (const std::exception& e) {
        std::cerr << "Fatal error: " << e.what() << std::endl;
        return 1;
    }
}
