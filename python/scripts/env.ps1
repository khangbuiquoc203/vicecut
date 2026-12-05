# Dot-source trước khi chạy vicecut trên Windows:   . .\python\scripts\env.ps1
# - kích hoạt .venv (Python 3.12)
# - thêm deno (yt-dlp cần để giải JS challenge của YouTube) và Ollama vào PATH
# - ép UTF-8 để console in được tiếng Việt/emoji

$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)  # python\scripts -> repo root
. (Join-Path $root ".venv\Scripts\Activate.ps1")

$deno = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages" -Filter "DenoLand.Deno*" -Directory -ErrorAction SilentlyContinue | Select-Object -First 1
if ($deno) { $env:PATH = "$($deno.FullName);$env:PATH" }
$ollama = "$env:LOCALAPPDATA\Programs\Ollama"
if (Test-Path $ollama) { $env:PATH = "$ollama;$env:PATH" }

# cuBLAS/cuDNN cho faster-whisper chạy GPU (pip install -e ".[gpu]")
foreach ($lib in "cublas", "cudnn", "cuda_nvrtc") {
    $bin = Join-Path $root ".venv\Lib\site-packages\nvidia\$lib\bin"
    if (Test-Path $bin) { $env:PATH = "$bin;$env:PATH" }
}

# Node.js (portable, for building the Studio web UI in web/)
$node = Get-ChildItem "$env:LOCALAPPDATA\Programs\node-portable" -Filter "node-v*-win-x64" -Directory -ErrorAction SilentlyContinue | Select-Object -First 1
if ($node) { $env:PATH = "$($node.FullName);$env:PATH" }

$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

Write-Host "ViceCut env ready: $(python --version), deno=$([bool]$deno), ollama=$(Test-Path $ollama)"
