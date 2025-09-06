@echo off
setlocal ENABLEDELAYEDEXPANSION

REM === CONFIG ===
set "BRANCH=main"
set "REPO_DIR=G:\Projects\Sales Analyzer"

echo [INFO] Launching from "%REPO_DIR%"

REM 0) Go to repo directory
pushd "%REPO_DIR%" >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Cannot change directory to "%REPO_DIR%".
  pause
  exit /b 1
)

REM 1) Check Git is available
git --version >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Git is not installed or not in PATH.
  popd >nul
  pause
  exit /b 1
)

REM 2) Ensure this is a git repo
if not exist ".git" (
  echo [WARN] This folder is not a git repository. Skipping update step.
  goto :RUN_APP
)

REM 3) Ensure on correct branch and set upstream
for /f "tokens=*" %%h in ('git rev-parse --abbrev-ref HEAD') do set "CUR_BRANCH=%%h"
if /i not "!CUR_BRANCH!"=="%BRANCH%" (
  echo [INFO] Switching to branch "%BRANCH%"...
  git switch "%BRANCH%" || (
    echo [ERROR] Cannot switch to branch "%BRANCH%".
    popd >nul & pause & exit /b 1
  )
)

git rev-parse --abbrev-ref --symbolic-full-name @{u} >nul 2>&1
if errorlevel 1 (
  echo [INFO] Setting upstream to origin/%BRANCH% ...
  git branch --set-upstream-to="origin/%BRANCH%" "%BRANCH%" >nul 2>&1
)

REM 4) Fetch and update
echo [INFO] Fetching from origin...
git fetch --prune
if errorlevel 1 (
  echo [ERROR] git fetch failed.
  popd >nul & pause & exit /b 1
)

REM 5) Handle local changes (stash if needed), then pull latest
git update-index -q --refresh
git diff --quiet && git diff --cached --quiet
if errorlevel 1 (
  echo [WARN] Local changes detected. Stashing before update...
  git stash push -u -m "auto-stash before launcher update" >nul
  set "HAD_STASH=1"
) else (
  set "HAD_STASH=0"
)

echo [INFO] Pulling latest (rebase + autostash)...
git pull --rebase --autostash
if errorlevel 1 (
  echo [ERROR] git pull failed. Please resolve conflicts.
  popd >nul & pause & exit /b 1
)

if "%HAD_STASH%"=="1" (
  echo [INFO] Re-applying local changes...
  git stash pop
)

REM 6) Submodules (if any)
if exist ".gitmodules" (
  echo [INFO] Updating submodules...
  git submodule sync --recursive
  git submodule update --init --recursive
)

:RUN_APP
echo [INFO] Repository up to date. Starting app...

REM === Original commands ===
call .venv\Scripts\activate.bat
echo ".venv\Scripts\activate"
python -m streamlit run ".\tiktok_analyzer_ui.py"

popd >nul
endlocal
