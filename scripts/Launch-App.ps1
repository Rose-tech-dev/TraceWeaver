$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$config = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'app-config.json') -Raw | ConvertFrom-Json
$url = 'http://127.0.0.1:' + $config.port
try {
    $health = Invoke-RestMethod -Uri ($url + '/api/health') -TimeoutSec 2
    if ($health.project -eq $config.name) {
        Write-Host ($config.name + ' is already running at ' + $url)
        Write-Host 'Use the original app terminal for operator passcodes and to stop the server.'
        Start-Process $url
        exit 0
    }
    throw 'This port belongs to another application.'
} catch {
    if ($_.Exception.Message -eq 'This port belongs to another application.') { throw }
}
$runtime = $null
$serverArgs = @()
switch ($config.runtime) {
    'go-binary' {
        $runtime = Join-Path $projectRoot 'bin\permitgraph.exe'
        $serverArgs = @('serve','--port',[string]$config.port,'--data','.workspace','--web','web-dist')
    }
    'node' {
        $command = Get-Command node.exe -ErrorAction SilentlyContinue
        if (-not $command) { throw 'Install Node.js 24 LTS, then reopen this launcher.' }
        $runtime = $command.Source
        $version = [version]((& $runtime --version).Trim().TrimStart('v'))
        if ($version -lt [version]'24.12' -or $version.Major -ne 24) { throw 'ContainmentLab requires Node.js 24.12 or newer in the Node 24 LTS line.' }
        $serverArgs = @('dist/server.mjs','--port',[string]$config.port,'--data','.workspace')
    }
    'python' {
        $uvPath = Join-Path $env:APPDATA 'uv\python'
        if (Test-Path -LiteralPath $uvPath) {
            $candidates = Get-ChildItem -LiteralPath $uvPath -Directory |
                Where-Object { $_.Name -match '^cpython-3\.(12|13|14)\.' } |
                Sort-Object Name -Descending
            foreach ($candidate in $candidates) {
                $candidatePath = Join-Path $candidate.FullName 'python.exe'
                if (Test-Path -LiteralPath $candidatePath) { $runtime = $candidatePath; break }
            }
        }
        if (-not $runtime) {
            $pyCommand = Get-Command py.exe -ErrorAction SilentlyContinue
            if ($pyCommand) {
                $runtime = $pyCommand.Source
                $serverArgs = @('-3')
            } else {
                $pythonCommand = Get-Command python.exe -ErrorAction SilentlyContinue
                if ($pythonCommand -and $pythonCommand.Source -notlike '*WindowsApps*') { $runtime = $pythonCommand.Source }
            }
        }
        if (-not $runtime) { throw 'Install Python 3.12 or newer, then reopen this launcher.' }
        & $runtime @serverArgs -c 'import sys; assert sys.version_info >= (3,12), "Python 3.12 or newer is required"'
        if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 or newer is required.' }
        $serverArgs += @('-m',[string]$config.module,'--port',[string]$config.port,'--data','.workspace')
    }
}
if (-not $runtime) { throw 'Unknown app runtime.' }
Write-Host ''
Write-Host ($config.name + ' - ' + $url) -ForegroundColor Green
Write-Host 'Your browser opens when the server is ready.'
Write-Host 'Keep this terminal open. Press Ctrl+C here to stop the app.'
Write-Host 'Saved data stays in this project''s .workspace directory.'
Write-Host ''
$readyScript = Join-Path $PSScriptRoot 'Open-When-Ready.ps1'
$helperArguments = '-NoProfile -ExecutionPolicy Bypass -File "{0}" -Url "{1}" -Project "{2}"' -f $readyScript, $url, $config.name
Start-Process -FilePath (Join-Path $PSHOME 'powershell.exe') -ArgumentList $helperArguments -WindowStyle Hidden
& $runtime @serverArgs
if ($LASTEXITCODE -ne 0) { throw ('The app exited with code ' + $LASTEXITCODE + '. Read the message above.') }
