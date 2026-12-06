@echo off
rem VagaStrata: build the CUDA engine for one model shape and one GPU type.
rem
rem Usage:   vaga\build.cmd [shape] [cuda_arch]
rem Default: shape q4_lite (Qwen4-35B-A3B), cuda_arch 120-real (RTX 50 cards).
rem          The q4_lite name also turns on the Qwen4 speed-ups (STRATA_Q4_OPT, cmake/strata_geometry.cmake).
rem Output:  build\vaga-<shape>\vagastrata.exe (CMake links strata.exe; the script renames it)
rem
rem Settings (environment variables, or put them in vaga\local.cmd, which git ignores):
rem   VAGA_CUDA  the CUDA toolkit folder (it must contain bin\nvcc.exe). Default: CUDA_PATH.
rem   VAGA_JOBS  parallel compile jobs. Default: 8 (each nvcc job can use 1-2 GB of RAM).
setlocal EnableExtensions

set "ROOT=%~dp0.."
if exist "%~dp0local.cmd" call "%~dp0local.cmd"

set "SHAPE=%~1"
if "%SHAPE%"=="" set "SHAPE=q4_lite"
set "ARCH=%~2"
if "%ARCH%"=="" set "ARCH=120-real"
if "%VAGA_JOBS%"=="" set "VAGA_JOBS=8"
if "%VAGA_CUDA%"=="" set "VAGA_CUDA=%CUDA_PATH%"
if not exist "%VAGA_CUDA%\bin\nvcc.exe" (
    echo ERROR: nvcc.exe not found. Set VAGA_CUDA to the CUDA toolkit folder.
    exit /b 1
)
if not exist "%ROOT%\engine\include\strata\core\geometries\%SHAPE%.hpp" (
    echo ERROR: unknown shape "%SHAPE%". See engine\include\strata\core\geometries.
    exit /b 1
)

rem Visual Studio 2022 (CUDA 13.0 to 13.2 accept only VS 2022): the C++ compiler, CMake and Ninja.
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VS="
for /f "usebackq delims=" %%i in (`"%VSWHERE%" -version [17^,18^) -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VS=%%i"
if "%VS%"=="" (
    echo ERROR: Visual Studio 2022 with the C++ tools was not found.
    exit /b 1
)
call "%VS%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
set "PATH=%VAGA_CUDA%\bin;%VS%\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin;%VS%\Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja;%PATH%"

set "BUILD=%ROOT%\build\vaga-%SHAPE%"
cmake -S "%ROOT%\engine" -B "%BUILD%" -G Ninja ^
    -DCMAKE_BUILD_TYPE=Release ^
    -DSTRATA_ENABLE_CUDA=ON ^
    -DSTRATA_BUILD_TESTS=OFF ^
    -DSTRATA_GEOMETRY=%SHAPE% ^
    -DCMAKE_CUDA_ARCHITECTURES=%ARCH% ^
    "-DCMAKE_CUDA_COMPILER=%VAGA_CUDA%\bin\nvcc.exe" ^
    "-DCUDAToolkit_ROOT=%VAGA_CUDA%" || exit /b 1
cmake --build "%BUILD%" --target strata -j %VAGA_JOBS% || exit /b 1
move /y "%BUILD%\strata.exe" "%BUILD%\vagastrata.exe" >nul || exit /b 1
echo OK: %BUILD%\vagastrata.exe
