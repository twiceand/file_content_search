use docfetcher_indexer::main_app;

#[tokio::main]
async fn main() {
    if let Err(e) = main_app().await {
        eprintln!("Error: {:?}", e);
        std::process::exit(1);
    }
}
