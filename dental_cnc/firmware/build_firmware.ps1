<#
  Dental 5X - grblHAL firmware otomatik derleme ve yukleme (Windows PowerShell 5.1+)

  Adimlar:
    1. Python yoksa winget ile kurar
    2. PlatformIO'yu pip ile kurar/gunceller
    3. (git gerekmez)
    4. grblHAL STM32H7xx kaynagini alt modulleriyle zip olarak _build\STM32H7xx klasorune indirir
    5. Kart haritasini boards\my_machine_map.h olarak kopyalar
    6. platformio.ini'ye platformio_dental.ini'deki [env:nucleo_h743zi2_dental] ortamini ekler
    7. pio run ile derler
    8. firmware.bin'i NUCLEO surucusune (NOD_H743ZI) kopyalar

  Parametreler:
    -NoFlash   : sadece derle, karta kopyalama
    -Clean     : _build klasorunu silip bastan klonla
    -Branch x  : grblHAL deposunun commit/dal/etiketi (varsayilan: dogrulanmis a6077e2)
    -Latest    : en son kaynakla derle (makinede yeniden dogrulama gerekir)

  Ortam ve kart haritasi bulutta ayni kaynak kodla derlenerek dogrulandi.
  Hata olursa build_log.txt'yi gonderin.
#>
param(
  [switch]$NoFlash,
  [switch]$Clean,
  [string]$Branch = "a6077e2",   # dogrulanmis kaynak (prebuilt bin bununla derlendi)
  [switch]$Latest                # en son kaynakla derle (dogrulanmamis)
)

$ErrorActionPreference = "Stop"
$Here    = Split-Path -Parent $MyInvocation.MyCommand.Path
$Log     = Join-Path $Here "build_log.txt"
$BuildDir= Join-Path $Here "_build"
$Repo    = Join-Path $BuildDir "STM32H7xx"
$OutDir  = Join-Path $Here "out"
$EnvName = "nucleo_h743zi2_dental"
$RepoUrl = "https://github.com/dresco/STM32H7xx"

try { Stop-Transcript | Out-Null } catch {}
Start-Transcript -Path $Log -Force | Out-Null

function Step($msg) { Write-Host ""; Write-Host "==> $msg" -ForegroundColor Cyan }
function Fail($msg) { Write-Host "HATA: $msg" -ForegroundColor Red; Stop-Transcript | Out-Null; exit 1 }

function Refresh-Path {
  $m = [Environment]::GetEnvironmentVariable("Path", "Machine")
  $u = [Environment]::GetEnvironmentVariable("Path", "User")
  $env:Path = "$m;$u"
}

function Have-Winget { return [bool](Get-Command winget -ErrorAction SilentlyContinue) }

function Winget-Install($id) {
  if (-not (Have-Winget)) { return $false }
  Write-Host "winget install $id"
  & winget install -e --id $id --silent --accept-package-agreements --accept-source-agreements | Out-Host
  Refresh-Path
  return $true
}

# ------------------------------------------------------------------ Python
function Find-Python {
  foreach ($c in @("py", "python", "python3")) {
    $cmd = Get-Command $c -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -notmatch "WindowsApps") {
      try {
        $args0 = @(); if ($c -eq "py") { $args0 = @("-3") }
        $v = & $cmd.Source @args0 -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
        if ($LASTEXITCODE -eq 0 -and $v) {
          $parts = $v.Trim().Split(".")
          if ([int]$parts[0] -ge 3 -and [int]$parts[1] -ge 8) {
            return @{ Exe = $cmd.Source; Args = $args0; Ver = $v.Trim() }
          }
        }
      } catch {}
    }
  }
  return $null
}

Step "Python kontrol ediliyor"
$py = Find-Python
if (-not $py) {
  Write-Host "Python bulunamadi, kuruluyor..."
  if (-not (Winget-Install "Python.Python.3.12")) {
    Fail "Python yok ve winget bulunamadi. https://www.python.org/downloads/ adresinden Python 3.12 kurun ('Add to PATH' isaretli) ve tekrar calistirin."
  }
  $py = Find-Python
  if (-not $py) {
    $cand = Get-ChildItem "$env:LOCALAPPDATA\Programs\Python" -Filter python.exe -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cand) { $py = @{ Exe = $cand.FullName; Args = @(); Ver = "?" } }
  }
  if (-not $py) { Fail "Python kuruldu ama bulunamadi. Bilgisayari yeniden baslatip tekrar deneyin." }
}
Write-Host "Python: $($py.Exe) $($py.Ver)"

function Py { & $py.Exe @($py.Args + $args) }

# ------------------------------------------------------------------ PlatformIO
Step "PlatformIO kuruluyor / guncelleniyor"
Py -m pip install --user --upgrade --disable-pip-version-check platformio | Out-Host
if ($LASTEXITCODE -ne 0) { Fail "pip install platformio basarisiz" }
Py -m platformio --version | Out-Host
if ($LASTEXITCODE -ne 0) { Fail "PlatformIO calismiyor" }

