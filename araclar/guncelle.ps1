# GitHub'dan en son sürümü indirir ve sadece değişen dosyaları günceller.
# Çıkış kodu: 0 = tamam / güncelleme yok, 2 = .bat dosyaları değişti (yeniden başlat)
# Kişisel ayarlar robot_arm_sim\ayarlarim.py içinde tutulur ve asla ezilmez.
# Depoda başka projeler de (HTML dosyaları gibi) olduğu için SADECE aşağıdaki
# robot kol dosyaları kopyalanır.

$url  = 'https://github.com/taylantanriverdi/a-/archive/refs/heads/claude/ps4-robot-arm-sim-y550vr.zip'
$root = Split-Path -Parent $PSScriptRoot
$tmp  = Join-Path $env:TEMP ('robotkol_' + [guid]::NewGuid().ToString('N'))
$batChanged = $false
$projectFolders = @('robot_arm_sim', 'araclar', '3d_parcalar')
$projectFiles   = @('BASLAT.bat', 'GUNCELLE.bat', 'KUMANDA_TEST.bat', 'TUS_ATA.bat',
                    'README.md', 'requirements.txt')

try {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

    Invoke-WebRequest -Uri $url -OutFile "$tmp.zip" -UseBasicParsing
    Expand-Archive -Path "$tmp.zip" -DestinationPath $tmp -Force
    $src = (Get-ChildItem $tmp -Directory | Select-Object -First 1).FullName

    $changed = 0
    foreach ($file in Get-ChildItem $src -Recurse -File) {
        $rel = $file.FullName.Substring($src.Length + 1)
        if ($rel -like '*__pycache__*') { continue }
        $top = $rel.Split('\')[0]
        if (-not (($projectFolders -contains $top) -or ($projectFiles -contains $rel))) { continue }
        $dst = Join-Path $root $rel
        $same = (Test-Path $dst) -and ((Get-FileHash $dst).Hash -eq (Get-FileHash $file.FullName).Hash)
        if (-not $same) {
            New-Item -ItemType Directory -Force -Path (Split-Path $dst) | Out-Null
            Copy-Item $file.FullName $dst -Force
            Write-Host "  guncellendi: $rel"
            $changed++
            if ($rel -like '*.bat') { $batChanged = $true }
        }
    }
    # Artık kullanılmayan eski dosyaları sil (kişisel ayarlar ve önbellek hariç)
    foreach ($folder in $projectFolders) {
        $localDir = Join-Path $root $folder
        if (-not (Test-Path $localDir)) { continue }
        foreach ($old in Get-ChildItem $localDir -Recurse -File) {
            $rel = $old.FullName.Substring($root.Length).TrimStart('\')
            if ($old.Name -eq 'ayarlarim.py' -or $rel -like '*__pycache__*') { continue }
            if (-not (Test-Path (Join-Path $src $rel))) {
                Remove-Item $old.FullName -Force
                Write-Host "  silindi (eski): $rel"
                $changed++
            }
        }
    }
    if ($changed -eq 0) { Write-Host '  En son surum zaten yuklu.' }
    else { Write-Host "  $changed dosya guncellendi." }
}
catch {
    Write-Host "  Guncelleme atlandi (internet yok olabilir): $($_.Exception.Message)"
}
finally {
    Remove-Item "$tmp.zip", $tmp -Recurse -Force -ErrorAction SilentlyContinue
}

if ($batChanged) { exit 2 }
exit 0
