@echo off
title Copa do Mundo 2026 - Sistema de Apostas
color 1F
echo.
echo  =====================================================
echo   Copa do Mundo 2026 - Sistema de Apostas
echo  =====================================================
echo.
echo  Iniciando o servidor...
echo.
echo  Acesse no navegador: http://localhost:5000
echo.
echo  Para encerrar, feche esta janela ou pressione Ctrl+C
echo  =====================================================
echo.
start "" "http://localhost:5000"
"C:\Users\lcrbs\AppData\Local\Python\bin\python.exe" app.py
pause
