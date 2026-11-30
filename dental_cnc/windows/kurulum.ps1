# DentalMill otomatik kurulum (Windows 10/11)
# - Python yoksa kurar (winget, olmazsa python.org sessiz kurulum)
# - Dosyalari Masaustu\nucleo klasorune kopyalar
# - Sanal ortam (.venv) olusturup gereken paketleri yukler
# - Masaustune "DentalMill" kisayolu olusturur
param(
    [string]$Hedef = ""
)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

function Yaz($m, $renk = "Gray") { Write-Host $m -ForegroundColor $renk; Add-Content -Path $script:Log -Value ("[{0}] {1}" -f (Get-Date -Format "HH:mm:ss"), $m) }

# ---------------------------------------------------------------- hedef klasor
if (-not $Hedef) {
    $desk = [Environment]::GetFolderPath("Desktop")   # OneDrive masaustu dahil
    $Hedef = Join-Path $desk "nucleo"
}
$Kaynak = Split-Path -Parent $PSScriptRoot           # ...\dental_cnc
New-Item -ItemType Directory -Force -Path $Hedef | Out-Null
$script:Log = Join-Path $Hedef "kurulum_log.txt"
Yaz "=== TMOT kurulumu basladi ===" "Cyan"
Yaz "Kaynak: $Kaynak"
Yaz "Hedef : $Hedef"

# ---------------------------------------------------------------- dosyalari kopyala
if ((Resolve-Path $Kaynak).Path -ne (Resolve-Path $Hedef).Path) {
    Yaz "Dosyalar kopyalaniyor..."
    $haric = @(".venv", "__pycache__", ".pytest_cache", "_build")
    Get-ChildItem -Path $Kaynak -Force | Where-Object { $haric -notcontains $_.Name } | ForEach-Object {
        $dst = Join-Path $Hedef $_.Name
        if ($_.Name -eq "machine.json" -and (Test-Path $dst)) {
            Yaz "  machine.json zaten var, korunuyor (kalibrasyonunuz silinmez)" "Yellow"
            Copy-Item $_.FullName (Join-Path $Hedef "machine.yeni.json") -Force
            return
        }
        if ($_.PSIsContainer) {
            # Copy-Item mevcut klasorun ICINE kopyalar (nucleo\dentalcnc\dentalcnc).
            # robocopy klasorleri dogru birlestirir.
            & robocopy $_.FullName $dst /E /XD __pycache__ .pytest_cache /NFL /NDL /NJH /NJS /NP | Out-Null
            if ($LASTEXITCODE -ge 8) { Yaz "HATA: $($_.Name) kopyalanamadi (robocopy $LASTEXITCODE)" "Red"; exit 1 }
            $global:LASTEXITCODE = 0
        } else {
            Copy-Item -Path $_.FullName -Destination $dst -Force
        }
    }
    # Eski surumlerin biraktigi ic ice kopyalari temizle
    foreach ($d in @("dentalcnc", "tests", "docs", "firmware", "windows")) {
        $ic = Join-Path (Join-Path $Hedef $d) $d
        if (Test-Path $ic) { Remove-Item -Recurse -Force $ic; Yaz "  eski ic ice klasor silindi: $ic" "Yellow" }
    }
    Get-ChildItem -Path $Hedef -Recurse -Directory -Filter __pycache__ -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -notlike "*\.venv\*" } | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
}

# ---------------------------------------------------------------- python
function Py-Calistir([string]$cmd, [string[]]$argv) {
    $parts = @($cmd.Split(" "))
    $exe = $parts[0]
    $pre = @()
    if ($parts.Length -gt 1) { $pre = $parts[1..($parts.Length - 1)] }
    & $exe @pre @argv
}

function Python-Bul {
    foreach ($c in @("py -3.12", "py -3.11", "py -3", "python")) {
        try {
            $v = Py-Calistir $c @("-c", "import sys;print('%d.%d'%sys.version_info[:2])") 2>$null
            if ($LASTEXITCODE -eq 0 -and $v -match "^3\.(1[0-9])$") { return $c }
        } catch {}
    }
    return $null
}

$py = Python-Bul
if (-not $py) {
    Yaz "Python bulunamadi, kuruluyor..." "Yellow"
    $ok = $false
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        try {
            winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements | Out-Null
            $ok = $true
        } catch { Yaz "winget basarisiz: $_" "Yellow" }
    }
    if (-not $ok) {
        $exe = Join-Path $env:TEMP "python-3.12.8-amd64.exe"
        Yaz "python.org'dan indiriliyor..."
        Invoke-WebRequest "https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe" -OutFile $exe
        Start-Process $exe -ArgumentList "/quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1" -Wait
    }
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "User") + ";" + [Environment]::GetEnvironmentVariable("Path", "Machine")
    $py = Python-Bul
    if (-not $py) { Yaz "HATA: Python kurulamadi. Bilgisayari yeniden baslatip KURULUM.bat'i tekrar calistirin." "Red"; exit 1 }
}
Yaz "Python: $py" "Green"

# ---------------------------------------------------------------- sanal ortam + paketler
$venv = Join-Path $Hedef ".venv"
$vpy = Join-Path $venv "Scripts\python.exe"
if (-not (Test-Path $vpy)) {
    Yaz "Sanal ortam olusturuluyor..."
    Py-Calistir $py @("-m", "venv", $venv)
}
Yaz "Paketler yukleniyor (PySide6, pyqtgraph, pyserial...). Bu birkac dakika surebilir."
& $vpy -m pip install --upgrade pip --quiet 2>&1 | Out-Null
& $vpy -m pip install -r (Join-Path $Hedef "requirements.txt") --quiet
if ($LASTEXITCODE -ne 0) { Yaz "HATA: paket kurulumu basarisiz (internet baglantisini kontrol edin)" "Red"; exit 1 }

# ---------------------------------------------------------------- kendi kendini dogrula
Yaz "Yazilim dogrulaniyor..."
Push-Location $Hedef
& $vpy -c "import dentalcnc.gui, PySide6, serial, pyqtgraph; print('ok')" | Out-Null
$importOk = ($LASTEXITCODE -eq 0)
Pop-Location
if (-not $importOk) { Yaz "UYARI: arayuz modulleri yuklenemedi, kurulum_log.txt dosyasini gonderin" "Red" }
else { Yaz "Dogrulama tamam" "Green" }

# ---------------------------------------------------------------- kisayol
$bat = Join-Path $Hedef "windows\DentalMill.bat"
$desk = [Environment]::GetFolderPath("Desktop")
$eski = Join-Path $desk "DentalMill.lnk"
if (Test-Path $eski) { Remove-Item $eski -Force -ErrorAction SilentlyContinue }   # eski ad
$lnk = Join-Path $desk "TMOT.lnk"
$sh = New-Object -ComObject WScript.Shell
$s = $sh.CreateShortcut($lnk)
$s.TargetPath = $bat
$s.WorkingDirectory = $Hedef
$ico = Join-Path $Hedef "dentalcnc\gui\icon.ico"
if (Test-Path $ico) { $s.IconLocation = $ico }
$s.Description = "TMOT - 5 Eksen Dental Freze"
$s.Save()
Yaz "Masaustune 'TMOT' kisayolu olusturuldu" "Green"
Yaz "=== Kurulum tamamlandi ===" "Cyan"
