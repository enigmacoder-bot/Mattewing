"""Install Mattewing, migrating the previous shortcut only if it launches this app."""

import os
import subprocess
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent.parent
ICON_PATH = APP_ROOT / "assets" / "mattewing.ico"


def create_desktop_shortcut() -> Path:
    pythonw = APP_ROOT / ".venv" / "Scripts" / "pythonw.exe"
    target = pythonw if pythonw.exists() else pythonw.with_name("python.exe")
    launcher = APP_ROOT / "launch.pyw"
    for file in (ICON_PATH, target, launcher):
        if not file.is_file():
            raise FileNotFoundError(file)
    ps_script = r"""
$ErrorActionPreference = 'Stop'
$desktop = [Environment]::GetFolderPath('DesktopDirectory')
$old = Join-Path $desktop 'BEN3 Background Remover.lnk'
$link = Join-Path $desktop 'Mattewing.lnk'
$shell = New-Object -ComObject WScript.Shell
$arguments = '"' + $env:MW_LAUNCHER + '"'
function Test-MattewingLink($path) {
    $item = $shell.CreateShortcut($path)
    return ($item.TargetPath -eq $env:MW_TARGET -and $item.Arguments -eq $arguments)
}
if (Test-Path -LiteralPath $link) {
    if (-not (Test-MattewingLink $link)) { throw 'Mattewing shortcut belongs to another application.' }
} elseif ((Test-Path -LiteralPath $old) -and (Test-MattewingLink $old)) {
    Rename-Item -LiteralPath $old -NewName 'Mattewing.lnk'
}
$shortcut = $shell.CreateShortcut($link)
$shortcut.TargetPath = $env:MW_TARGET
$shortcut.Arguments = $arguments
$shortcut.WorkingDirectory = Split-Path -Parent $env:MW_LAUNCHER
$shortcut.IconLocation = $env:MW_ICON + ',0'
$shortcut.Description = 'Mattewing - Remove image and video backgrounds locally'
$shortcut.Save()
if (-not (Test-MattewingLink $link)) { throw 'Shortcut verification failed.' }
Write-Output $link
"""
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_script],
        env=dict(
            os.environ,
            MW_LAUNCHER=str(launcher),
            MW_TARGET=str(target),
            MW_ICON=str(ICON_PATH),
        ),
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    )
    return Path(res.stdout.strip())


if __name__ == "__main__":
    print(create_desktop_shortcut())
