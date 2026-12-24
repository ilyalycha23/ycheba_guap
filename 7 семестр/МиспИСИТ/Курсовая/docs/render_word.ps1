param(
  [string]$InputDocx = "D:\ycheba_guap\7 семестр\МиспИСИТ\Курсовая\ПЗ_Лаврешин_АИС_учета_платежей.docx"
)
$ErrorActionPreference = 'Stop'
$inputPath = (Resolve-Path -LiteralPath $InputDocx).Path
$pdfPath = [IO.Path]::ChangeExtension($inputPath, '.pdf')
$word = $null
$doc = $null
try {
  $word = New-Object -ComObject Word.Application
  $word.Visible = $false
  $word.DisplayAlerts = 0
  $doc = $word.Documents.Open($inputPath, $false, $false)
  $doc.Repaginate()
  foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
  $null = $doc.Fields.Update()
  foreach ($toc in $doc.TablesOfContents) {
    foreach ($para in $toc.Range.Paragraphs) {
      $para.Range.Font.Name = "Times New Roman"
      $para.Range.Font.Size = 14
      $para.Format.LineSpacingRule = 0
      $para.Format.SpaceBefore = 0
      $para.Format.SpaceAfter = 0
      $para.Format.LineSpacing = 16
    }
  }
  $doc.Repaginate()
  foreach ($toc in $doc.TablesOfContents) { $toc.UpdatePageNumbers() }
  $doc.Save()
  $doc.ExportAsFixedFormat($pdfPath, 17)
  $pages = $doc.ComputeStatistics(2)
  Write-Output "PDF: $pdfPath; pages: $pages"
} finally {
  if ($doc) { $doc.Close(0); [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($doc) }
  if ($word) { $word.Quit(); [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($word) }
  [GC]::Collect(); [GC]::WaitForPendingFinalizers()
}
