@echo off
chcp 65001 >nul
set PYTHONUTF8=1
set "DEST=%USERPROFILE%\Documents\bacame-corp"
echo Installation de la routine quotidienne de Bacame Corp.
echo Aucun ordre, aucun argent, aucun mot de passe.
echo.
where git >nul 2>&1
if errorlevel 1 echo ERREUR : Git n'est pas installe. & pause & exit /b 1
if not exist "%DEST%\.git" git clone https://github.com/bobelbuho/trading-firm "%DEST%"
if not exist "%DEST%\societe\journee.py" echo ERREUR : telechargement du projet impossible. & pause & exit /b 1
cd /d "%DEST%"
set "PY="
for %%V in (3.12 3.13 3.11) do if not defined PY py -%%V -c "pass" >nul 2>&1 && set "PY=py -%%V"
if not defined PY if exist C:\Python312\python.exe set "PY=C:\Python312\python.exe"
if not defined PY set "PY=python"
if not exist .venv\Scripts\python.exe %PY% -m venv .venv
if not exist .venv\Scripts\python.exe echo ERREUR : Python introuvable. & pause & exit /b 1
echo [1/4] Installation des outils (quelques minutes)...
".venv\Scripts\python.exe" -m pip install -q -r societe\requirements-pc.txt
if errorlevel 1 echo ERREUR d'installation. & pause & exit /b 1
echo [2/4] Autorisation GitHub (une fenetre peut s'ouvrir)...
git push --dry-run origin HEAD:main
if errorlevel 1 echo ERREUR : GitHub refuse l'envoi. Connecte-toi puis relance ce fichier. & pause & exit /b 1
echo [3/4] Programmation chaque soir a 22h47...
powershell -NoProfile -Command "$a = New-ScheduledTaskAction -Execute '%DEST%\societe\journee.bat'; $t = New-ScheduledTaskTrigger -Daily -At '22:47'; $s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 3); Register-ScheduledTask -TaskName 'Bacame Corp - journee' -Action $a -Trigger $t -Settings $s -Force -ErrorAction Stop | Out-Null"
if errorlevel 1 echo ERREUR : Windows a refuse la programmation. & pause & exit /b 1
echo [4/4] Premiere journee, maintenant (10 a 30 minutes)...
call societe\journee.bat
type journal\derniere-journee.txt
echo.
echo TERMINE. Pour tout arreter : supprime la tache "Bacame Corp - journee" dans le Planificateur de taches Windows.
pause
