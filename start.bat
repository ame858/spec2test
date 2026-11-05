@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul
cd /d "%~dp0"

echo ============================================
echo   VeriSpec · 一键启动
echo ============================================
echo.

if not exist "data\logs" mkdir "data\logs" >nul 2>&1

rem ---- 1) 检查端口 ----
set "API_UP="
set "UI_UP="
netstat -ano 2>nul | findstr /C:":8000" | findstr /C:"LISTENING" >nul && set "API_UP=1"
netstat -ano 2>nul | findstr /C:":3000" | findstr /C:"LISTENING" >nul && set "UI_UP=1"

rem ---- 2) 找解释器 ----
set "PYCMD="
call :try "py -3.12"
if not defined PYCMD call :try "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not defined PYCMD call :try "python"
if not defined PYCMD goto nopython
echo [ok] 解释器：%PYCMD%

rem ---- 3) 前端依赖与构建（源码比构建新则重建）----
if not exist "webapp\node_modules" (
  echo [i] 首次运行，安装前端依赖...
  pushd webapp
  call npm install
  popd
)
call :need_build
if defined NEED_BUILD (
  echo [i] 前端源码有更新，正在构建...
  pushd webapp
  call npm run build
  if errorlevel 1 (
    echo [warn] 构建失败，界面可能不是最新版本
  )
  popd
) else (
  echo [i] 前端构建已是最新
)

rem ---- 4) 启动 API ----
if defined API_UP (
  echo [i] API 已在 :8000 运行
) else (
  echo [i] 启动 API...
  start "VeriSpec API" /D "%~dp0" cmd /c "%PYCMD% -u scripts\serve.py --no-browser >> data\logs\api-start.log 2>&1"
  call :wait_health
)

rem ---- 5) 启动界面 ----
if defined UI_UP (
  echo [i] 界面已在 :3000 运行
) else (
  echo [i] 启动界面...
  start "VeriSpec UI" /D "%~dp0webapp" cmd /c "npm run start >> ..\data\logs\ui-start.log 2>&1"
)

start "" http://127.0.0.1:3000/
echo.
echo [ok] 界面：http://127.0.0.1:3000/
echo      API ：http://127.0.0.1:8000/api/health
echo      日志：data\logs\serve.log / api-start.log / ui-start.log
echo      关闭 “VeriSpec API” 与 “VeriSpec UI” 窗口即停止服务
echo.
pause
exit /b 0

:need_build
set "NEED_BUILD="
if not exist "webapp\.next\BUILD_ID" (
  set "NEED_BUILD=1"
  goto :eof
)
%PYCMD% -c "import os,sys; b=os.path.getmtime('webapp/.next/BUILD_ID'); ds=('app','components','lib','views'); fs=[os.path.join(r,f) for d in ds for r,_,names in os.walk(os.path.join('webapp',d)) for f in names]; sys.exit(1 if fs and max(os.path.getmtime(p) for p in fs)>b else 0)"
if errorlevel 1 set "NEED_BUILD=1"
goto :eof

:wait_health
for /l %%i in (1,1,30) do (
  %PYCMD% -c "import sys,urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=2).status==200 else 1)" >nul 2>&1
  if not errorlevel 1 (
    echo [ok] API 已就绪
    goto :eof
  )
  timeout /t 1 >nul
)
echo [warn] API 未在 30 秒内就绪，请查看 data\logs\api-start.log
goto :eof

:nopython
echo [1/3] 未检测到可用的 Python（建议 3.12，最低 3.9）。
echo [2/3] 安装 Python：https://www.python.org/downloads/  安装时勾选 Add to PATH。
echo [3/3] 仅浏览结果无需额外依赖；重跑数据再执行 pip install -r requirements.txt
echo.
pause
exit /b 1

:try
set "RAW=%~1"
echo %RAW% | findstr /I /E ".exe" >nul
if errorlevel 1 (set "CAND=%RAW%") else (set "CAND="%RAW%"")
%CAND% -c "import sys; raise SystemExit(0 if sys.version_info >= (3,9) else 1)" >nul 2>&1
if errorlevel 1 goto :eof
set "PYCMD=%CAND%"
goto :eof
