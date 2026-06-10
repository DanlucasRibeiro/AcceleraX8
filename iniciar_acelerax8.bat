@echo off
setlocal

cd /d "%~dp0"

echo Iniciando AceleraX8...
echo.

where py >nul 2>nul
if errorlevel 1 (
  echo Python Launcher nao encontrado.
  echo Instale o Python ou execute manualmente: python Main.py
  pause
  exit /b 1
)

start "AceleraX8 - Servidor RFID" /D "%~dp0" cmd /k py Main.py

timeout /t 2 /nobreak >nul
start "" "%~dp0index.html"
start "" "%~dp0display.html"

echo Sistema iniciado.
echo Servidor: ws://localhost:8765
echo Placar: index.html
echo PlacarPlay: display.html
echo.
echo Pode fechar esta janela. Para encerrar o sistema, feche a janela "AceleraX8 - Servidor RFID".
pause
