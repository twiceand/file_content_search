using System.Diagnostics;
using System.IO;
using System.Text;
using System.Text.Json;

namespace DocFetcher.Wpf;

public sealed class RustBridge : IDisposable
{
    private readonly Process process;
    private readonly SemaphoreSlim gate = new(1, 1);
    private readonly StringBuilder errors = new();
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
        PropertyNameCaseInsensitive = true
    };

    public RustBridge()
    {
        string root = FindRoot();
        string rustBinary = Path.Combine(root, "docfetcher_rust", "target", "release", "docfetcher-indexer.exe");
        
        if (!File.Exists(rustBinary))
            throw new FileNotFoundException($"Rust indexer not found at: {rustBinary}");

        var start = new ProcessStartInfo(rustBinary)
        {
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            StandardInputEncoding = new UTF8Encoding(false),
            StandardOutputEncoding = Encoding.UTF8,
            StandardErrorEncoding = Encoding.UTF8
        };
        
        process = Process.Start(start) ?? throw new InvalidOperationException("无法启动 Rust 索引器。");
        process.ErrorDataReceived += (_, e) =>
        {
            if (e.Data is null) return;
            Debug.WriteLine($"[RustBridge] {e.Data}");
            lock (errors)
            {
                errors.AppendLine(e.Data);
                if (errors.Length > 8192) errors.Remove(0, errors.Length - 8192);
            }
        };
        process.BeginErrorReadLine();
    }

    private static string FindRoot()
    {
        string? configured = Environment.GetEnvironmentVariable("DOCFETCHER_ROOT");
        if (!string.IsNullOrEmpty(configured))
        {
            if (File.Exists(Path.Combine(configured, "docfetcher_rust", "Cargo.toml")))
                return Path.GetFullPath(configured);
            throw new DirectoryNotFoundException("DOCFETCHER_ROOT 未指向有效的项目目录。");
        }
        for (var directory = new DirectoryInfo(AppContext.BaseDirectory);
             directory is not null; directory = directory.Parent)
        {
            if (File.Exists(Path.Combine(directory.FullName, "docfetcher_rust", "Cargo.toml")))
                return directory.FullName;
        }
        throw new DirectoryNotFoundException("找不到项目目录。请设置 DOCFETCHER_ROOT。");
    }

    public async Task<T> CallAsync<T>(string method, object? parameters = null)
    {
        var request = new { command = method, @params = parameters ?? new { } };
        string json = JsonSerializer.Serialize(request, JsonOptions);
        
        await gate.WaitAsync();
        try
        {
            if (process.HasExited)
                throw new InvalidOperationException(ExitMessage());

            await process.StandardInput.WriteLineAsync(json);
            await process.StandardInput.FlushAsync();

            string? line = await process.StandardOutput.ReadLineAsync();
            if (line is null)
            {
                await process.WaitForExitAsync();
                throw new InvalidOperationException(ExitMessage());
            }

            using JsonDocument response = JsonDocument.Parse(line);
            if (response.RootElement.TryGetProperty("status", out var statusElem) && 
                statusElem.GetString() == "error")
            {
                string errorMsg = response.RootElement.TryGetProperty("message", out var msgElem) 
                    ? msgElem.GetString() ?? "Unknown error"
                    : "Unknown error";
                throw new InvalidOperationException(errorMsg);
            }

            return JsonSerializer.Deserialize<T>(response.RootElement.GetRawText(), JsonOptions)
                ?? throw new InvalidOperationException("后端返回了无效的数据。");
        }
        finally
        {
            gate.Release();
        }
    }

    public async Task CallAsync(string method, object? parameters = null)
    {
        await CallAsync<JsonElement>(method, parameters);
    }

    private string ExitMessage()
    {
        lock (errors)
        {
            string detail = errors.ToString().Trim();
            return string.IsNullOrEmpty(detail) 
                ? "Rust 索引器已退出。" 
                : $"Rust 索引器已退出：\n{detail}";
        }
    }

    public void Dispose()
    {
        try
        {
            process.StandardInput.Close();
            if (!process.WaitForExit(2000))
                process.Kill();
        }
        finally
        {
            process.Dispose();
        }
    }
}
