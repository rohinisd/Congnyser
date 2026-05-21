$Repo = "C:\Users\rohin\Projects\Airdawg_terminal"
$utf8 = New-Object System.Text.UTF8Encoding $false
$fixed = 0
Get-ChildItem "$Repo\tasks\*\solution\solve.sh", "$Repo\tasks\*\tests\test.sh" -ErrorAction SilentlyContinue | ForEach-Object {
    $t = [IO.File]::ReadAllText($_.FullName)
    if ($t -match "`r") {
        $t = $t -replace "`r`n", "`n" -replace "`r", "`n"
        [IO.File]::WriteAllText($_.FullName, $t, $utf8)
        $fixed++
        Write-Host "LF: $($_.FullName.Replace($Repo + '\',''))"
    }
}
Write-Host "Normalized $fixed files to LF"
