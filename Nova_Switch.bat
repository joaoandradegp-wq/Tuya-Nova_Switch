@echo off
cd /d "%~dp0"
set "PY=py -3"
set "PYW=pyw -3"
%PY% --version >nul 2>&1
if errorlevel 1 (
  set "PY=python"
  set "PYW=pythonw"
)
%PY% --version >nul 2>&1
if errorlevel 1 (
  echo Python 3 nao encontrado. Instale em https://www.python.org/downloads/
  pause
  exit /b 1
)
%PY% -c "import tinytuya, tuya_sharing, qrcode, cryptography" >nul 2>&1
if errorlevel 1 (
  echo Instalando as bibliotecas, so na primeira vez...
  %PY% -m pip install tinytuya tuya-device-sharing-sdk qrcode cryptography
  if errorlevel 1 (
    echo A instalacao falhou. Veja a mensagem acima.
    pause
    exit /b 1
  )
)
start "" %PYW% nova_switch.py
