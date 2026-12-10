param(
    [Parameter(Mandatory = $true)][string]$Carpeta,
    [switch]$Manuales
)

$ErrorActionPreference = 'Stop'
$ruta = (Resolve-Path -LiteralPath $Carpeta).Path
$filtro = if ($Manuales) { 'Manual de * de Statia.docx' } else { 'Pruebas de * Statia.docx' }
$esperados = if ($Manuales) { 2 } else { 6 }
$archivos = @(Get-ChildItem -LiteralPath $ruta -File -Filter $filtro)
if ($archivos.Count -ne $esperados) { throw "Se esperaban $esperados documentos de Statia para exportar." }

$word = New-Object -ComObject Word.Application
try {
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $word.AutomationSecurity = 3
    foreach ($archivo in $archivos) {
        $documento = $word.Documents.Open($archivo.FullName, $false, $true, $false)
        try {
            $pdf = Join-Path $ruta ($archivo.BaseName + '.pdf')
            # Exportar también las propiedades del documento, incluida la autoría.
            $documento.ExportAsFixedFormat($pdf, 17, $false, 0, 0, 1, 1, 0, $true)
            Write-Output "$($archivo.Name) -> PDF"
        } finally {
            $documento.Close(0)
        }
    }
} finally {
    $word.Quit(0)
}

if ($Manuales) { return }

$excel = New-Object -ComObject Excel.Application
try {
    $excel.Visible = $false
    $excel.DisplayAlerts = $false
    $excel.AutomationSecurity = 3
    $libro = $excel.Workbooks.Open((Join-Path $ruta 'casos de prueba.xlsx'), 0, $true)
    try {
        if ($libro.Sheets.Count -ne 2 -or $libro.Worksheets.Item(1).Name -cne 'Matriz de Pruebas' -or
            $libro.Worksheets.Item(2).Name -cne 'Casos de Prueba') {
            throw 'Excel abrió el archivo con hojas inesperadas.'
        }
        Write-Output 'casos de prueba.xlsx -> abierto en Excel'
    } finally {
        $libro.Close($false)
    }
} finally {
    $excel.Quit()
}
