# 複製此檔為 environment.local.ps1，再填入本機專用值。
# environment.local.ps1 已列入 .gitignore，請勿提交。

$env:IP_MANAGER_SECRET_KEY = '請替換為至少 32 bytes 的隨機密鑰'
$env:IP_MANAGER_ADMIN_USERNAME = 'admin'
$env:IP_MANAGER_ADMIN_PASSWORD = '請替換為至少 8 字元的初始密碼'
$env:IP_MANAGER_PORT = '5055'
$env:IP_MANAGER_SUBNETS = '192.168.10.0/24,192.168.20.0/24'
$env:IP_MANAGER_DEBUG = '0'

# 如需指定其他資料庫位置，可取消下一行註解。
# $env:IP_MANAGER_DATABASE = 'C:\Apps\it-equipment-manager\instance\ip_manager.sqlite3'