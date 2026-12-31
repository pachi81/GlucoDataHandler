[Setup]
AppId=GlucoBoxDesktop
AppName=GlucoBox
AppVersion=0.4.2-alpha
AppPublisher=Mikael57fr
VersionInfoCompany=Mikael57fr
VersionInfoDescription=GlucoBox Windows Setup
VersionInfoVersion=0.4.2.0
VersionInfoProductName=GlucoBox
AppPublisherURL=https://github.com/Mikael57fr/phonebox-glucobox/tree/phonebox/glucobox
DefaultDirName={localappdata}\Programs\GlucoBox
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
DisableProgramGroupPage=yes
OutputDir=..\release
OutputBaseFilename=GlucoBox-Setup
SetupIconFile=..\build\glucobox.ico
UninstallDisplayIcon={app}\GlucoBox.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
AppMutex=Local\GlucoBoxDesktopV1
CloseApplications=no
LicenseFile=..\LICENSE

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "..\dist\GlucoBox\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\glucobox-plugin.zip"; DestDir: "{app}\PhoneBox"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{userprograms}\GlucoBox\GlucoBox"; Filename: "{app}\GlucoBox.exe"
Name: "{userprograms}\GlucoBox\Plugin PhoneBox"; Filename: "{app}\PhoneBox"

[Run]
Filename: "{app}\GlucoBox.exe"; Description: "{cm:LaunchProgram,GlucoBox}"; Flags: nowait postinstall skipifsilent
Filename: "{app}\PhoneBox"; Description: "{cm:ShowPlugin}"; Flags: shellexec nowait postinstall skipifsilent

[CustomMessages]
fr.ShowPlugin=Ouvrir le dossier du ZIP à importer dans PhoneBox (Paramètres > Plugins)
en.ShowPlugin=Open the ZIP folder for import in PhoneBox (Settings > Plugins)

[Code]
const RunKey = 'Software\Microsoft\Windows\CurrentVersion\Run';
procedure CurStepChanged(CurStep: TSetupStep);
var Previous: String;
begin
  if CurStep = ssPostInstall then
    if RegQueryStringValue(HKCU, RunKey, 'GlucoBox', Previous) then
      if Pos('--autostart', Previous) > 0 then
        RegWriteStringValue(HKCU, RunKey, 'GlucoBox', '"' + ExpandConstant('{app}\GlucoBox.exe') + '" --autostart');
end;
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var Previous: String;
begin
  if CurUninstallStep = usUninstall then
    if RegQueryStringValue(HKCU, RunKey, 'GlucoBox', Previous) then
      if Pos(Lowercase(ExpandConstant('{app}\GlucoBox.exe')), Lowercase(Previous)) > 0 then
        RegDeleteValue(HKCU, RunKey, 'GlucoBox');
end;
