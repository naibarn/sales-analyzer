@echo off
echo Starting TikTok Market Analyzer - DEBUG VERSION
echo ===============================================
echo This version includes extensive logging to debug navigation issues
echo.
streamlit run tiktok_analyzer_ui_debug.py --server.port 8503
pause