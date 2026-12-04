using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Documents;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Threading;
using Microsoft.Win32;

namespace DocFetcher.Wpf;

public partial class MainWindow : Window
{
    private PythonBridge? bridge;
    private readonly DispatcherTimer statusTimer = new() { Interval = TimeSpan.FromSeconds(2) };
    private bool polling;
    private bool settingAutostart;
    private bool closed;
    private long searchGeneration;
    private long previewGeneration;
    private string lastQuery = "";

    public MainWindow()
    {
        InitializeComponent();
        statusTimer.Tick += async (_, _) => await RefreshStatusAsync();
    }

    private async void Window_Loaded(object sender, RoutedEventArgs e)
    {
        try
        {
            bridge = new PythonBridge();
            InitialState state = await bridge.CallAsync<InitialState>("initialize");
            SetRoots(state.Roots);
            settingAutostart = true;
            AutostartBox.IsChecked = state.Autostart;
            settingAutostart = false;
            await RefreshStatusAsync();
            statusTimer.Start();
        }
        catch (Exception ex)
        {
            ShowError("启动失败", ex);
            Close();
        }
    }

    private void Window_Closed(object? sender, EventArgs e)
    {
        closed = true;
        statusTimer.Stop();
        bridge?.Dispose();
    }

    private void ShowError(string title, Exception ex)
    {
        if (!closed)
            MessageBox.Show(this, ex.Message, title, MessageBoxButton.OK, MessageBoxImage.Error);
    }

    private void SetRoots(IndexRoot[] roots)
    {
        long selected = RootFilter.SelectedValue is long id ? id : 0;
        RootList.ItemsSource = roots;
        RootFilter.ItemsSource = new[] { new IndexRoot(0, "全部目录") }.Concat(roots).ToArray();
        RootFilter.SelectedValue = roots.Any(root => root.Id == selected) ? selected : 0L;
    }

    private async Task RefreshStatusAsync()
    {
        if (bridge is null || polling || closed) return;
        polling = true;
        try
        {
            BackendStatus status = await bridge.CallAsync<BackendStatus>("status");
            string text = !string.IsNullOrEmpty(status.Error) ? $"后台异常：{status.Error}"
                : status.Running && !string.IsNullOrEmpty(status.Progress) ? $"正在索引：{status.Progress}"
                : status.Running ? "后台运行中" : "后台未运行";
            if (status.IssueCount > 0) text += $"  |  {status.IssueCount} 个索引问题";
            StatusText.Text = text;
        }
        catch (Exception ex)
        {
            if (!closed) StatusText.Text = $"后台通信错误：{ex.Message}";
        }
        finally { polling = false; }
    }

    private async Task AddDirectoriesAsync(string[] paths)
    {
        if (bridge is null) return;
        try
        {
            AddResult result = await bridge.CallAsync<AddResult>("add", new { paths });
            SetRoots(result.Roots);
            if (result.Errors.Length > 0)
                MessageBox.Show(this, string.Join("\n\n", result.Errors), "添加失败",
                                MessageBoxButton.OK, MessageBoxImage.Error);
            await RefreshStatusAsync();
        }
        catch (Exception ex) { ShowError("添加失败", ex); }
    }

    private async void Add_Click(object sender, RoutedEventArgs e)
    {
        var dialog = new OpenFolderDialog { Title = "选择索引目录" };
        if (dialog.ShowDialog(this) == true) await AddDirectoriesAsync([dialog.FolderName]);
    }

    private void Directory_DragOver(object sender, DragEventArgs e)
    {
        e.Effects = e.Data.GetDataPresent(DataFormats.FileDrop) ? DragDropEffects.Copy : DragDropEffects.None;
        e.Handled = true;
    }

    private async void Directory_Drop(object sender, DragEventArgs e)
    {
        if (e.Data.GetData(DataFormats.FileDrop) is string[] paths)
            await AddDirectoriesAsync(paths);
        e.Handled = true;
    }

    private async void Remove_Click(object sender, RoutedEventArgs e)
    {
        if (bridge is null) return;
        if (RootList.SelectedItem is not IndexRoot root)
        {
            MessageBox.Show(this, "请先选择一个索引目录。", "移除目录");
            return;
        }
        if (MessageBox.Show(this, $"移除索引目录？不会删除原文件。\n\n{root.Path}", "移除索引",
                            MessageBoxButton.YesNo, MessageBoxImage.Question) != MessageBoxResult.Yes) return;
        try
        {
            SetRoots(await bridge.CallAsync<IndexRoot[]>("remove", new { id = root.Id }));
            await SearchAsync();
        }
        catch (Exception ex) { ShowError("移除失败", ex); }
    }

    private async Task RunBackendAsync(string method)
    {
        if (bridge is null) return;
        try { await bridge.CallAsync(method); await RefreshStatusAsync(); }
        catch (Exception ex) { ShowError("后台操作失败", ex); }
    }

    private async void Refresh_Click(object sender, RoutedEventArgs e) => await RunBackendAsync("refresh");
    private async void Start_Click(object sender, RoutedEventArgs e) => await RunBackendAsync("start");
    private async void Stop_Click(object sender, RoutedEventArgs e) => await RunBackendAsync("stop");

