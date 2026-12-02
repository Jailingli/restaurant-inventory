#define AppName "餐厅库存管理系统"
#define AppVersion "1.0.0"
#define ServerName "RestaurantInventoryServer"

[Setup]
AppId={{1F2D765C-4EF9-44E3-AC48-07DA8F1D5A36}
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={autopf}\RestaurantInventory
DefaultGroupName={#AppName}
OutputDir=output
OutputBaseFilename=RestaurantInventory-Setup-{#AppVersion}-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
UninstallDisplayIcon={app}\{#ServerName}.exe

[Dirs]
Name: "{commonappdata}\RestaurantInventory"; Flags: uninsneveruninstall

[Files]
Source: "dist\{#ServerName}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "host-task.ps1"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Open Inventory"; Filename: "{sys}\explorer.exe"; Parameters: "http://localhost:8787"
Name: "{group}\Start Inventory Server"; Filename: "{sys}\schtasks.exe"; Parameters: "/Run /TN ""RestaurantInventoryServer"""
Name: "{group}\Uninstall Inventory"; Filename: "{uninstallexe}"

[Run]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\host-task.ps1"""; Flags: runhidden waituntilterminated; StatusMsg: "正在启动库存服务并配置局域网访问..."

[UninstallRun]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\host-task.ps1"" -Uninstall"; Flags: runhidden waituntilterminated; RunOnceId: "RemoveInventoryServerTask"

[Code]
var
  AdminPasswordPage: TInputQueryWizardPage;

procedure InitializeWizard;
begin
  AdminPasswordPage := CreateInputQueryPage(
    wpSelectDir,
    '设置管理员密码',
    '创建系统管理员登录密码',
    '请设置至少 12 位密码。安装完成后，管理员可在本机或局域网浏览器登录。'
  );
  AdminPasswordPage.Add('管理员初始密码', True);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Password: String;
  I: Integer;
begin
  Result := True;
  if CurPageID = AdminPasswordPage.ID then
  begin
    Password := AdminPasswordPage.Values[0];
    if Length(Password) < 12 then
    begin
      MsgBox('管理员密码至少需要 12 位。', mbError, MB_OK);
      Result := False;
      Exit;
    end;
    if Password <> Trim(Password) then
    begin
      MsgBox('密码首尾不能包含空格。', mbError, MB_OK);
      Result := False;
      Exit;
    end;
    for I := 1 to Length(Password) do
    begin
      if Ord(Password[I]) > 127 then
      begin
        MsgBox('密码请使用英文字母、数字和符号。', mbError, MB_OK);
        Result := False;
        Exit;
      end;
    end;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  DataDir: String;
  PasswordFile: String;
begin
  if CurStep = ssInstall then
  begin
    DataDir := ExpandConstant('{commonappdata}\RestaurantInventory');
    if not ForceDirectories(DataDir) then
      RaiseException('无法创建应用数据目录：' + DataDir);
    PasswordFile := DataDir + '\initial-admin-password.txt';
    if not SaveStringToFile(PasswordFile, AdminPasswordPage.Values[0], False) then
      RaiseException('无法保存管理员初始密码。');
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
  ExistingScript: String;
begin
  Result := '';
  ExistingScript := ExpandConstant('{app}\host-task.ps1');
  if FileExists(ExistingScript) then
  begin
    if not Exec(
      'powershell.exe',
      '-NoProfile -ExecutionPolicy Bypass -File "' + ExistingScript + '" -StopOnly',
      '',
      SW_HIDE,
      ewWaitUntilTerminated,
      ResultCode
    ) then
      Result := 'Unable to stop the existing inventory server before installation.'
    else if ResultCode <> 0 then
      Result := 'The existing inventory server did not stop cleanly.'
  end;
end;
