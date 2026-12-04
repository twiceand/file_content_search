import subprocess
import unittest
from unittest import mock

import app


class LauncherTests(unittest.TestCase):
    def test_launches_wpf_with_current_python(self):
        with mock.patch.dict("app.os.environ", {}, clear=True), \
             mock.patch("app.subprocess.run", return_value=subprocess.CompletedProcess([], 0)) as run:
            app.main()
        command = run.call_args.args[0]
        self.assertEqual(command[0:2], ["dotnet", "run"])
        self.assertIn("DocFetcher.Wpf.csproj", command[3])
        self.assertEqual(run.call_args.kwargs["env"]["DOCFETCHER_PYTHON"], app.sys.executable)

    def test_launch_failure_is_reported(self):
        with mock.patch("app.subprocess.run", side_effect=FileNotFoundError("dotnet")):
            with self.assertRaisesRegex(SystemExit, "无法启动 WPF 界面"):
                app.main()


if __name__ == "__main__":
    unittest.main()
