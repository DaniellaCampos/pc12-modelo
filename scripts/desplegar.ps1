# Despliegue azul/verde del servicio PC12 (Persona 4). Sin acentos: PowerShell 5.1 lee ANSI.
#   Desplegar:  powershell -ExecutionPolicy Bypass -File scripts/desplegar.ps1 -Imagen pc12-api:2.0.0
#   Volver:     powershell -ExecutionPolicy Bypass -File scripts/desplegar.ps1 -Volver
# El tunel apunta siempre al proxy (puerto 8000) y no se reinicia.
param(
    [string]$Imagen,
    [switch]$Volver,
    [string]$EnvFile = ".env",
    [int]$Puerto = 8000
)
$ErrorActionPreference = "Stop"
$Red = "pc12-red"
$Proxy = "pc12-proxy"

function Invoke-Docker {
    $salida = & docker @args
    if ($LASTEXITCODE -ne 0) { throw "Fallo: docker $($args[0]) $($args[1])" }
    $salida
}

function Test-Contenedor([string]$Nombre) {
    [bool](Invoke-Docker ps -aq --filter "name=^$Nombre$")
}

function Set-Destino([string]$Color) {
    $conf = @"
server {
    listen 80;
    client_max_body_size 20m;
    location / {
        proxy_pass http://pc12-${Color}:8000;
        proxy_set_header Host `$host;
        proxy_read_timeout 120s;
    }
}
"@
    $temporal = [IO.Path]::GetTempFileName()
    try {
        Set-Content -Path $temporal -Value $conf -Encoding ascii
        Invoke-Docker cp -q $temporal "${Proxy}:/etc/nginx/conf.d/default.conf" | Out-Null
    } finally {
        Remove-Item $temporal
    }
}

function Wait-Servicio([string]$Contenedor) {
    for ($i = 1; $i -le 30; $i++) {
        $estado = Invoke-Docker inspect -f "{{.State.Status}}" $Contenedor
        if ($estado -eq "running") {
            # sh redirige stderr dentro del contenedor: los primeros intentos pueden fallar
            & docker exec $Contenedor sh -c "python -m app.verificar >/dev/null 2>&1"
            if ($LASTEXITCODE -eq 0) { return $true }
        }
        Start-Sleep -Seconds 2
    }
    return $false
}

$hayProxy = Test-Contenedor $Proxy
$activo = $null
if ($hayProxy) {
    Invoke-Docker start $Proxy | Out-Null
    $conf = (Invoke-Docker exec $Proxy cat /etc/nginx/conf.d/default.conf) -join "`n"
    if ($conf -match "pc12-(azul|verde):8000") { $activo = $Matches[1] }
}
$nuevo = if ($activo -eq "azul") { "verde" } else { "azul" }

if ($Volver) {
    if (-not $activo -or -not (Test-Contenedor "pc12-$nuevo")) { throw "No hay version anterior." }
    Invoke-Docker start "pc12-$nuevo" | Out-Null
} else {
    if (-not $Imagen) { throw "Indica -Imagen, por ejemplo pc12-api:2.0.0" }
    if (-not (Test-Path $EnvFile)) { throw "No existe $EnvFile. Copia .env.example." }
    if (-not (Invoke-Docker network ls -q --filter "name=^$Red$")) {
        Invoke-Docker network create $Red | Out-Null
    }
    if (Test-Contenedor "pc12-$nuevo") { Invoke-Docker rm -f "pc12-$nuevo" | Out-Null }
    Invoke-Docker run -d --name "pc12-$nuevo" --network $Red --restart unless-stopped --env-file $EnvFile $Imagen | Out-Null
}

Write-Host "Verificando pc12-$nuevo (/health y /predict)..."
if (-not (Wait-Servicio "pc12-$nuevo")) {
    & docker logs --tail 20 "pc12-$nuevo"
    Invoke-Docker stop "pc12-$nuevo" | Out-Null
    throw "La version nueva no paso la verificacion. El trafico NO se movio."
}

if (-not $hayProxy) {
    Invoke-Docker create --name $Proxy --network $Red --restart unless-stopped -p "127.0.0.1:${Puerto}:80" nginx:1.28-alpine | Out-Null
    Set-Destino $nuevo
    Invoke-Docker start $Proxy | Out-Null
} else {
    Set-Destino $nuevo
    try {
        Invoke-Docker exec $Proxy nginx -q -t
        Invoke-Docker exec $Proxy nginx -q -s reload
    } catch {
        if ($activo) { Set-Destino $activo }
        throw
    }
}
Write-Host "Listo: el trafico va a pc12-$nuevo. La version anterior sigue disponible con -Volver."
