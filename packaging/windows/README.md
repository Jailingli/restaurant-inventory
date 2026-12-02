# Windows 局域网安装包

这个安装包会把后端 API 和已构建的 Vue 前端打包到一个 Windows 10/11 x64 电脑上运行，使用本地 SQLite 数据库。安装目标电脑**不需要**安装 Docker、MySQL、Python 或 Node.js；局域网内的其他电脑用浏览器访问即可。

> 注意：PyInstaller 和 Inno Setup 不能交叉编译。当前源码在 macOS 上无法直接生成 `.exe`，必须在 Windows 环境或 Windows 云端构建机上运行打包脚本。

## 方式一：在 Windows 电脑上一键生成

准备：

1. 安装 Python 3.12 x64（勾选“Add Python to PATH”）。
2. 安装 Node.js 22 x64。
3. 安装 Inno Setup 6。
4. 把整个项目源码复制到 Windows 电脑。

然后进入 `packaging/windows` 目录，双击：

```text
build-installer.bat
```

或者在 PowerShell 中运行：

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\build.ps1
```

生成的安装包位于：

```text
packaging\windows\output\RestaurantInventory-Setup-1.0.0-x64.exe
```

## 方式二：用 GitHub Actions 云端生成（无需 Windows 电脑）

项目里已包含 `.github/workflows/build-windows-installer.yml`。

1. 把项目源码推送到 GitHub 仓库。
2. 打开仓库的 **Actions** 页，选择 **Build Windows installer**，点击 **Run workflow**；或者推送一个 `v` 开头的 tag（例如 `v1.0.0`）自动触发。
3. 构建完成后，在本次运行的 Artifacts 中下载 `restaurant-inventory-windows-installer`，解压即可得到 `.exe`。

云端构建机是 Windows，所以不需要你本地安装 Python、Node.js 或 Inno Setup。

## 安装与使用

1. 以管理员身份运行安装包。
2. 安装过程中会要求设置**至少 12 位**的管理员初始密码，请使用字母、数字和符号，不要用中文或首尾空格。
3. 安装完成后服务会随 Windows 启动，并只放行专用网络配置文件下的 TCP 8787 端口。

访问方式：

- 本机：`http://localhost:8787`
- 局域网其他电脑：`http://<Windows主机IP>:8787`

可用 `ipconfig` 查看主机 IP；Windows 网络类型需要设为**专用网络**。

登录名：`admin`；密码：安装时输入的密码。

## 数据和卸载

- 数据库与日志：`%ProgramData%\RestaurantInventory`
- 卸载会删除计划任务和防火墙规则，但**保留数据库**。
- 迁移或重装前请备份 `restaurant_inventory.sqlite3`。
- 这个 Windows 安装包会新建 SQLite 数据库，**不会自动导入** Docker/MySQL 版本里的现有数据。如需迁移，请先从旧系统导出商品、批次和库存，再在新系统中重新录入。
