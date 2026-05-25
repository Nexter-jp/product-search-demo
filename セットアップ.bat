@echo off
chcp 65001 > nul
title 商品検索アプリ セットアップ
echo.
echo === 商品検索アプリ セットアップ ===
echo.
echo デスクトップにショートカットを作成します...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0セットアップ.ps1"
echo.
pause
