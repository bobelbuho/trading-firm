@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
if not exist trading-firm\main.py tar -xf projet.zip
if not exist trading-firm\main.py echo ERREUR : projet.zip introuvable. & pause & exit /b 1
cd trading-firm
echo Ce programme ne passe AUCUN ordre et n'utilise AUCUN argent.
echo.
set "PY="
for %%V in (3.12 3.13 3.11 3.14) do if not defined PY py -%%V -c "pass" >nul 2>&1 && set "PY=py -%%V"
if not defined PY if exist C:\Python312\python.exe set "PY=C:\Python312\python.exe"
if not defined PY set "PY=python"
if not exist .venv\Scripts\python.exe %PY% -m venv .venv
if not exist .venv\Scripts\python.exe echo ERREUR : Python introuvable. & pause & exit /b 1
set "VPY=.venv\Scripts\python.exe"
echo [1/3] Installation...
"%VPY%" -m pip install -q --upgrade yfinance tzdata pytest python-dotenv > ..\installation.txt 2>&1
if errorlevel 1 echo ERREUR d'installation, voir installation.txt & pause & exit /b 1
echo [2/3] Verification du programme...
"%VPY%" -m pytest -q > ..\verification.txt 2>&1
if errorlevel 1 echo ERREUR : verification ratee, le test n'est PAS lance. Voir verification.txt & pause & exit /b 1
echo [3/3] Test de la strategie sur les vrais prix (quelques minutes)...
"%VPY%" research\validate_trend_vol.py > ..\resultat.txt 2>&1
type ..\resultat.txt
echo.
echo Termine. Le resultat est dans resultat.txt
pause
