@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv_dml\Scripts\python.exe" (
    python -m venv .venv_dml
)

".venv_dml\Scripts\python.exe" -m pip install --upgrade pip
".venv_dml\Scripts\python.exe" -m pip install -r requirements-dml.txt
