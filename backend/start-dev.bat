@echo off
cd /d %~dp0
echo Starting Cloud SQL Proxy...
start "" database\cloud-sql-proxy.exe -instances=reference-tine-454310-e8:europe-southwest1:fyp=tcp:5432 -credential_file=database\key.json
echo Proxy started. Starting Flask app...
C:\ProgramData\anaconda3\envs\FYP-Test\python.exe app.py
pause
