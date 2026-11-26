$ErrorActionPreference = 'Stop'
$project = Split-Path $PSScriptRoot -Parent
$source = Join-Path $project 'board/readback.txt'
$destination = Join-Path $project 'board/readback.wav'
Add-Type -AssemblyName System.Speech
$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $speaker.SetOutputToWaveFile($destination)
    $words = [System.IO.File]::ReadAllText($source)
    $words = $words.Replace([string][char]0x00B0 + 'C', ' degrees Celsius').Replace([string][char]0x00D7, ' times')
    $speaker.Speak($words)
} finally {
    $speaker.Dispose()
}
