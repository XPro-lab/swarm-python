; Instalador de Swarm Python (Inno Setup 6). Se compila con:
;   ISCC.exe /DAppVersion=1.0.0 installer\swarm.iss        -> dist\SwarmPython-Setup-1.0.0.exe
; (build.bat y la publicación en GitHub Actions lo hacen solos). Requiere dist\SwarmPython ya creado.
#ifndef AppVersion
  #error Pasa la version: ISCC.exe /DAppVersion=X.Y.Z installer\swarm.iss
#endif

[Setup]
; NO cambies AppId: es lo que permite que una version nueva sustituya a la anterior.
AppId={{2980491A-E05E-4C28-A8F3-4ABC593CF09A}
AppName=Swarm Python
AppVersion={#AppVersion}
AppPublisher=Swarm Python (proyecto de clase)
; Instalacion por usuario: no pide permisos de administrador (vale para los ordenadores del aula)
PrivilegesRequired=lowest
DefaultDirName={autopf}\SwarmPython
DefaultGroupName=Swarm Python
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\SwarmPython.exe
SetupIconFile=..\assets\icon.ico
OutputDir=..\dist
OutputBaseFilename=SwarmPython-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
; Cierra el juego si esta abierto y lo vuelve a abrir al terminar una actualizacion
CloseApplications=yes
RestartApplications=yes

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\SwarmPython\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\Swarm Python"; Filename: "{app}\SwarmPython.exe"
Name: "{group}\{cm:UninstallProgram,Swarm Python}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Swarm Python"; Filename: "{app}\SwarmPython.exe"; Tasks: desktopicon

[Run]
; Instalacion normal: casilla "Ejecutar Swarm Python"
Filename: "{app}\SwarmPython.exe"; Description: "{cm:LaunchProgram,Swarm Python}"; Flags: nowait postinstall skipifsilent
; Actualizacion automatica (silenciosa): el juego vuelve a abrirse solo
Filename: "{app}\SwarmPython.exe"; Flags: nowait; Check: WizardSilent

; Las partidas guardadas viven en %APPDATA%\SwarmRemake y NO se tocan al desinstalar ni al actualizar.

[Code]
var
  TokenPage: TInputQueryWizardPage;

procedure InitializeWizard;
begin
  TokenPage := CreateInputQueryPage(wpSelectTasks,
    'Actualizaciones automaticas', 'Token de acceso (opcional)',
    'Si te han dado un token para recibir actualizaciones, pegalo aqui. ' +
    'Puedes dejarlo vacio: el juego funciona igual, pero no se actualizara solo.');
  TokenPage.Add('Token:', True);
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Token, Dir: String;
begin
  if CurStep = ssPostInstall then
  begin
    Token := Trim(TokenPage.Values[0]);
    if Token <> '' then
    begin
      Dir := ExpandConstant('{userappdata}\SwarmRemake');
      ForceDirectories(Dir);
      { El juego lo guarda protegido con Windows (DPAPI) en su primer arranque y borra este archivo }
      SaveStringToFile(Dir + '\update_token.txt', Token, False);
    end;
  end;
end;
