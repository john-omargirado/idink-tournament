#define AppName "IDink Tournament Manager"
#define AppVersion "0.1.0"
#define AppPublisher "IDink"
#define AppExeName "IDinkTournament.exe"

[Setup]
AppId={{B1A38B52-49C0-4BD5-9D53-4F077BD38680}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={localappdata}\Programs\IDinkTournament
DefaultGroupName={#AppName}
OutputDir=..\dist\installer
OutputBaseFilename=IDinkTournament-Setup-{#AppVersion}
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
Uninstallable=yes

[Files]
Source: "..\dist\IDinkTournament.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Launch {#AppName}"; Flags: postinstall nowait skipifsilent
