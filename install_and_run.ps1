# install_and_run.ps1  (วางข้าง requirements.txt)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

# 1) มี Python ไหม? ถ้าไม่มี ติดตั้งด้วย winget (ต้อง Windows 10/11)
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
  winget install -e --id Python.Python.3.11 -h
}

# 2) สร้าง venv (ถ้ายังไม่มี)
$venv = Join-Path $root ".venv"
if (-not (Test-Path $venv)) { python -m venv $venv }
$py = Join-Path $venv "Scripts\python.exe"

# 3) ติดตั้งไลบรารี
& $py -m pip install --upgrade pip
if (Test-Path "$root\wheels") {
  & $py -m pip install --no-index --find-links "$root\wheels" -r "$root\requirements.txt"
} else {
  & $py -m pip install -r "$root\requirements.txt"
}

# 4) ตั้งค่า Streamlit ไม่ให้ถามอีเมล
$st = Join-Path $env:USERPROFILE ".streamlit"
New-Item $st -ItemType Directory -Force | Out-Null
Set-Content (Join-Path $st "credentials.toml") 'email = ""' -Force
Set-Content (Join-Path $st "config.toml") 'browser.gatherUsageStats = false' -Force

# 5) รันแอป
& $py -m streamlit run (Join-Path $root "tiktok_analyzer_ui.py") --server.headless true --server.port 8501

