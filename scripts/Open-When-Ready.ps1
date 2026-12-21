param([string]$Url, [string]$Project)
for ($attempt = 0; $attempt -lt 80; $attempt++) {
    try {
        $health = Invoke-RestMethod -Uri ($Url + '/api/health') -TimeoutSec 1
        if ($health.ok -and $health.project -eq $Project) {
            Start-Process $Url
            exit 0
        }
    } catch {}
    Start-Sleep -Milliseconds 250
}
