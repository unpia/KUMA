# Сборка KUMA.exe — один автономный файл (PyInstaller --onefile --windowed).
# Запуск из корня проекта:
#     powershell -ExecutionPolicy Bypass -File build.ps1

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

$name = "KUMA"
$spec = "build_exe.spec"

Write-Host "== Проверка/обновление PyInstaller ==" -ForegroundColor Cyan
python -m pip install --upgrade "pyinstaller>=6.15" | Out-Null

Write-Host "== Очистка прошлых сборок ==" -ForegroundColor Cyan
Remove-Item -Recurse -Force "build", "dist" -ErrorAction SilentlyContinue

Write-Host "== Сборка $name.exe (onefile + windowed) ==" -ForegroundColor Cyan
# onefile/windowed/name заданы внутри spec-файла.
python -m PyInstaller --noconfirm --clean $spec

Write-Host ""
$target = "dist\$name.exe"
if (Test-Path $target) {
    $sizeMb = [math]::Round((Get-Item $target).Length / 1MB, 1)
    Write-Host "Готово: $target ($sizeMb МБ)" -ForegroundColor Green
} else {
    Write-Error "Сборка не удалась: $target не найден."
}
