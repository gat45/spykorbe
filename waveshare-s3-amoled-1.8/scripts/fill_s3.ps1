# Fill the 4 missing 1 MB parts from 256K / 64K / 4K / 1K reads, smallest size only where bigger ones fail.
$s = 'E:\temp\claude\s\601345956270\scratchpad\c6'
$d = 'H:\memllm\backups\ESP32S3-16MB-COM6-20261218-164427'
function Read-Block([int]$off, [int]$len) {
    $o = "$s\r{0:X6}-{1:X}.bin" -f $off, $len
    if ((Test-Path $o) -and (Get-Item $o).Length -eq $len) { return [IO.File]::ReadAllBytes($o) }
    for ($t = 1; $t -le 3; $t++) {
        py -3.12 -m esptool --chip esp32s3 --port COM6 read-flash $off $len $o 2>&1 | Out-Null
        if ((Test-Path $o) -and (Get-Item $o).Length -eq $len) { return [IO.File]::ReadAllBytes($o) }
    }
    return $null
}
function Read-Range([int]$off, [int]$len) {
    # reuse earlier 256K / 64K results when present
    foreach ($pre in @("$s\c{0:X6}.bin" -f $off)) { if ($len -eq 0x40000 -and (Test-Path $pre) -and (Get-Item $pre).Length -eq $len) { return [IO.File]::ReadAllBytes($pre) } }
    $b = Read-Block $off $len
    if ($b) { return $b }
    $sub = @{0x40000 = 0x10000; 0x10000 = 0x1000; 0x1000 = 0x400}[$len]
    if (-not $sub) { throw ("Illisible: {0:X} ({1} o)" -f $off, $len) }
    $ms = New-Object IO.MemoryStream
    for ($x = 0; $x -lt $len; $x += $sub) { $c = Read-Range ($off + $x) $sub; $ms.Write($c, 0, $c.Length) }
    return $ms.ToArray()
}
foreach ($i in 3, 6, 7, 14) {
    $ms = New-Object IO.MemoryStream
    for ($k = 0; $k -lt 4; $k++) { $c = Read-Range ($i * 0x100000 + $k * 0x40000) 0x40000; $ms.Write($c, 0, $c.Length) }
    if ($ms.Length -ne 0x100000) { throw "part $i taille $($ms.Length)" }
    [IO.File]::WriteAllBytes(("$d\part{0:D2}.bin" -f $i), $ms.ToArray())
    "part{0:D2} OK" -f $i
}
(Get-ChildItem "$d\part*.bin").Count
