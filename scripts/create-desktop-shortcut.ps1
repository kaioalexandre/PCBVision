# Cria atalho PCBVision na Area de Trabalho
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Launcher = Join-Path $PSScriptRoot "launch-pcbvision.ps1"
$Desktop = [Environment]::GetFolderPath("Desktop")
$ShortcutPath = Join-Path $Desktop "PCBVision.lnk"
$BatPath = Join-Path $Desktop "PCBVision.bat"

$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = "powershell.exe"
$Shortcut.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$Launcher`""
$Shortcut.WorkingDirectory = $ProjectRoot
$Shortcut.Description = "PCBVision - Inspecao Visual de PCB"
$Shortcut.Save()

@"
@echo off
title PCBVision
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$Launcher"
"@ | Set-Content -Path $BatPath -Encoding ASCII

Write-Host ""
Write-Host "Atalhos criados na Area de Trabalho:" -ForegroundColor Green
Write-Host "  $ShortcutPath"
Write-Host "  $BatPath"
Write-Host ""
Write-Host "Clique duplo para abrir a aplicacao localmente." -ForegroundColor Cyan
