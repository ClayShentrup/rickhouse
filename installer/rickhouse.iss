; Inno Setup script for the Windows installer (built by CI)
#define AppVer GetEnv("RICKHOUSE_VERSION")
[Setup]
AppName=Rickhouse
AppVersion={#AppVer}
AppPublisher=Rickhouse
AppPublisherURL=https://github.com/ClayShentrup/rickhouse
DefaultDirName={autopf}\Rickhouse
DefaultGroupName=Rickhouse
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=Rickhouse-Setup
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible
WizardStyle=modern
LicenseFile=..\LICENSE
UninstallDisplayName=Rickhouse

[Files]
Source: "..\build\Rickhouse_artefacts\Release\VST3\Rickhouse.vst3\*"; DestDir: "{commoncf64}\VST3\Rickhouse.vst3"; Flags: recursesubdirs ignoreversion
Source: "..\build\Rickhouse_artefacts\Release\CLAP\Rickhouse.clap"; DestDir: "{commoncf64}\CLAP"; Flags: ignoreversion
Source: "..\build\Rickhouse_artefacts\Release\Standalone\Rickhouse.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Rickhouse"; Filename: "{app}\Rickhouse.exe"
