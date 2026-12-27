# MIT License - Copyright (c) 2026 Antonio Romeo

<#
The shortcuts of the distribution, run by "Create shortcuts.cmd" and "Remove shortcuts.cmd" in the folder above (this
script is in its _internal folder, myMeddPiccDoctor.spec). Same method as myCalibreTools.
  -Action Create   unblocks the files of the folder (Windows marks the files of a zip downloaded from the internet),
                   then makes the shortcut to the window in the Start menu;
                   -Desktop Ask (asks), Yes or No: also on the desktop
  -Action Remove   deletes those shortcuts
The shortcuts point to this folder: after moving it, create them again.
#>
param(
    [ValidateSet("Create", "Remove")] [string]$Action = "Create",
    [ValidateSet("Ask", "Yes", "No")] [string]$Desktop = "Ask"
)
$ErrorActionPreference = "Stop"

$Folder = Split-Path -Parent $PSScriptRoot
$AppName = "myMeddPiccDoctor"
$Program = Join-Path $Folder "$AppName.exe"
$MenuLink = Join-Path ([Environment]::GetFolderPath("Programs")) "$AppName.lnk"
$DesktopLink = Join-Path ([Environment]::GetFolderPath("Desktop")) "$AppName.lnk"

function New-ProgramShortcut([string]$Path) {
    $shell = New-Object -ComObject WScript.Shell
    $link = $shell.CreateShortcut($Path)
    $link.TargetPath = $Program
    $link.WorkingDirectory = $Folder
    $link.IconLocation = "$Program,0"
    $link.Save()
    Write-Host "Created  $Path"
}

function Remove-ProgramShortcut([string]$Path) {
    if (Test-Path -LiteralPath $Path) {
        Remove-Item -LiteralPath $Path
        Write-Host "Removed  $Path"
    }
}

if ($Action -eq "Create") {
    if (-not (Test-Path -LiteralPath $Program)) {
        throw "$AppName.exe is not in $Folder : run the script from the folder unpacked from the zip"
    }
    Get-ChildItem -LiteralPath $Folder -Recurse -File | Unblock-File
    Write-Host "Unblocked the files of $Folder"
    New-ProgramShortcut $MenuLink
    $onDesktop = $Desktop
    if ($onDesktop -eq "Ask") {
        $reply = Read-Host "Also a shortcut on the desktop? [y/N]"
        if ($reply -match "^\s*(y|yes)\s*$") {
            $onDesktop = "Yes"
        } else {
            $onDesktop = "No"
        }
    }
    if ($onDesktop -eq "Yes") {
        New-ProgramShortcut $DesktopLink
    }
    Write-Host "Done: $AppName is in the Start menu."
} else {
    Remove-ProgramShortcut $MenuLink
    Remove-ProgramShortcut $DesktopLink
    Write-Host "Done. To remove the programs too, delete the folder $Folder"
}
