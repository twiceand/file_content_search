using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Documents;
using DocFetcher.Wpf;

internal static class Program
{
    [STAThread]
    private static int Main()
    {
        var app = new Application { ShutdownMode = ShutdownMode.OnExplicitShutdown };
        var window = new MainWindow();
        window.Loaded += async (_, _) =>
        {
            try
            {
                var roots = (ComboBox)window.FindName("RootFilter");
                await WaitFor(() => roots.Items.Count > 1, "初始化索引目录");
                var query = (TextBox)window.FindName("QueryBox");
                var button = (Button)window.FindName("SearchButton");
                var grid = (DataGrid)window.FindName("ResultsGrid");
                var preview = (RichTextBox)window.FindName("PreviewBox");
                query.Text = "alpha 中文";
                button.RaiseEvent(new RoutedEventArgs(Button.ClickEvent));
                await WaitFor(() => grid.Items.Count == 1, "搜索结果");
                grid.SelectedIndex = 0;
                await WaitFor(() => new TextRange(preview.Document.ContentStart, preview.Document.ContentEnd)
                    .Text.Contains("Alpha 中文"), "预览文本");
                var paragraph = (Paragraph)preview.Document.Blocks.FirstBlock;
                if (!paragraph.Inlines.OfType<Run>().Any(run => run.Background is not null &&
                                                                  run.Text == "Alpha 中文"))
                    throw new Exception("匹配文本未高亮");

                var dropList = (ListBox)window.FindName("RootList");
                string dropPath = Environment.GetEnvironmentVariable("TEST_DROP_DIR")
                    ?? throw new Exception("缺少拖放测试目录");
                var data = new DataObject(DataFormats.FileDrop, new[] { dropPath });
                var constructor = typeof(DragEventArgs).GetConstructors(BindingFlags.Instance | BindingFlags.NonPublic)
                    .Single();
                DragEventArgs CreateDragEvent(RoutedEvent routedEvent)
                {
                    var args = (DragEventArgs)constructor.Invoke(
                        [data, DragDropKeyStates.LeftMouseButton, DragDropEffects.Copy, dropList, new Point()]);
                    args.RoutedEvent = routedEvent;
                    return args;
                }
                var drag = CreateDragEvent(DragDrop.DragOverEvent);
                dropList.RaiseEvent(drag);
                if (drag.Effects != DragDropEffects.Copy) throw new Exception("目录拖放未启用复制效果");
                var drop = CreateDragEvent(DragDrop.DropEvent);
                dropList.RaiseEvent(drop);
                await WaitFor(() => roots.Items.Count == 3, "拖放添加目录");
                if (!Directory.Exists(dropPath)) throw new Exception("拖放改变了原始目录");

                var times = new List<double>();
                for (int i = 0; i < 30; i++)
                {
                    var timer = Stopwatch.StartNew();
                    window.Width = 900 + (i % 12) * 10;
                    window.Height = 600 + (i % 8) * 6;
                    window.UpdateLayout();
                    timer.Stop();
                    times.Add(timer.Elapsed.TotalMilliseconds);
                    await Task.Yield();
                }
                times.Sort();
                Console.WriteLine($"WPF layout median: {times[times.Count / 2]:F2} ms");
                window.Close();
                app.Shutdown(0);
            }
            catch (Exception ex)
            {
                Console.Error.WriteLine(ex);
                window.Close();
                app.Shutdown(1);
            }
        };
        return app.Run(window);
    }

    private static async Task WaitFor(Func<bool> condition, string description)
    {
        var timer = Stopwatch.StartNew();
        while (!condition())
        {
            if (timer.Elapsed > TimeSpan.FromSeconds(15)) throw new TimeoutException(description);
            await Task.Delay(20);
        }
    }
}
