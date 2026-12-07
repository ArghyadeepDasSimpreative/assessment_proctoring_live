[Setup]
AppId={{8D0F6B92-5E64-4D31-9E66-8AEE7E697C31}
AppName=Skolariq Proctor
AppVersion=1.0.0
AppPublisher=Skolariq

DefaultDirName={autopf}\Skolariq Proctor
DefaultGroupName=Skolariq Proctor
DisableProgramGroupPage=yes

OutputDir=output
OutputBaseFilename=SkolariqProctorSetup

SetupIconFile=assets\main-icon.ico

PrivilegesRequired=admin

Compression=lzma2
SolidCompression=yes

WizardStyle=modern

UninstallDisplayIcon={app}\SkolariqProctor.exe

ChangesAssociations=yes

ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

CloseApplications=yes
RestartApplications=no


[Dirs]
Name: "{commonappdata}\Skolariq Proctor"; Permissions: users-modify
Name: "{commonappdata}\Skolariq Proctor\evidence"; Permissions: users-modify
Name: "{commonappdata}\Skolariq Proctor\logs"; Permissions: users-modify


[Files]
Source: "..\dist\SkolariqProctor\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs


[Icons]
Name: "{group}\Skolariq Proctor"; Filename: "{app}\SkolariqProctor.exe"
Name: "{autodesktop}\Skolariq Proctor"; Filename: "{app}\SkolariqProctor.exe"


[Registry]

; ---------------------------------------------------------
; Register production custom protocol:
;
; skolariq-prod-proctor://launch?token=...
;
; Browser/frontend -> Windows -> Installed Skolariq Proctor
; ---------------------------------------------------------

Root: HKCR; \
Subkey: "skolariq-prod-proctor"; \
ValueType: string; \
ValueName: ""; \
ValueData: "URL:Skolariq Proctor Protocol"; \
Flags: uninsdeletekey

Root: HKCR; \
Subkey: "skolariq-prod-proctor"; \
ValueType: string; \
ValueName: "URL Protocol"; \
ValueData: ""

Root: HKCR; \
Subkey: "skolariq-prod-proctor\DefaultIcon"; \
ValueType: string; \
ValueName: ""; \
ValueData: """{app}\SkolariqProctor.exe"",0"

Root: HKCR; \
Subkey: "skolariq-prod-proctor\shell"; \
ValueType: string; \
ValueName: ""; \
ValueData: ""

Root: HKCR; \
Subkey: "skolariq-prod-proctor\shell\open"; \
ValueType: string; \
ValueName: ""; \
ValueData: ""

Root: HKCR; \
Subkey: "skolariq-prod-proctor\shell\open\command"; \
ValueType: string; \
ValueName: ""; \
ValueData: """{app}\SkolariqProctor.exe"" ""%1"""