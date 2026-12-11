param(
    [Parameter(Mandatory = $true)][string]$Dependencias,
    [Parameter(Mandatory = $true)][string]$Carpeta,
    [string]$VistasExcel,
    [switch]$SoloEditables
)

$ErrorActionPreference = 'Stop'
$python = Join-Path $Dependencias 'python/python.exe'
$node = Join-Path $Dependencias 'node/bin/node.exe'
$modulos = Join-Path $Dependencias 'node/node_modules'
$repositorio = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$destino = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Carpeta)
if ($destino.TrimEnd('\').Equals($repositorio, [StringComparison]::OrdinalIgnoreCase) -or
    $destino.StartsWith("$repositorio\", [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Los entregables deben guardarse fuera del repositorio.'
}
$temporal = Join-Path ([IO.Path]::GetTempPath()) ('statia-documentos-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $temporal | Out-Null
$datos = Join-Path $temporal 'casos.json'
$trabajo = Join-Path $temporal 'entregables'
try {
    & $python -B (Join-Path $PSScriptRoot 'generar.py') $trabajo $datos
    if ($LASTEXITCODE) { throw 'Falló la generación de los informes.' }
    $argumentos = @((Join-Path $PSScriptRoot 'excel.mjs'), $datos, $trabajo, $modulos)
    if ($VistasExcel) {
        $vistas = New-Item -ItemType Directory -Path $VistasExcel -Force
        $argumentos += $vistas.FullName
    }
    & $node @argumentos
    if ($LASTEXITCODE) { throw 'Falló la generación de Excel.' }
    if (-not $SoloEditables) {
        & (Join-Path $PSScriptRoot 'exportar_office.ps1') -Carpeta $trabajo
        & $python -B (Join-Path $PSScriptRoot 'verificar.py') $trabajo --formato-inicial
        if ($LASTEXITCODE) { throw 'Falló la verificación de los entregables.' }
    }
    New-Item -ItemType Directory -Path $destino -Force | Out-Null
    Get-ChildItem -LiteralPath $trabajo -File |
        Where-Object { $_.Extension -in '.docx', '.pdf', '.xlsx', '.md' } |
        Copy-Item -Destination $destino -Force
} finally {
    if (Test-Path -LiteralPath $trabajo) {
        Get-ChildItem -LiteralPath $trabajo -File | Remove-Item
        [IO.Directory]::Delete($trabajo)
    }
    if (Test-Path -LiteralPath $datos) { Remove-Item -LiteralPath $datos }
    [IO.Directory]::Delete($temporal)
}
