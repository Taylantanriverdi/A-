<#
  Dental 5X - grblHAL firmware otomatik derleme ve yukleme (Windows PowerShell 5.1+)

  Adimlar:
    1. Python yoksa winget ile kurar
    2. PlatformIO'yu pip ile kurar/gunceller
    3. Git yoksa winget ile, o da olmazsa tasinabilir MinGit indirir
    4. grblHAL STM32H7xx deposunu alt modulleriyle _build\STM32H7xx klasorune klonlar
    5. Kart haritasi ve my_machine.h dosyasini kopyalar, BOARD_MY_MACHINE'i kaydeder
    6. platformio.ini'ye [env:nucleo_h743zi2_dental] ekler
    7. pio run ile derler
    8. firmware.bin'i NUCLEO surucusune (NOD_H743ZI) kopyalar

  Parametreler:
    -NoFlash   : sadece derle, karta kopyalama
    -Clean     : _build klasorunu silip bastan klonla
    -Branch x  : grblHAL deposunun dali/etiketi (varsayilan: varsayilan dal)

  Bu betik bulutta yazildi; ilk calistirmada hata olursa build_log.txt'yi gonderin.
#>
param(
  [switch]$NoFlash,
  [switch]$Clean,
  [string]$Branch = ""
)

$ErrorActionPreference = "Stop"
$Here    = Split-Path -Parent $MyInvocation.MyCommand.Path
$Log     = Join-Path $Here "build_log.txt"
$BuildDir= Join-Path $Here "_build"
$Repo    = Join-Path $BuildDir "STM32H7xx"
$OutDir  = Join-Path $Here "out"
$EnvName = "nucleo_h743zi2_dental"
$RepoUrl = "https://github.com/grblHAL/STM32H7xx.git"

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

