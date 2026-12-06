@echo off
rem VagaStrata: build the picture reader strata-vision (terminal\tools\vision: Strata's own Qwen vision tower, no llama.cpp).
rem
rem Usage:   vaga\build_vision.cmd [cuda_arch]
rem Default: cuda_arch 120-real (RTX 50 cards). The program reads pictures on the GPU with --gpu, and on the CPU without it.
rem Output:  build\vaga-vision\bin\vagastrata-vision.exe
rem
rem Settings: the same as vaga\build.cmd (VAGA_CUDA, VAGA_JOBS, or vaga\local.cmd, which git ignores).
rem The build is native for this CPU (STRATA_PORTABLE=OFF): do not copy the program to another PC.
setlocal EnableExtensions

set "ROOT=%~dp0.."
if exist "%~dp0local.cmd" call "%~dp0local.cmd"

set "ARCH=%~1"
if "%ARCH%"=="" set "ARCH=120-real"
if "%VAGA_JOBS%"=="" set "VAGA_JOBS=8"
if "%VAGA_CUDA%"=="" set "VAGA_CUDA=%CUDA_PATH%"
if not exist "%VAGA_CUDA%\bin\nvcc.exe" (
    echo ERROR: nvcc.exe not found. Set VAGA_CUDA to the CUDA toolkit folder.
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

set "BUILD=%ROOT%\build\vaga-vision"
cmake -S "%ROOT%\terminal\tools\vision" -B "%BUILD%" -G Ninja ^
    -DCMAKE_BUILD_TYPE=Release ^
    -DSTRATA_VISION_CUDA=ON ^
    -DSTRATA_PORTABLE=OFF ^
    -DCMAKE_CUDA_ARCHITECTURES=%ARCH% ^
    "-DCMAKE_CUDA_COMPILER=%VAGA_CUDA%\bin\nvcc.exe" ^
    "-DCUDAToolkit_ROOT=%VAGA_CUDA%" || exit /b 1
cmake --build "%BUILD%" --target strata-vision -j %VAGA_JOBS% || exit /b 1
move /y "%BUILD%\bin\strata-vision.exe" "%BUILD%\bin\vagastrata-vision.exe" >nul || exit /b 1
echo OK: %BUILD%\bin\vagastrata-vision.exe
