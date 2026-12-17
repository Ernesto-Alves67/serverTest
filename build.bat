@echo off
setlocal
pushd "%~dp0" || exit /b 1

set "BUILD_PYTHON=build\venv-windows\Scripts\python.exe"
"%BUILD_PYTHON%" -m pip --version >nul 2>&1
if errorlevel 1 (
    where py >nul 2>&1
    if errorlevel 1 (
        python -m venv build\venv-windows || goto :failed
    ) else (
        py -3 -m venv build\venv-windows || goto :failed
    )
)

"%BUILD_PYTHON%" -m pip install . "PyInstaller>=6.12,<7" || goto :failed
"%BUILD_PYTHON%" -m PyInstaller ^
    --noconfirm --onefile --windowed --name http-tester ^
    --icon "%CD%\assets\http-tester.ico" ^
    --distpath dist --workpath build\windows --specpath build\windows ^
    src\http_tester\__main__.py || goto :failed

echo Executavel gerado: "%CD%\dist\http-tester.exe"
popd
exit /b 0

:failed
echo Falha ao gerar o executavel. 1>&2
popd
exit /b 1
