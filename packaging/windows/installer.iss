#ifndef AppVersion
  #define AppVersion "0.7.0"
#endif
[Setup]
AppId={{9ED2AF74-92CB-4624-B599-4E0742CA3ED6}
AppName=AT5 Map Builder
AppVersion={#AppVersion}
AppPublisher=AT5 Map Builder OSS
DefaultDirName={localappdata}\Programs\AT5MapBuilder
DefaultGroupName=AT5 Map Builder
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=dist
OutputBaseFilename=AT5MapBuilder-{#AppVersion}-Windows-x64-Setup
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
SetupIconFile=stage\app\at5-app-icon.ico
UninstallDisplayIcon={app}\app\at5-app-icon.ico
UninstallDisplayName=AT5 Map Builder
DisableProgramGroupPage=yes
LicenseFile=stage\app\LICENSE
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "japanese"; MessagesFile: "compiler:Languages\Japanese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "stage\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\AT5 Map Builder"; Filename: "{cmd}"; Parameters: "/c """"{app}\Launch_AT5.bat"""""; WorkingDir: "{app}"; IconFilename: "{app}\app\at5-app-icon.ico"
Name: "{autodesktop}\AT5 Map Builder"; Filename: "{cmd}"; Parameters: "/c """"{app}\Launch_AT5.bat"""""; WorkingDir: "{app}"; IconFilename: "{app}\app\at5-app-icon.ico"; Tasks: desktopicon
Name: "{group}\README"; Filename: "{app}\app\README.md"
Name: "{group}\Uninstall AT5 Map Builder"; Filename: "{uninstallexe}"

[Run]
Filename: "{cmd}"; Parameters: "/c """"{app}\Launch_AT5.bat"""""; Description: "AT5 Map Builder"; Flags: nowait postinstall skipifsilent
