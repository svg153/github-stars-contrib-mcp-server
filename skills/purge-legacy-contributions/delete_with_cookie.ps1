<#
.SYNOPSIS
  Borra contribuciones legacy (externalId=null) de stars.github.com reenviando
  la server action de Next.js del borrado, AUTORIZADO con cookies NextAuth.

.DESCRIPTION
  El REST API no puede borrar entradas legacy (DELETE -> 405). Esta ruta web solo
  acepta cookies de sesion; el bearer token no vale aqui.

  IMPORTANTE:
  - Usa curl.exe SIEMPRE. Invoke-WebRequest devuelve un no-op silencioso (200 {})
    para esta server action aunque los headers sean correctos: NO borra nada.
  - Senal de exito por peticion: cuerpo de respuesta >1 KB (stream RSC real).
    Un cuerpo "{}" o vacio = fallo/no-op.
  - NextAction y DeploymentId cambian con cada despliegue de stars.github.com:
    capturaelos de un borrado manual reciente (DevTools > Network > Copy as cURL).

.USAGE
  1. Rellena Cookie, NextAction, DeploymentId e Ids abajo.
  2. pwsh ./delete_with_cookie.ps1   (funciona tambien con PowerShell 5.1)

.NOTES
  No subas este fichero con cookies reales. Anyade una entrada placeholder
  al commit y rellena los valores solo en local (o usa variables de entorno).
#>

[CmdletBinding()]
param()

# >>> EDICION: rellena estos valores (NO los commitees) <<<
$Cookie = $env:STARS_COOKIE            # si se define la env var, manda sobre lo de abajo
if (-not $Cookie) { $Cookie = "RELLENA_CON_tus_2_cookies_NextAuth" }
$NextAction = if ($env:STARS_NEXT_ACTION) { $env:STARS_NEXT_ACTION } else { "RELLENA_con_hash_next_action" }
$DeploymentId = if ($env:STARS_DEPLOYMENT_ID) { $env:STARS_DEPLOYMENT_ID } else { "RELLENA_con_x_deployment_id" }

$Ids = @(
    # "cmxxxxxxxxxxxxxxxxxxxxxxx",
    # "cmxxxxxxxxxxxxxxxxxxxxxxx",
)

if ($Cookie -like "RELLENA*" -or $Ids.Count -eq 0) {
    Write-Error "Faltan valores: rellena Cookie, NextAction, DeploymentId e Ids (o usa STARS_COOKIE/STARS_NEXT_ACTION/STARS_DEPLOYMENT_ID)."
    exit 1
}

$Headers = @(
    "-H", "accept: text/x-component",
    "-H", "content-type: text/plain;charset=UTF-8",
    "-H", "next-action: $NextAction",
    "-H", "x-deployment-id: $DeploymentId",
    "-H", "origin: https://stars.github.com",
    "-H", "referer: https://stars.github.com/me/contributions",
    "-b", $Cookie
)

$bodyFile = Join-Path ([System.IO.Path]::GetTempPath()) "stars_delete_body.json"
$ok = 0; $fail = 0; $noop = 0

foreach ($id in $Ids) {
    Set-Content -Path $bodyFile -Value ("[`"$id`"]") -NoNewline -Encoding ascii
    $out = & curl.exe -s -o (Join-Path ([System.IO.Path]::GetTempPath()) "stars_delete_resp.txt") -w "%{http_code} %{size_download}" `
        --url "https://stars.github.com/me/contributions" `
        @Headers `
        --data-binary "@$bodyFile"

    $parts = $out -split " "
    $code = [int]$parts[0]; $size = [int]$parts[1]

    if ($code -eq 401 -or $code -eq 403) {
        Write-Host "DETENIDO: sesion no valida (HTTP $code). Captura cookies nuevas." -ForegroundColor Red
        break
    }
    if ($code -eq 200 -and $size -gt 1000) {
        $ok++; Write-Host "OK $code ${size}B - $id" -ForegroundColor Green
    } elseif ($code -eq 200) {
        $noop++; Write-Host "NO-OP $code ${size}B - $id (cuerpo pequeno: hash/deployment caducados?)" -ForegroundColor Yellow
    } else {
        $fail++; Write-Host "FAIL $code ${size}B - $id" -ForegroundColor Red
    }
    Start-Sleep -Milliseconds 600
}

Remove-Item $bodyFile -ErrorAction SilentlyContinue
Remove-Item (Join-Path ([System.IO.Path]::GetTempPath()) "stars_delete_resp.txt") -ErrorAction SilentlyContinue

Write-Host ""
Write-Host "FIN: $ok borradas, $fail fallidas, $noop no-op de $($Ids.Count)."
if ($noop -gt 0) {
    Write-Host "Hay no-ops: vuelve a capturar next-action/x-deployment-id de un borrado manual y reintenta solo los IDs pendientes." -ForegroundColor Yellow
}
Write-Host "Verifica despues con GET /api/contributions?page=N (bearer) que no queden items con externalId null."
