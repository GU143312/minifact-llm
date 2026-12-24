# Save the preceding monthly HTML reports only, without third-party resources.
[CmdletBinding()]
param([string]$Store = 'E:/MiniFact-LLM-runtime/datasets/alignment_20261216/earlier')

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[void][IO.Directory]::CreateDirectory($Store)
$key = '3-30082024-bp'
$base = 'https://ec.europa.eu/eurostat/en/web/products-euro-indicators/w/'
$seen = [Collections.Generic.HashSet[string]]::new()
for ($i=0; $i -lt 14; $i++) {
    if ($key -notmatch '^3-[0-9]{8}-[a-z]+$' -or -not $seen.Add($key)) { throw 'Unexpected release ID' }
    $file = Join-Path $Store "$key.html"
    if (-not (Test-Path -LiteralPath $file)) {
        $response = Invoke-WebRequest -Uri ($base+$key) -UseBasicParsing -TimeoutSec 40 -MaximumRetryCount 1 -RetryIntervalSec 3
        if ($response.StatusCode -ne 200 -or $response.Content -notmatch '(?i)unemployment' -or
            $response.BaseResponse.RequestMessage.RequestUri.Host -ne 'ec.europa.eu' -or
            $response.Content -notmatch '(?i)<html\b') { throw "Wrong document $key" }
        $stream = [IO.File]::Open($file,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write)
        try {
            $response.RawContentStream.Position = 0
            $response.RawContentStream.CopyTo($stream)
        } finally { $stream.Dispose() }
        Start-Sleep -Seconds 1
    }
    $html = [IO.File]::ReadAllText($file,[Text.Encoding]::UTF8)
    $previous = @([regex]::Matches($html, 'href="[^"]*(?:products-euro-indicators/w/|product\?code=)(3-\d{8}-[a-z]+)"') |
        ForEach-Object { $_.Groups[1].Value } | Where-Object { $_ -ne $key } | Sort-Object -Unique)
    Write-Output ("{0:D2} {1} {2} {3}" -f $i, $key, $html.Length, $previous.Count)
    if ($i -eq 6) {
        if ($key -ne '3-01032024-bp' -or $previous.Count -ne 0 -or
            $html -notmatch '/3-01022024-BP-EN\.pdf/') {throw 'Check the last HTML release'}
        break
    }
    if ($previous.Count -ne 1) {throw "No unique earlier HTML for $key"}
    $key = $previous[0]
}