    private async void Autostart_Changed(object sender, RoutedEventArgs e)
    {
        if (bridge is null || settingAutostart) return;
        bool enabled = AutostartBox.IsChecked == true;
        try { await bridge.CallAsync<bool>("autostart", new { enabled }); }
        catch (Exception ex)
        {
            settingAutostart = true;
            AutostartBox.IsChecked = !enabled;
            settingAutostart = false;
            ShowError("自启动设置失败", ex);
        }
    }

    private async void Issues_Click(object sender, RoutedEventArgs e)
    {
        if (bridge is null) return;
        try
        {
            IssueResult result = await bridge.CallAsync<IssueResult>("issues");
            string text = string.Join("\n\n", result.Issues.Select(issue => $"{issue.Path}\n{issue.Message}"));
            if (!string.IsNullOrEmpty(result.BackgroundError)) text = $"后台错误：{result.BackgroundError}\n\n{text}";
            MessageBox.Show(this, string.IsNullOrEmpty(text) ? "没有记录的问题。" : text, "索引问题");
        }
        catch (Exception ex) { ShowError("读取错误失败", ex); }
    }

    private async void Search_Click(object sender, RoutedEventArgs e) => await SearchAsync();
    private async void Query_KeyDown(object sender, KeyEventArgs e)
    {
        if (e.Key == Key.Enter) { e.Handled = true; await SearchAsync(); }
    }

    private static long? ParseSize(string value)
    {
        if (string.IsNullOrWhiteSpace(value)) return null;
        if (!long.TryParse(value, NumberStyles.Integer, CultureInfo.InvariantCulture, out long size) || size < 0)
            throw new ArgumentException("文件大小必须是非负整数。");
        return size;
    }

    private async Task SearchAsync()
    {
        if (bridge is null) return;
        try
        {
            long? minimum = ParseSize(MinimumBox.Text);
            long? maximum = ParseSize(MaximumBox.Text);
            if (minimum > maximum) throw new ArgumentException("最小大小不能大于最大大小。");
            string extension = ExtensionBox.Text.Trim().ToLowerInvariant();
            if (extension == "全部") extension = "";
            if (extension.Length > 0 && !extension.StartsWith('.'))
                throw new ArgumentException("文件类型应以点开头，例如 .pdf。");
            string query = QueryBox.Text;
            long? rootId = RootFilter.SelectedValue is long id && id != 0 ? id : null;
            long generation = ++searchGeneration;
            lastQuery = query;
            previewGeneration++;
            PreviewBox.Document.Blocks.Clear();
            SearchResult[] results = await bridge.CallAsync<SearchResult[]>("search",
                new { query, root_id = rootId, extension, minimum, maximum });
            if (generation != searchGeneration || closed) return;
            ResultsGrid.ItemsSource = results;
            Title = $"本地文档搜索 — {results.Length} 个结果";
        }
        catch (Exception ex) { ShowError("搜索失败", ex); }
    }

    private static string Normalize(string text)
    {
        return string.Create(text.Length, text, (span, value) =>
        {
            for (int i = 0; i < value.Length; i++)
                span[i] = value[i] is >= 'A' and <= 'Z' ? (char)(value[i] + 32) : value[i];
        });
    }

    private async void Results_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (bridge is null || ResultsGrid.SelectedItem is not SearchResult result) return;
        long generation = ++previewGeneration;
        string query = lastQuery;
        try
        {
            string text = await bridge.CallAsync<string>("document", new { id = result.Id });
            if (generation != previewGeneration || closed) return;
            RenderPreview(text, query);
        }
        catch (Exception ex) { ShowError("预览失败", ex); }
    }

    private void RenderPreview(string text, string query)
    {
        string normalized = Normalize(text);
        string needle = Normalize(query);
        var paragraph = new Paragraph { Margin = new Thickness(0) };
        int position = 0;
        while (needle.Length > 0)
        {
            int found = normalized.IndexOf(needle, position, StringComparison.Ordinal);
            if (found < 0) break;
            paragraph.Inlines.Add(new Run(text[position..found]));
            paragraph.Inlines.Add(new Run(text.Substring(found, needle.Length))
            {
                Background = new SolidColorBrush(Color.FromRgb(158, 106, 3)),
                Foreground = Brushes.White
            });
            position = found + needle.Length;
        }
        paragraph.Inlines.Add(new Run(text[position..]));
        var document = new FlowDocument(paragraph) { PagePadding = new Thickness(12) };
        PreviewBox.Document = document;
        PreviewBox.ScrollToHome();
    }

    private void Open_Click(object sender, RoutedEventArgs e) => OpenSelected();
    private void Results_DoubleClick(object sender, MouseButtonEventArgs e) => OpenSelected();

    private void OpenSelected()
    {
        if (ResultsGrid.SelectedItem is not SearchResult result)
        {
            MessageBox.Show(this, "请先选择搜索结果。", "打开文件");
            return;
        }
        try { Process.Start(new ProcessStartInfo(result.Path) { UseShellExecute = true }); }
        catch (Exception ex) { ShowError("打开失败", ex); }
    }
}
