@echo off
chcp 65001 >nul
set PYTHONUTF8=1
set "DEST=%USERPROFILE%\Documents\bacame-corp"
echo Robot de day trading FICTIF de Bacame Corp.
echo Vrais prix, argent invente. Aucun compte, aucun mot de passe, aucun ordre reel.
echo.
if not exist "%DEST%\.venv\Scripts\pythonw.exe" echo ERREUR : lance d'abord installer-bacame.bat. & pause & exit /b 1
cd /d "%DEST%"
echo [1/3] Recuperation du robot...
git pull --rebase --autostash
if not exist societe\robot\robot_fictif.py echo ERREUR : le robot n'a pas ete telecharge. & pause & exit /b 1
echo [2/3] Premier tour, avec les vrais prix...
".venv\Scripts\python.exe" societe\robot\robot_fictif.py
if errorlevel 1 echo ERREUR au premier tour. Detail dans journal\robot\etat.json & pause & exit /b 1
if not exist journal\robot\tableau.html echo ERREUR : pas de tableau. & pause & exit /b 1
echo [3/3] Programmation toutes les 5 minutes...
powershell -NoProfile -Command "$a = New-ScheduledTaskAction -Execute '%DEST%\.venv\Scripts\pythonw.exe' -Argument 'societe\robot\robot_fictif.py' -WorkingDirectory '%DEST%'; $t = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5); $s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 5); Register-ScheduledTask -TaskName 'Bacame Corp - robot fictif' -Action $a -Trigger $t -Settings $s -Force -ErrorAction Stop | Out-Null"
if errorlevel 1 echo ERREUR : Windows a refuse la programmation. & pause & exit /b 1
start "" "%DEST%\journal\robot\tableau.html"
echo.
echo TERMINE. Le robot tourne tout seul tant que le PC est allume.
echo Pour l'arreter : supprime la tache "Bacame Corp - robot fictif" dans le Planificateur de taches Windows.
pause