# ------------------------------------------------------------------ Kaynak kod
# git yerine GitHub zip arsivleri kullanilir: oturum acma / tarayici penceresi
# istemez. Alt moduller .gitmodules + GitHub API (sabitlenmis commit) ile alinir.
Step "grblHAL STM32H7xx kaynak kodu indiriliyor (zip)"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$ProgressPreference = "SilentlyContinue"
$Hdr = @{ "User-Agent" = "dentalmill-build" }
function Http-Get($url) { return Invoke-RestMethod -UseBasicParsing -Headers $Hdr $url }

function Fetch-Repo($owner, $name, $ref, $dest, $depth) {
  Write-Host "  $owner/$name @ $($ref.Substring(0, [Math]::Min(10, $ref.Length)))"
  $zip = Join-Path $BuildDir ("dl_" + $name + ".zip")
  Invoke-WebRequest -UseBasicParsing -Headers $Hdr "https://codeload.github.com/$owner/$name/zip/$ref" -OutFile $zip
  $tmp = Join-Path $BuildDir ("x_" + [guid]::NewGuid().ToString("N").Substring(0, 8))
  Expand-Archive -Force $zip $tmp
  $root = Get-ChildItem $tmp -Directory | Select-Object -First 1
  if (Test-Path $dest) { Remove-Item -Recurse -Force $dest }
  New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null
  Move-Item $root.FullName $dest
  Remove-Item -Recurse -Force $tmp, $zip
  $gm = Join-Path $dest ".gitmodules"
  if (-not (Test-Path $gm) -or $depth -gt 3) { return }
  $mods = @(); $cur = $null
  foreach ($l in Get-Content $gm) {
    if ($l -match '^\s*\[submodule') { if ($cur) { $mods += $cur }; $cur = @{} }
    elseif ($cur -and $l -match '^\s*(path|url)\s*=\s*(.+?)\s*$') { $cur[$Matches[1]] = $Matches[2] }
  }
  if ($cur) { $mods += $cur }
  if ($mods.Count -eq 0) { return }
  $tree = Http-Get "https://api.github.com/repos/$owner/$name/git/trees/$ref`?recursive=1"
  foreach ($m in $mods) {
    $e = $tree.tree | Where-Object { $_.type -eq "commit" -and $_.path -eq $m["path"] } | Select-Object -First 1
    if (-not $e) { Write-Host "  uyari: $($m["path"]) alt modulu icin commit bulunamadi, atlandi"; continue }
    $u = $m["url"] -replace '\.git$', '' -replace '/$', ''
    if ($u -match 'github\.com[:/]([^/]+)/([^/]+)$') { $so = $Matches[1]; $sn = $Matches[2] }
    elseif ($u -match '^\.\./\.\./([^/]+)/([^/]+)$') { $so = $Matches[1]; $sn = $Matches[2] }
    elseif ($u -match '^\.\./([^/]+)$') { $so = $owner; $sn = $Matches[1] }
    else { Fail "desteklenmeyen alt modul adresi: $($m["url"])" }
    Fetch-Repo $so $sn $e.sha (Join-Path $dest ($m["path"] -replace '/', '\')) ($depth + 1)
  }
}

New-Item -ItemType Directory -Force -Path $BuildDir | Out-Null
# grblHAL'in STM32H7 surucusu dresco/STM32H7xx deposundadir (grblHAL/STM32H7xx yok).
$SrcOwner = $null; $commit = $null; $lastErr = ""
foreach ($cand in @("dresco", "grblHAL")) {
  try {
    $ref = $Branch
    if ($Latest) { $ref = "" }
    if (-not $ref) { $ref = (Http-Get "https://api.github.com/repos/$cand/STM32H7xx").default_branch }
    $commit = (Http-Get "https://api.github.com/repos/$cand/STM32H7xx/commits/$ref").sha
    $SrcOwner = $cand
    break
  } catch { $lastErr = "$cand/STM32H7xx: $_" }
}
if (-not $SrcOwner) { Fail "grblHAL STM32H7xx kaynagi bulunamadi ($lastErr)" }
Write-Host "Kaynak: github.com/$SrcOwner/STM32H7xx"
$marker = Join-Path $Repo ".dentalmill_commit"
if ($Clean -or -not (Test-Path $marker) -or (Get-Content -Raw $marker).Trim() -ne $commit) {
  try { Fetch-Repo $SrcOwner "STM32H7xx" $commit $Repo 0 }
  catch { Fail "kaynak kod indirilemedi: $_" }
  Set-Content -Encoding ASCII $marker $commit
} else {
  Write-Host "Kaynak kod guncel, tekrar indirilmedi."
}
Write-Host "grblHAL STM32H7xx commit: $($commit.Substring(0, 10))"

# ------------------------------------------------------------------ Dosyalari yerlestir
# dresco/STM32H7xx yapisi: kart haritalari kokteki boards\ klasorunde, Inc\driver.h
# BOARD_MY_MACHINE icin boards/my_machine_map.h dosyasini zaten iceriyor.
# Ayarlar my_machine.h yerine platformio.ini bayraklariyla verilir (OVERRIDE_MY_MACHINE).
Step "Kart haritasi kopyalaniyor"
$boards = Join-Path $Repo "boards"
if (-not (Test-Path $boards)) { $boards = Join-Path $Repo "Inc\boards" }
if (-not (Test-Path $boards)) { Fail "boards klasoru bulunamadi - depo yapisi degismis olabilir" }
Copy-Item -Force (Join-Path $Here "boards\nucleo_h743zi2_dental_map.h") (Join-Path $boards "my_machine_map.h")
$drv = Join-Path $Repo "Inc\driver.h"
if (-not ((Get-Content -Raw $drv) -match "my_machine_map\.h")) { Fail "Inc\driver.h BOARD_MY_MACHINE desteklemiyor" }
Write-Host "boards\my_machine_map.h hazir"

# ------------------------------------------------------------------ platformio.ini
Step "PlatformIO ortami ekleniyor: $EnvName"
$ini = Join-Path $Repo "platformio.ini"
$text = Get-Content -Raw $ini
$begin = "; >>> DENTAL5X"
$end = "; <<< DENTAL5X"
$text = [regex]::Replace($text, "(?s)\r?\n?" + [regex]::Escape($begin) + ".*?" + [regex]::Escape($end) + "\r?\n?", "`r`n")
$envText = ((Get-Content (Join-Path $Here "platformio_dental.ini")) | Where-Object { $_ -notmatch "^\s*;" }) -join "`r`n"
$text = $text.TrimEnd() + "`r`n`r`n$begin`r`n$($envText.Trim())`r`n$end`r`n"
Set-Content -NoNewline -Encoding ASCII $ini $text
Write-Host "[env:$EnvName] eklendi"

# ------------------------------------------------------------------ Derleme
Step "Derleniyor (pio run -e $EnvName)"
Push-Location $Repo
Py -m platformio run -e $EnvName | Out-Host
$rc = $LASTEXITCODE
Pop-Location
if ($rc -ne 0) { Fail "Derleme basarisiz. build_log.txt dosyasinin son kismini gonderin." }

$bin = Join-Path $Repo ".pio\build\$EnvName\firmware.bin"
if (-not (Test-Path $bin)) { Fail "firmware.bin bulunamadi: $bin" }
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$stamp = Get-Date -Format "yyyyMMdd_HHmm"
$outBin = Join-Path $OutDir "dental5x_grblhal_$stamp.bin"
Copy-Item -Force $bin $outBin
Copy-Item -Force $bin (Join-Path $OutDir "dental5x_grblhal_latest.bin")
Write-Host "Firmware: $outBin ($([math]::Round((Get-Item $bin).Length/1KB)) KB)"

# ------------------------------------------------------------------ Yukleme
if ($NoFlash) { Write-Host "-NoFlash verildi, karta yuklenmedi."; Stop-Transcript | Out-Null; exit 0 }

Step "NUCLEO surucusu araniyor"
function Find-Nucleo {
  $drives = Get-CimInstance Win32_LogicalDisk -ErrorAction SilentlyContinue | Where-Object { $_.DriveType -eq 2 -or $_.DriveType -eq 3 }
  foreach ($d in $drives) {
    $root = $d.DeviceID + "\"
    if ($d.VolumeName -like "NOD_H743*") { return $root }
    $det = Join-Path $root "DETAILS.TXT"
    if ((Test-Path $det) -and ((Get-Content -Raw $det -ErrorAction SilentlyContinue) -match "(?i)NUCLEO|H743")) { return $root }
  }
  return $null
}
$drive = Find-Nucleo
if (-not $drive) {
  Write-Host "NUCLEO surucusu bulunamadi. Karti ST-LINK USB'sinden (CN1) baglayin; 60 sn bekleniyor..."
  for ($i = 0; $i -lt 30 -and -not $drive; $i++) { Start-Sleep 2; $drive = Find-Nucleo }
}
if (-not $drive) {
  Write-Host "Kart bulunamadi. Firmware derlendi: $outBin" -ForegroundColor Yellow
  Write-Host "Elle yuklemek icin bu .bin dosyasini NOD_H743ZI surucusune surukleyip birakin."
  Stop-Transcript | Out-Null
  exit 2
}
Write-Host "Kart bulundu: $drive - firmware kopyalaniyor..."
Copy-Item -Force $bin (Join-Path $drive "dental5x.bin")
Start-Sleep 8
$fail = Join-Path $drive "FAIL.TXT"
if (Test-Path $fail) {
  Write-Host (Get-Content -Raw $fail)
  Fail "ST-LINK yukleme hatasi bildirdi (FAIL.TXT)"
}
Write-Host ""
Write-Host "YUKLEME TAMAM. Kartin USB/Ethernet kablosunu takip DentalMill ile baglanin." -ForegroundColor Green
Write-Host "Ilk kurulumda grbl_settings_dental.txt ayarlarini gonderin (README.md)."
Stop-Transcript | Out-Null
exit 0
