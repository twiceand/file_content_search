import os
import subprocess
import sys
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent
    environment = os.environ.copy()
    environment.setdefault("DOCFETCHER_PYTHON", sys.executable)
    environment.setdefault("DOTNET_CLI_TELEMETRY_OPTOUT", "1")
    command = ["dotnet", "run", "--project", str(root / "WPF" / "DocFetcher.Wpf.csproj"),
               "--no-launch-profile"]
    try:
        result = subprocess.run(command, cwd=root, env=environment, check=False)
    except OSError as exc:
        raise SystemExit(f"无法启动 WPF 界面，请检查 .NET 10 SDK：{exc}") from exc
    if result.returncode:
        raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
