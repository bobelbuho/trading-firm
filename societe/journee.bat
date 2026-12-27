@echo off
cd /d "%~dp0.."
if not exist journal mkdir journal
".venv\Scripts\python.exe" societe\journee.py > journal\derniere-journee.txt 2>&1
