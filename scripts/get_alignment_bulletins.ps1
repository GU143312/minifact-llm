# Cache a small, fixed sequence of official release pages, without scripts or remote dependencies.
[CmdletBinding()]
param([string]$Store = 'E:/MiniFact-LLM-runtime/datasets/alignment_20261216/bulletins')

$ErrorActionPreference = 'Stop'
$start = '3-02122026-ap'
$base = 'https://ec.europa.eu/eurostat/en/web/products-euro-indicators/w/'
[void][IO.Directory]::CreateDirectory($Store)
$key = $start
$seen = [Collections.Generic.HashSet[string]]::new()
for ($i = 0; $i -lt 27; $i++) {
    if ($key -notmatch '^3-[0-9]{8}-[a-z]+$' -or -not $seen.Add($key)) { throw 'Release link drift' }
    $file = Join-Path $Store "$key.html"
    $url = $base + $key
    if (-not (Test-Path -LiteralPath $file)) {
        $response = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 45 -MaximumRetryCount 1 -RetryIntervalSec 3
        if ($response.StatusCode -ne 200 -or $response.Content -notmatch '(?i)unemployment' -or
            $response.BaseResponse.RequestMessage.RequestUri.Host -ne 'ec.europa.eu') { throw "Wrong release $key" }
        $stream = [IO.File]::Open($file, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write)
        try {
            $response.RawContentStream.Position = 0
            $response.RawContentStream.CopyTo($stream)
        } finally { $stream.Dispose() }
        Start-Sleep -Seconds 1
    }
    $html = [IO.File]::ReadAllText($file, [Text.Encoding]::UTF8)
    $prior = @([regex]::Matches($html, 'href="[^"]*/products-euro-indicators/w/(3-\d{8}-[a-z]+)"') |
        ForEach-Object { $_.Groups[1].Value } | Where-Object { $_ -ne $key } | Sort-Object -Unique)
    Write-Output ("{0:D2} {1} {2}" -f $i, $key, $html.Length)
    if ($i -eq 26) {
        if ($key -ne '3-02102024-ap') { throw 'Check release sequence' }
        break
    }
    if ($prior.Count -ne 1) { throw "Expected one earlier release for $key, found $($prior.Count)" }
    $key = $prior[0]
}
