#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif

[Setup]
AppId={{8F2A91D0-4E3B-4B9A-9D5E-2B7F9E1A30C4}
AppName=ROSY
AppVersion={#MyAppVersion}
AppPublisher=ROSY AI
DefaultDirName={localappdata}\Programs\ROSY
DefaultGroupName=ROSY
AllowNoIcons=yes
PrivilegesRequired=lowest
OutputDir=..\dist_installer
OutputBaseFilename=ROSY_Setup
SetupIconFile=..\assets\rosy_icon.ico
UninstallDisplayIcon={app}\ROSY.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\ROSY\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\ROSY"; Filename: "{app}\ROSY.exe"; IconFilename: "{app}\assets\rosy_icon.ico"
Name: "{group}\{cm:UninstallProgram,ROSY}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\ROSY"; Filename: "{app}\ROSY.exe"; IconFilename: "{app}\assets\rosy_icon.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\ROSY.exe"; Description: "{cm:LaunchProgram,ROSY}"; Flags: nowait postinstall skipifsilent
