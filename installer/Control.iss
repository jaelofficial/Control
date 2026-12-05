#define MyAppName "Control"
#define MyAppVersion "0.1.0"
#define MyAppPublisher "Control"
#define MyAppExeName "Control.exe"

[Setup]
AppId={{B9D90F3E-3A3C-4CF1-91D8-5C7F5A9C24C1}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\Control
DefaultGroupName=Control
OutputDir=..\installer-output
OutputBaseFilename=Control-Setup
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=lowest
WizardStyle=modern
UninstallDisplayIcon={app}\{#MyAppExeName}

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "..\dist\Control\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Control"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\Control"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
; Start Control automatically for this Windows user after sign-in.
; The app remains a normal desktop process so screen capture works in the signed-in session.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Control"; ValueData: """{app}\{#MyAppExeName}"" --background"; Flags: uninsdeletevalue

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch Control"; Flags: postinstall nowait skipifsilent
