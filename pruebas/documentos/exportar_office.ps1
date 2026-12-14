param(
    [Parameter(Mandatory = $true)][string]$Carpeta,
    [switch]$Manuales,
    [switch]$Capstone,
    [ValidateSet('HU', 'UN', 'CB', 'CN', 'E2E', 'FU', 'CA', 'IN', 'AG')][string[]]$Informes
)

$ErrorActionPreference = 'Stop'

function Conservar-Autoria([string]$Ruta) {
    $paquete = [System.IO.Compression.ZipFile]::Open($Ruta, [System.IO.Compression.ZipArchiveMode]::Update)
    try {
        $flujo = $paquete.GetEntry('docProps/core.xml').Open()
        try {
            $propiedades = [System.Xml.XmlDocument]::new()
            $propiedades.Load($flujo)
            $ns = [System.Xml.XmlNamespaceManager]::new($propiedades.NameTable)
            $ns.AddNamespace('dc', 'http://purl.org/dc/elements/1.1/')
            $ns.AddNamespace('cp', 'http://schemas.openxmlformats.org/package/2006/metadata/core-properties')
            $autor = $propiedades.SelectSingleNode('/cp:coreProperties/dc:creator', $ns)
            $ultimaEdicion = $propiedades.SelectSingleNode('/cp:coreProperties/cp:lastModifiedBy', $ns)
            $ultimaEdicion.InnerText = $autor.InnerText
            $flujo.SetLength(0)
            $flujo.Position = 0
            $propiedades.Save($flujo)
        } finally {
            $flujo.Dispose()
        }
    } finally {
        $paquete.Dispose()
    }
}

$ruta = (Resolve-Path -LiteralPath $Carpeta).Path
if (($Manuales, $Capstone, [bool]$Informes).Where({ $_ }).Count -gt 1) { throw 'Elige manuales, Capstone o informes.' }
if ($Informes) {
    $nombres = @{
        HU = 'Pruebas de Humo Statia'
        UN = 'Pruebas Unitarias Statia'
        CB = 'Pruebas de Caja blanca Statia'
        CN = 'Pruebas de Caja negra Statia'
        E2E = 'Pruebas E2E Statia'
        FU = 'Pruebas Funcionales Statia'
        CA = 'Pruebas de Carga Statia'
        IN = 'Pruebas de Integración Statia'
        AG = 'Pruebas de Agentes (Terra) Statia'
    }
    $codigos = @($Informes | Select-Object -Unique)
    $esperados = $codigos.Count
    $archivos = @(foreach ($codigo in $codigos) {
        Get-Item -LiteralPath (Join-Path $ruta ($nombres[$codigo] + '.docx'))
    })
} elseif ($Capstone) {
    $esperados = 1
    $archivos = @(Get-Item -LiteralPath (Join-Path $ruta 'Informe Capstone Statia.docx'))
} else {
    $filtro = if ($Manuales) { 'Manual de * de Statia.docx' } else { 'Pruebas de * Statia.docx' }
    $esperados = if ($Manuales) { 2 } else { 6 }
    $archivos = @(Get-ChildItem -LiteralPath $ruta -File -Filter $filtro)
}
if ($archivos.Count -ne $esperados) { throw "Se esperaban $esperados documentos de Statia para exportar." }

$word = New-Object -ComObject Word.Application
try {
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $word.AutomationSecurity = 3
    foreach ($archivo in $archivos) {
        $documento = $word.Documents.Open($archivo.FullName, $false, (-not ($Informes -or $Capstone)), $false)
        try {
            if ($Informes) {
                $null = $documento.Fields.Update()
                $documento.Repaginate()
                foreach ($indice in $documento.TablesOfContents) { $indice.Update() }
                $documento.Repaginate()
                foreach ($indice in $documento.TablesOfContents) { $indice.UpdatePageNumbers() }
                $documento.Save()
            } elseif ($Capstone) {
                # Solo numeración e índices: el resto del documento no se toca.
                foreach ($campo in $documento.Fields) { if ($campo.Type -eq 12) { $null = $campo.Update() } }
                foreach ($indice in @($documento.TablesOfContents) + @($documento.TablesOfFigures)) { $indice.Update() }
                $documento.Save()
            }
            $pdf = Join-Path $ruta ($archivo.BaseName + '.pdf')
            # Exportar también las propiedades del documento, incluida la autoría.
            $documento.ExportAsFixedFormat($pdf, 17, $false, 0, 0, 1, 1, 0, $true)
            Write-Output "$($archivo.Name) -> PDF"
        } finally {
            $documento.Close(0)
        }
        if ($Informes -or $Capstone) { Conservar-Autoria $archivo.FullName }
    }
} finally {
    $word.Quit(0)
}

if ($Manuales -or $Informes -or $Capstone) { return }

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
