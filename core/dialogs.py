"""
Native Windows Dialogs Provider
Provides rock-solid native Windows file and folder selection dialogs
without depending on Tkinter or risking apartment state thread crashes.
"""

import os
import sys
import json
import subprocess
from typing import List, Optional


def _run_powershell_dialog(script: str) -> Optional[str]:
    """Execute a self-contained PowerShell snippet to show a native Win32 dialog."""
    try:
        startupinfo = None
        if os.name == 'nt':
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = 0  # SW_HIDE

        result = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
            capture_output=True,
            text=True,
            startupinfo=startupinfo,
            timeout=180
        )
        out = result.stdout.strip()
        return out if out else None
    except Exception as e:
        print(f"Dialog error: {e}", file=sys.stderr)
        return None


def select_files_dialog(title: str = "اختر الملفات") -> List[str]:
    """Native Windows multi-file picker."""
    ps = f"""
    Add-Type -AssemblyName System.Windows.Forms
    $d = New-Object System.Windows.Forms.OpenFileDialog
    $d.Title = '{title}'
    $d.Multiselect = $true
    $d.Filter = 'All Files (*.*)|*.*'
    $d.RestoreDirectory = $true
    $topForm = New-Object System.Windows.Forms.Form
    $topForm.TopMost = $true
    if ($d.ShowDialog($topForm) -eq [System.Windows.Forms.DialogResult]::OK) {{
        $d.FileNames | ConvertTo-Json -Compress
    }}
    """
    raw = _run_powershell_dialog(ps)
    if not raw:
        return []
    try:
        data = json.loads(raw)
        if isinstance(data, str):
            return [data]
        elif isinstance(data, list):
            return [str(x) for x in data]
        return []
    except Exception:
        return [raw]


def select_folder_dialog(title: str = "اختر المجلد") -> Optional[str]:
    """Native Windows folder picker."""
    ps = f"""
    Add-Type -AssemblyName System.Windows.Forms
    $d = New-Object System.Windows.Forms.FolderBrowserDialog
    $d.Description = '{title}'
    $d.ShowNewFolderButton = $false
    $topForm = New-Object System.Windows.Forms.Form
    $topForm.TopMost = $true
    if ($d.ShowDialog($topForm) -eq [System.Windows.Forms.DialogResult]::OK) {{
        Write-Output $d.SelectedPath
    }}
    """
    path = _run_powershell_dialog(ps)
    return path if path and os.path.isdir(path) else None


def save_zip_dialog(title: str = "حفظ الملف المضغوط", default_filename: str = "archive.zip", initial_dir: str = "") -> Optional[str]:
    """Native Windows Save As dialog for ZIP archive."""
    ps = f"""
    Add-Type -AssemblyName System.Windows.Forms
    $d = New-Object System.Windows.Forms.SaveFileDialog
    $d.Title = '{title}'
    $d.Filter = 'ZIP Archive (*.zip)|*.zip|All Files (*.*)|*.*'
    $d.FileName = '{default_filename}'
    $d.RestoreDirectory = $true
    if ('{initial_dir}' -ne '' -and (Test-Path '{initial_dir}')) {{
        $d.InitialDirectory = '{initial_dir}'
    }}
    $topForm = New-Object System.Windows.Forms.Form
    $topForm.TopMost = $true
    if ($d.ShowDialog($topForm) -eq [System.Windows.Forms.DialogResult]::OK) {{
        Write-Output $d.FileName
    }}
    """
    path = _run_powershell_dialog(ps)
    return path if path else None
