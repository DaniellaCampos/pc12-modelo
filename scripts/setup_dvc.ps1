# Script para inicializar Git + DVC para el dataset de PC12 (Persona 1)
# Ejecutar en PowerShell desde la raíz del repositorio.

$ErrorActionPreference = "Stop"

Write-Host "1. Verificando git y dvc..."
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Error "Git no está instalado."
}
if (-not (Get-Command dvc -ErrorAction SilentlyContinue)) {
    Write-Host "DVC no está instalado. Instalando dvc..."
    python -m pip install dvc
}

if (-not (Test-Path ".git")) {
    git init
    Write-Host "Repositorio Git inicializado."
}

if (-not (Test-Path ".dvc")) {
    dvc init
    Write-Host "DVC inicializado."
}

Write-Host "2. Registrando carpetas de imágenes en DVC..."
dvc add datos/train datos/test datos/dudosos

Write-Host "3. Listo. Archivos generados en datos/:"
Get-ChildItem datos/*.dvc, datos/.gitignore | Select-Object Name
