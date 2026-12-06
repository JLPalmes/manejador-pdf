[Setup]
AppId={{217F0426-71B0-474F-95C8-1D4DF25874C4}
AppName=Manejador de PDF
AppPublisher=Juan Luis Palmés Martín
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\Manejador de PDF
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
UninstallDisplayIcon={app}\Manejador de PDF.exe
OutputDir=..\dist
OutputBaseFilename=Manejador-de-PDF-{#AppVersion}-Windows-x64
SetupIconFile=..\assets\icon.ico
WizardStyle=modern
Compression=lzma2
SolidCompression=yes

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Files]
Source: "..\dist\Manejador de PDF\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\assets\icon.ico"; DestDir: "{app}"; DestName: "Manejador de PDF.ico"; Flags: ignoreversion

[Icons]
Name: "{userprograms}\Manejador de PDF"; Filename: "{app}\Manejador de PDF.exe"; IconFilename: "{app}\Manejador de PDF.ico"; AppUserModelID: "JLPalmes.ManejadorPDF"
Name: "{userdesktop}\Manejador de PDF"; Filename: "{app}\Manejador de PDF.exe"; IconFilename: "{app}\Manejador de PDF.ico"; AppUserModelID: "JLPalmes.ManejadorPDF"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Crear un acceso directo en el Escritorio"

[Run]
Filename: "{app}\Manejador de PDF.exe"; Description: "Abrir Manejador de PDF"; Flags: nowait postinstall skipifsilent
