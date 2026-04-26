
param([string]$File)
Add-Type -AssemblyName presentationCore
$player = [System.Windows.Media.MediaPlayer]::new()
$player.Open([System.Uri]::new($File))
Start-Sleep -Milliseconds 300
$player.Play()
Start-Sleep -Seconds 2
$player.Close()
[Console]::Out.Close()
