# Waveshare ESP32-S3-Touch-AMOLED-1.8 on COM6: backup check, flash Muse+SpykOrbe, restore.
# Usage: . .\s318-tools.ps1 ; Test-S318Port ; Build-S318Backup ; Test-S318Backup ; Write-S318Muse ; Restore-S318
$S318Port = 'COM6'
$S318Bak  = 'H:\memllm\backups\ESP32S3-16MB-COM6-20261218-164427'
$S318Full = "$S318Bak\full-16MB.bin"
$S318Out  = 'H:\memllm\.wsl-tmp\out-s318'

function Test-S318Port {
    $dev = Get-PnpDevice -PresentOnly | Where-Object { $_.FriendlyName -match "\($S318Port\)" }
    if (-not $dev -or $dev.InstanceId -notmatch 'VID_303A&PID_1001') { throw "$S318Port n'est pas l'ESP32-S3 (USB natif 303A:1001)" }
    $id = py -3.12 -m esptool --chip esp32s3 --port $S318Port flash-id 2>&1 | Out-String
    if ($id -notmatch 'ESP32-S3' -or $id -notmatch 'Detected flash size: 16MB') { throw "Puce ou taille flash inattendue" }
    'COM6 OK: ESP32-S3, 16 Mo'
}

function Build-S318Backup {
    $parts = 0..15 | ForEach-Object { "$S318Bak\part{0:D2}.bin" -f $_ }
    foreach ($p in $parts) { if (-not (Test-Path $p) -or (Get-Item $p).Length -ne 1048576) { throw "Morceau manquant: $p" } }
    $f = [IO.File]::Create($S318Full)
    foreach ($p in $parts) { $b = [IO.File]::ReadAllBytes($p); $f.Write($b, 0, $b.Length) }
    $f.Close()
    $h = (Get-FileHash $S318Full -Algorithm SHA256).Hash.ToLower()
    "$h  full-16MB.bin" | Set-Content -Encoding ascii "$S318Bak\full-16MB.sha256"
    "Image 16 Mo: $h"
}

# The chip hashes each region itself (MD5) and esptool compares with the file: no 16 MB transfer.
function Test-S318Backup {
    $r = py -3.12 -m esptool --chip esp32s3 --port $S318Port verify-flash 0x0 $S318Full 2>&1 | Out-String
    if ($r -notmatch 'verified|Verification successful|-- verify OK') { $r; throw "Sauvegarde NON conforme a la flash" }
    'Sauvegarde conforme a la flash (MD5 sur la puce)'
}

function Write-S318Muse {
    if (-not (Test-Path "$S318Bak\full-16MB.sha256")) { throw "Pas de sauvegarde verifiee" }
    $fa = Get-Content "$S318Out\flasher_args.json" -Raw | ConvertFrom-Json
    $args = @()
    foreach ($p in $fa.flash_files.PSObject.Properties) { $args += $p.Name; $args += (Join-Path $S318Out (Split-Path $p.Value -Leaf)) }
    foreach ($i in 1..($args.Count/2)) { if (-not (Test-Path $args[2*$i-1])) { throw "Fichier absent: $($args[2*$i-1])" } }
    $wfa = @($fa.write_flash_args)   # e.g. --flash_mode dio --flash_size 16MB --flash_freq 80m
    py -3.12 -m esptool --chip esp32s3 --port $S318Port --baud 460800 write-flash $wfa $args
}

function Restore-S318 {
    py -3.12 -m esptool --chip esp32s3 --port $S318Port --baud 460800 write-flash 0x0 $S318Full
}
