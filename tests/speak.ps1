$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Speech
$s=New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.SelectVoice("Microsoft Zira Desktop")
$s.Rate=0
$dest=New-Item -ItemType Directory -Force -Path .local/audio
foreach($line in (Get-Content -Encoding UTF8 tests/narration.txt)){
 if(-not $line){continue}
 $id,$chapter,$script=$line.Split('|')
 $s.SetOutputToWaveFile((Join-Path $dest.FullName ($id+'.wav')))
 $s.Speak($script)
 $s.SetOutputToNull()
}
$s.Dispose()
Get-ChildItem .local/audio | Select-Object Name,Length
