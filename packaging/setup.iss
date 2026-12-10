#define MyAppVersion "1.0.0"
[Setup]
AppId={{B97CBAB9-405C-4AD0-AD69-B99EF77C195C}
AppName=Vibe 2MC
AppVersion={#MyAppVersion}
AppPublisher=Vibe 2MC
DefaultDirName={localappdata}\Programs\Vibe2MC
DefaultGroupName=Vibe 2MC
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\release
OutputBaseFilename=Vibe2MC-1.0.0-Setup-x64
SetupIconFile=..\icons\app.ico
UninstallDisplayIcon={app}\Vibe2MC.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
DisableProgramGroupPage=yes
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked
[Files]
Source: "..\dist\Vibe2MC\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{autoprograms}\Vibe 2MC"; Filename: "{app}\Vibe2MC.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\Vibe 2MC"; Filename: "{app}\Vibe2MC.exe"; WorkingDir: "{app}"; Tasks: desktopicon
[Run]
Filename: "{app}\Vibe2MC.exe"; Description: "{cm:LaunchProgram,Vibe 2MC}"; Flags: nowait postinstall skipifsilent
[Code]
// Remove only an autostart entry that points to this installation.
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var Value: String;
begin
  if CurUninstallStep = usUninstall then
    if RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Vibe2MC', Value) then
      if Pos(Lowercase(ExpandConstant('{app}\Vibe2MC.exe')), Lowercase(Value)) > 0 then
        RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Vibe2MC');
end;
