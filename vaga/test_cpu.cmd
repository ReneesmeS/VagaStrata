@echo off
rem VagaStrata: build and run the CPU tests of the engine (no GPU, no model file, no download).
rem
rem Usage:   vaga\test_cpu.cmd [name pattern]
rem          The pattern selects tests (ctest -R), for example: vaga\test_cpu.cmd "dot|quant". Default: all tests.
rem Output:  build\vaga-tests (about 640 MB). The program of vaga\build.cmd does not change.
rem
rem The tests compare the CPU kernels with ggml bit for bit. The reference is engine\third_party\strata-ggml; only the
rem tests build it. Tests for CPU instructions that this machine does not have are skipped.
rem
rem Settings (environment variables, or put them in vaga\local.cmd, which git ignores):
rem   VAGA_JOBS  parallel compile jobs. Default: 8.
setlocal EnableExtensions

set "ROOT=%~dp0.."
if exist "%~dp0local.cmd" call "%~dp0local.cmd"
if "%VAGA_JOBS%"=="" set "VAGA_JOBS=8"
set "BUILD=%ROOT%\build\vaga-tests"

rem Visual Studio 2022: the C++ compiler, CMake and Ninja.
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VS="
for /f "usebackq delims=" %%i in (`"%VSWHERE%" -version [17^,18^) -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VS=%%i"
if "%VS%"=="" (
    echo ERROR: Visual Studio 2022 with the C++ tools was not found.
    exit /b 1
)
call "%VS%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
set "PATH=%VS%\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin;%VS%\Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja;%PATH%"

rem CMake reads the preset cpu-check-native from engine\CMakePresets.json.
pushd "%ROOT%\engine" || exit /b 1
cmake --preset cpu-check-native -B "%BUILD%" || (popd & exit /b 1)
popd
cmake --build "%BUILD%" --parallel %VAGA_JOBS% || exit /b 1
if "%~1"=="" (
    ctest --test-dir "%BUILD%" --output-on-failure --parallel 6 --timeout 300 --no-tests=error
) else (
    ctest --test-dir "%BUILD%" --output-on-failure --parallel 6 --timeout 300 --no-tests=error -R "%~1"
)
exit /b %errorlevel%
