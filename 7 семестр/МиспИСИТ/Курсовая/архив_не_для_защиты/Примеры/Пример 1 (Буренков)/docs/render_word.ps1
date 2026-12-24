param(
  [Parameter(Mandatory=$true)][string]$InputDocx,
  [string]$OutputPdf,
  [switch]$Update
)
$ErrorActionPreference = 'Stop'
$inputPath = (Resolve-Path -LiteralPath $InputDocx).Path
if (-not $OutputPdf) { $OutputPdf = [IO.Path]::ChangeExtension($inputPath, '.pdf') }
$pdfPath = [IO.Path]::GetFullPath($OutputPdf)
$word = $null
$doc = $null
try {
  $word = New-Object -ComObject Word.Application
  $word.Visible = $false
  $word.DisplayAlerts = 0
  $word.AutomationSecurity = 3
  $doc = $word.Documents.Open($inputPath, $false, (-not $Update.IsPresent))
  if ($Update) {
    $doc.Repaginate()
    foreach ($toc in $doc.TablesOfContents) {
      $toc.Update()
      $toc.Range.Font.Name = 'Times New Roman'
      $toc.Range.Font.Size = 14
      $toc.Range.ParagraphFormat.LineSpacingRule = 0
      $toc.Range.ParagraphFormat.SpaceBefore = 0
      $toc.Range.ParagraphFormat.SpaceAfter = 0
      $toc.Range.ParagraphFormat.KeepWithNext = 0
    }
    $null = $doc.Fields.Update()
    $doc.Repaginate()
    foreach ($toc in $doc.TablesOfContents) { $toc.UpdatePageNumbers() }
    $doc.Save()
  }
  $doc.ExportAsFixedFormat($pdfPath, 17)
  $pages = $doc.ComputeStatistics(2)
  Write-Output "PDF: $pdfPath; pages: $pages"
} finally {
  if ($doc) { $doc.Close(0); [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($doc) }
  if ($word) { $word.Quit(); [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($word) }
  [GC]::Collect(); [GC]::WaitForPendingFinalizers()
}