# ------------------------------------------------------------------ Git
Step "Git kontrol ediliyor"
$git = (Get-Command git -ErrorAction SilentlyContinue).Source
if (-not $git) {
  Winget-Install "Git.Git" | Out-Null
  $git = (Get-Command git -ErrorAction SilentlyContinue).Source
  if (-not $git -and (Test-Path "$env:ProgramFiles\Git\cmd\git.exe")) { $git = "$env:ProgramFiles\Git\cmd\git.exe" }
}
if (-not $git) {
  Write-Host "winget ile Git kurulamadi, tasinabilir MinGit indiriliyor..."
  New-Item -ItemType Directory -Force -Path $BuildDir | Out-Null
  [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
  $rel = Invoke-RestMethod -UseBasicParsing "https://api.github.com/repos/git-for-windows/git/releases/latest" -Headers @{ "User-Agent" = "dental5x-build" }
  $asset = $rel.assets | Where-Object { $_.name -match "^MinGit-[\d\.]+-64-bit\.zip$" } | Select-Object -First 1
  if (-not $asset) { Fail "MinGit indirme baglantisi bulunamadi. https://git-scm.com adresinden Git kurun." }
  $zip = Join-Path $BuildDir "mingit.zip"
  Invoke-WebRequest -UseBasicParsing $asset.browser_download_url -OutFile $zip
  $mg = Join-Path $BuildDir "mingit"
  Expand-Archive -Force $zip $mg
  $git = Join-Path $mg "cmd\git.exe"
}
& $git --version | Out-Host
if ($LASTEXITCODE -ne 0) { Fail "Git calismiyor" }

# ------------------------------------------------------------------ Kaynak kod
Step "grblHAL STM32H7xx kaynak kodu aliniyor"
if ($Clean -and (Test-Path $Repo)) { Remove-Item -Recurse -Force $Repo }
New-Item -ItemType Directory -Force -Path $BuildDir | Out-Null
if (-not (Test-Path (Join-Path $Repo ".git"))) {
  $cloneArgs = @("clone", "--recurse-submodules", "--depth", "1", "--shallow-submodules")
  if ($Branch) { $cloneArgs += @("--branch", $Branch) }
  $cloneArgs += @($RepoUrl, $Repo)
  & $git @cloneArgs | Out-Host
  if ($LASTEXITCODE -ne 0) { Fail "git clone basarisiz (internet baglantisini kontrol edin)" }
} else {
  # Yerel degisiklikler (bizim kopyaladigimiz dosyalar) geri alinip guncellenir
  & $git -C $Repo checkout -- . 2>$null | Out-Host
  & $git -C $Repo pull --ff-only | Out-Host
  & $git -C $Repo submodule update --init --recursive --depth 1 | Out-Host
}
$commit = (& $git -C $Repo rev-parse --short HEAD).Trim()
Write-Host "grblHAL STM32H7xx commit: $commit"

# ------------------------------------------------------------------ Dosyalari yerlestir
Step "Kart haritasi ve my_machine.h kopyalaniyor"
$inc = Join-Path $Repo "Inc"
$boards = Join-Path $inc "boards"
if (-not (Test-Path $boards)) { Fail "Inc\boards klasoru yok - depo yapisi degismis olabilir" }
$map = Join-Path $Here "boards\nucleo_h743zi2_dental_map.h"
Copy-Item -Force $map (Join-Path $boards "nucleo_h743zi2_dental_map.h")
Copy-Item -Force $map (Join-Path $boards "my_machine_map.h")

$mm = Join-Path $inc "my_machine.h"
if ((Test-Path $mm) -and -not (Test-Path "$mm.orig")) { Copy-Item $mm "$mm.orig" }
Copy-Item -Force (Join-Path $Here "my_machine.h") $mm

# BOARD_MY_MACHINE kayitli mi? (cogu surumde driver.h icinde vardir)
$hdrs = @("driver.h", "boards.h") | ForEach-Object { Join-Path $inc $_ } | Where-Object { Test-Path $_ }
$registered = $false
foreach ($h in $hdrs) {
  if ((Get-Content -Raw $h) -match "my_machine_map\.h") { $registered = $true; Write-Host "BOARD_MY_MACHINE zaten kayitli: $h" }
}
if (-not $registered) {
  $target = $hdrs | Where-Object { (Get-Content -Raw $_) -match "#if\s+defined\(BOARD_" } | Select-Object -First 1
  if (-not $target) { Fail "Kart secim blogu (#if defined(BOARD_...)) bulunamadi" }
  $txt = Get-Content -Raw $target
  $rx = [regex]"#if\s+defined\(BOARD_"
  $txt = $rx.Replace($txt, "#if defined(BOARD_MY_MACHINE) // DENTAL5X`r`n  #include `"boards/my_machine_map.h`"`r`n#elif defined(BOARD_", 1)
  Set-Content -NoNewline -Encoding ASCII $target $txt
  Write-Host "BOARD_MY_MACHINE eklendi: $target"
}

# ------------------------------------------------------------------ platformio.ini
Step "PlatformIO ortami ekleniyor: $EnvName"
$ini = Join-Path $Repo "platformio.ini"
$text = Get-Content -Raw $ini
$begin = "; >>> DENTAL5X"
$end = "; <<< DENTAL5X"
$text = [regex]::Replace($text, "(?s)\r?\n?" + [regex]::Escape($begin) + ".*?" + [regex]::Escape($end) + "\r?\n?", "`r`n")

# Bolumlere ayir
$sections = [ordered]@{}
$cur = $null
foreach ($line in ($text -split "`r?`n")) {
  if ($line -match "^\[(.+)\]\s*$") { $cur = $Matches[1]; $sections[$cur] = New-Object System.Collections.Generic.List[string]; continue }
  if ($cur) { $sections[$cur].Add($line) }
}
function Body($name) { return ($sections[$name] -join "`n") }
$envs = $sections.Keys | Where-Object { $_ -like "env:*" }
$h743 = $envs | Where-Object { (Body $_) -match "board\s*=\s*nucleo_h743zi" }
$withEth = $h743 | Where-Object { (Body $_) -match "(?i)eth|lwip|network" }
$src = $null
if ($withEth) { $src = @($withEth)[0] } elseif ($h743) { $src = @($h743)[0] }
if (-not $src) {
  $any743 = $envs | Where-Object { (Body $_) -match "(?i)h743" -and (Body $_) -match "(?i)eth|lwip|network" }
  if ($any743) { $src = @($any743)[0] }
}

if ($src) {
  Write-Host "Sablon ortam: [$src]"
  $lines = foreach ($l in $sections[$src]) {
    if ($l -match "^\s*-D\s*BOARD_") { continue }          # baska kart secimi
    if ($l -match "^\s*-D\s*N_AXIS") { continue }
    if ($l -match "^\s*board\s*=") { "board = nucleo_h743zi"; continue }
    $l
  }
  $envText = "[env:$EnvName]`r`n" + (($lines | Where-Object { $_ -ne $null }) -join "`r`n").TrimEnd()
} else {
  Write-Host "Uygun sablon ortam bulunamadi, platformio_dental.ini kullaniliyor"
  $envText = (Get-Content -Raw (Join-Path $Here "platformio_dental.ini")) -replace "(?m)^;.*$", ""
}
$text = $text.TrimEnd() + "`r`n`r`n$begin`r`n$envText`r`n$end`r`n"
Set-Content -NoNewline -Encoding ASCII $ini $text
Write-Host $envText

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
