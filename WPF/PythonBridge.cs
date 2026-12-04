using System.Diagnostics;
using System.IO;
using System.Text;
using System.Text.Json;

namespace DocFetcher.Wpf;

public sealed class PythonBridge : IDisposable
{
    private readonly Process process;
    private readonly SemaphoreSlim gate = new(1, 1);
    private readonly StringBuilder errors = new();
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
        PropertyNameCaseInsensitive = true
    };

    public PythonBridge()
    {
        string root = FindRoot();
        string venvPython = Path.Combine(root, ".venv", "Scripts", "python.exe");
        string python = Environment.GetEnvironmentVariable("DOCFETCHER_PYTHON")
            ?? (File.Exists(venvPython) ? venvPython : "python");
        var start = new ProcessStartInfo(python)
        {
            WorkingDirectory = root,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            StandardInputEncoding = new UTF8Encoding(false),
            StandardOutputEncoding = Encoding.UTF8,
            StandardErrorEncoding = Encoding.UTF8
        };
        start.Environment["PYTHONIOENCODING"] = "utf-8";
        start.ArgumentList.Add("-u");
        start.ArgumentList.Add("-m");
        start.ArgumentList.Add("docfetcher.wpf_bridge");
        process = Process.Start(start) ?? throw new InvalidOperationException("无法启动 Python 后端。");
        process.ErrorDataReceived += (_, e) =>
        {
            if (e.Data is null) return;
            Debug.WriteLine(e.Data);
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
            if (File.Exists(Path.Combine(configured, "docfetcher", "wpf_bridge.py")))
                return Path.GetFullPath(configured);
            throw new DirectoryNotFoundException("DOCFETCHER_ROOT 未指向有效的项目目录。");
        }
        for (var directory = new DirectoryInfo(AppContext.BaseDirectory);
             directory is not null; directory = directory.Parent)
        {
            if (File.Exists(Path.Combine(directory.FullName, "docfetcher", "wpf_bridge.py")))
                return directory.FullName;
        }
        throw new DirectoryNotFoundException("找不到 Python 项目目录。请设置 DOCFETCHER_ROOT。");
    }

    public async Task<T> CallAsync<T>(string method, object? parameters = null)
    {
        await gate.WaitAsync();
        try
        {
            if (process.HasExited)
                throw new InvalidOperationException(ExitMessage());
            string request = JsonSerializer.Serialize(new { method, @params = parameters ?? new { } }, JsonOptions);
            await process.StandardInput.WriteLineAsync(request);
            await process.StandardInput.FlushAsync();
            string? line = await process.StandardOutput.ReadLineAsync();
            if (line is null)
            {
                await process.WaitForExitAsync();
                throw new InvalidOperationException(ExitMessage());
            }
            using JsonDocument response = JsonDocument.Parse(line);
            if (!response.RootElement.GetProperty("ok").GetBoolean())
                throw new InvalidOperationException(response.RootElement.GetProperty("error").GetString());
            return response.RootElement.GetProperty("result").Deserialize<T>(JsonOptions)
                ?? throw new InvalidOperationException("后端返回了无效的数据。");
        }
        finally
        {
            gate.Release();
        }
    }

    private string ExitMessage()
    {
        lock (errors)
        {
            string detail = errors.ToString().Trim();
            return string.IsNullOrEmpty(detail) ? "Python 后端已退出，请检查 Python 环境。" :
                $"Python 后端已退出：\n{detail}";
        }
    }

    public async Task CallAsync(string method, object? parameters = null)
    {
        await CallAsync<JsonElement>(method, parameters);
    }

    public void Dispose()
    {
        process.StandardInput.Close();
        if (!process.WaitForExit(2000))
            process.Kill();
        process.Dispose();
    }
}

public record IndexRoot(long Id, string Path);
public record InitialState(IndexRoot[] Roots, bool Autostart);
public record AddResult(IndexRoot[] Roots, string[] Errors);
public record BackendStatus(bool Running, string Progress, string Error, int IssueCount);
public record Issue(string Path, string Message);
public record IssueResult(Issue[] Issues, string BackgroundError);
public record SearchResult(long Id, string Path, long Size, long ModifiedNs)
{
    public string Name => System.IO.Path.GetFileName(Path);
    public string Extension => System.IO.Path.GetExtension(Path);
    public string Modified => DateTimeOffset.FromUnixTimeMilliseconds(ModifiedNs / 1_000_000)
        .ToLocalTime().ToString("yyyy-MM-dd HH:mm:ss");
}
