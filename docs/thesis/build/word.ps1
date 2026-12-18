# Opens the built .docx in Word, fills the table of contents and the indexes of figures and tables
# (with page numbers) and saves it.
param([string]$src = (Join-Path (Split-Path -Parent $PSScriptRoot) "Diplomatiki-Ergasia.docx"))
$w = New-Object -ComObject Word.Application
$w.Visible = $false
$w.DisplayAlerts = 0
try {
  $doc = $w.Documents.Open($src, $false, $false)
  foreach ($t in $doc.TablesOfContents) { $t.Update() }
  $doc.Repaginate()
  foreach ($t in $doc.TablesOfContents) { $t.UpdatePageNumbers() }
  "pages: " + $doc.ComputeStatistics(2)
  $i = 0; foreach ($t in $doc.TablesOfContents) { $i++; "index ${i}: " + $t.Range.Paragraphs.Count + " lines" }
  $doc.Save()
  $doc.Close()
  "saved $src"
} finally { $w.Quit() }
