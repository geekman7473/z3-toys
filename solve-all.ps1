param(
    [string]$PuzzleDir = "$PSScriptRoot\..\nyt-sudoku-scraper\sudoku",
    [string]$SolverScript = "$PSScriptRoot\sudoku.py",
    [int]$Parallel = [Environment]::ProcessorCount
)

$puzzleFiles = Get-ChildItem -Path $PuzzleDir -Filter "*.sdk" | Sort-Object Name
$total = $puzzleFiles.Count

if ($total -eq 0) {
    Write-Host "No .sdk files found in $PuzzleDir" -ForegroundColor Red
    exit 1
}

Write-Host "Solving $total puzzles with $Parallel parallel workers..." -ForegroundColor Cyan

$completed = [ref]0
$stopwatch = [System.Diagnostics.Stopwatch]::StartNew()

# Thread-safe collection for results
$resultBag = [System.Collections.Concurrent.ConcurrentBag[PSCustomObject]]::new()

$puzzleFiles | ForEach-Object -ThrottleLimit $Parallel -Parallel {
    $file = $_
    $solver = $using:SolverScript
    $bag = $using:resultBag
    $done = $using:completed
    $totalCount = $using:total
    $sw = $using:stopwatch

    try {
        $output = & python $solver -q -f $file.FullName 2>&1
        $solutionCount = [int]$output
    } catch {
        $solutionCount = -1
        $errorMsg = $_.Exception.Message
    }

    $n = [System.Threading.Interlocked]::Increment($done)
    $pct = [math]::Round(($n / $totalCount) * 100, 1)

    if ($n -gt $totalCount * 0.02) {
        $avgMs = $sw.Elapsed.TotalMilliseconds / $n
        $remainingMs = $avgMs * ($totalCount - $n)
        $eta = [TimeSpan]::FromMilliseconds($remainingMs)
        $etaStr = "{0:hh\:mm\:ss}" -f $eta
    } else {
        $etaStr = "calculating..."
    }

    $status = "$($file.Name)  |  $n/$totalCount ($pct%)  |  ETA: $etaStr"
    Write-Progress -Activity "Solving Sudoku Puzzles ($using:Parallel workers)" -Status $status -PercentComplete $pct

    if ($solutionCount -eq -1) {
        $bag.Add([PSCustomObject]@{ File = $file.Name; Solutions = -1; Error = $errorMsg })
    } elseif ($solutionCount -ne 1) {
        $bag.Add([PSCustomObject]@{ File = $file.Name; Solutions = $solutionCount; Error = $null })
    }
}

Write-Progress -Activity "Solving Sudoku Puzzles" -Completed
$stopwatch.Stop()
$totalTime = $stopwatch.Elapsed

$results = $resultBag | Sort-Object File
$multiSolution = @($results | Where-Object { $_.Solutions -gt 1 })
$failures = @($results | Where-Object { $_.Solutions -le 0 })

Write-Host "`n===== Results =====" -ForegroundColor Cyan
Write-Host "Total puzzles:  $total"
Write-Host "Workers:        $Parallel"
Write-Host "Total time:     $("{0:hh\:mm\:ss\.fff}" -f $totalTime)"

if ($multiSolution.Count -gt 0) {
    Write-Host "`nPuzzles with MULTIPLE solutions:" -ForegroundColor Yellow
    $multiSolution | Select-Object File, Solutions | Format-Table -AutoSize
} else {
    Write-Host "`nAll puzzles have exactly 1 solution." -ForegroundColor Green
}

if ($failures.Count -gt 0) {
    Write-Host "`nFailures:" -ForegroundColor Red
    $failures | Select-Object File, @{N='Reason';E={ if ($_.Error) { $_.Error } else { "No solutions" } }} | Format-Table -AutoSize
}
