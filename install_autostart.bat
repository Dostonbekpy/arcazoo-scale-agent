@echo off
rem Agentni Windows ishga tushganda avtomatik ishlaydigan qiladi (Task Scheduler).
rem Administrator sifatida emas, kassir foydalanuvchisi nomidan ishga tushiring.
set DIR=%~dp0
schtasks /Create /F /TN "ArcaZoo Scale Agent" /SC ONLOGON /RL LIMITED /TR "\"%DIR%scale_agent.exe\""
if %errorlevel%==0 (
  echo Tayyor: agent har safar Windows'ga kirilganda ishga tushadi.
  schtasks /Run /TN "ArcaZoo Scale Agent"
) else (
  echo Xato: vazifa yaratilmadi.
)
pause
