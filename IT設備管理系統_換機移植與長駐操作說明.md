# IT 設備管理系統換機移植與長駐操作說明

## 1. 正式專案位置

正式來源固定為：

```text
C:\Apps\it-equipment-manager
```

不可同時從其他磁碟啟動另一份系統，否則兩份 SQLite 資料庫會各自寫入，無法自動合併。

最重要的資料檔案：

```text
C:\Apps\it-equipment-manager\instance\ip_manager.sqlite3
```

此資料庫包含設備、帳號、密碼雜湊及操作日誌。

## 2. 第一次建立正式執行環境

安裝 Python 3.13 64 位元後，以 PowerShell 執行：

```powershell
Set-Location -LiteralPath 'C:\Apps\it-equipment-manager'
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

確認 Waitress 已安裝：

```powershell
.\.venv\Scripts\waitress-serve.exe --help
```

## 3. 手動啟動、停止與狀態檢查

手動啟動 Waitress：

```powershell
Set-Location -LiteralPath 'C:\Apps\it-equipment-manager'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File '.\ops\start_server.ps1'
```

這個視窗會持續等待服務。日常長駐應使用工作排程器。

停止服務：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\Apps\it-equipment-manager\ops\stop_server.ps1'
```

查看服務狀態：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\Apps\it-equipment-manager\ops\status_server.ps1'
```

正常狀態應顯示：

- `ListenerPid` 有程序編號
- `PidFile` 同時顯示啟動器與實際監聽程序編號
- `Port` 為 `5055`
- `HttpStatus` 為 `200`

停止工具會同時關閉 Waitress 啟動器與實際監聽程序，避免留下舊服務佔用 5055。

## 4. 設定開機長駐與每日備份

以「系統管理員身分」開啟 PowerShell：

```powershell
Set-Location -LiteralPath 'C:\Apps\it-equipment-manager'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File '.\ops\register_tasks.ps1'
```

腳本會建立：

1. `IT-Equipment-Manager`：Windows 開機時啟動 Waitress。
2. `IT-Equipment-Manager-Daily-Backup`：每日凌晨 02:00 備份資料庫。
3. 防火牆規則 `IT Equipment Manager 5055`：只允許 Private／Domain 的 LocalSubnet 連入。

維運腳本內部名稱採英文 ASCII，是為了相容 Windows 內建 PowerShell 5.1；不影響中文網頁介面。

服務排程採 `IgnoreNew`，如果已在執行，不會再產生第二個服務實例。

立即測試排程：

```powershell
Start-ScheduledTask -TaskName 'IT-Equipment-Manager'
Start-Sleep -Seconds 3
powershell.exe -NoProfile -ExecutionPolicy Bypass -File '.\ops\status_server.ps1'
```

測試每日備份：

```powershell
Start-ScheduledTask -TaskName 'IT-Equipment-Manager-Daily-Backup'
Start-Sleep -Seconds 3
Get-ChildItem -LiteralPath 'C:\Apps\it-equipment-manager_backups' | Sort-Object LastWriteTime -Descending
```

若要更改備份時間或位置，重新執行：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File '.\ops\register_tasks.ps1' `
  -BackupTime '01:30' `
  -BackupDestination 'E:\IT設備管理備份'
```

若備份到網路分享，S4U 帳號通常無法存取；需改用具網路權限的專用服務帳號，並在工作排程器中輸入該帳號密碼。

## 5. 手動安全備份

備份工具使用 SQLite Backup API，可在網站服務運作時建立一致的備份，不需直接複製 WAL 中的資料。

執行：

```powershell
Set-Location -LiteralPath 'C:\Apps\it-equipment-manager'
.\.venv\Scripts\python.exe '.\ops\backup_database.py'
```

預設備份位置：

```text
C:\Apps\it-equipment-manager_backups
```

預設保留最近 14 份，每份都會產生 SHA-256 檢查碼。

指定其他位置：

```powershell
.\.venv\Scripts\python.exe '.\ops\backup_database.py' `
  --destination 'E:\IT設備管理備份' `
  --keep 30
```

## 6. 日常更新程序

更新程式前：

```powershell
Stop-ScheduledTask -TaskName 'IT-Equipment-Manager'
.\.venv\Scripts\python.exe '.\ops\backup_database.py'
```

更新程式及相依套件：

```powershell
Set-Location -LiteralPath 'C:\Apps\it-equipment-manager'
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

重新啟動並驗證：

```powershell
Start-ScheduledTask -TaskName 'IT-Equipment-Manager'
Start-Sleep -Seconds 3
powershell.exe -NoProfile -ExecutionPolicy Bypass -File '.\ops\status_server.ps1'
```

## 7. 設備類型主檔維護

登入管理員帳號後，從左側「設備類型」進入後台。這裡可以：

- 新增設備類型，例如「防火牆」、「網路攝影機」。
- 修改設備類型名稱；系統會同步更新已使用該類型的設備，並寫入操作日誌。
- 停用設備類型；停用後不能用於手動新增或 Excel 匯入，但既有設備資料會保留。
- 永久刪除尚未被任何設備使用的類型。已使用的類型必須先改名或停用，不能直接刪除。

一般使用者只能查詢設備資料，不能維護設備類型。正常情況不需要直接開啟 SQLite 檔案修改資料；若資料庫需要人工修復，應先停止服務、備份資料庫，再由具備 SQLite 經驗的人員處理。

## 8. 個人介面偏好設定

登入後，點選頁面右上角「介面設定」，可以調整：

- 字體大小：小、標準、大、特大。
- 內容字體：系統預設、標楷體、新細明體、Times New Roman。
- 配色：深色藍綠、淺色藍灰、高對比。
- 「恢復預設值」會回到標準字級、標楷體及深色藍綠配色；按下「套用設定」後才會保存。

設定只保存在目前瀏覽器的本機儲存空間，不會寫入 SQLite，也不會影響其他使用者。更換電腦、瀏覽器或清除瀏覽器網站資料後，需重新設定。

## 9. 換機移植程序

### 舊電腦

1. 停止 `IT-Equipment-Manager` 排程。
2. 執行一次 `backup_database.py`。
3. 確認 5055 已無監聽程序。
4. 複製整個 `C:\Apps\it-equipment-manager`。
5. 另存最新的 `ip_manager.sqlite3` 或備份檔。

不要複製以下項目：

```text
.venv
__pycache__
*.pyc
instance\test.sqlite3
instance\import_previews
```

### 新電腦

1. 安裝 Python 3.13 64 位元。
2. 將專案放到 `C:\Apps\it-equipment-manager`。
3. 確認 `instance\ip_manager.sqlite3` 已還原。
4. 依第 2 節重建 `.venv`。
5. 依第 4 節註冊工作排程器與防火牆。
6. 測試登入、設備數量、設定的網段、Excel 匯入匯出及操作日誌。
7. 用其他內部電腦測試 `http://新伺服器IP:5055`。
8. 全部確認後才關閉舊主機服務。

新舊主機不可同時接受新增或修改操作。

## 10. 還原備份

1. 停止 `IT-Equipment-Manager` 排程。
2. 將目前資料庫另行保存，不要直接覆蓋而不留副本。
3. 將選定的備份檔複製為：

```text
C:\Apps\it-equipment-manager\instance\ip_manager.sqlite3
```

4. 啟動排程。
5. 登入確認設備筆數、帳號及操作日誌。

## 11. 解除長駐排程

以系統管理員身分執行：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\Apps\it-equipment-manager\ops\unregister_tasks.ps1'
```

這只會移除工作排程，不會刪除程式、資料庫或備份。

## 12. 長期維護建議

- 伺服器設定固定 IP，或建立固定內部 DNS 名稱。
- 關閉睡眠與休眠。
- Windows 更新安排在非上班時段。
- 每日自動備份，至少再保留一份於不同硬碟或網路儲存空間。
- 每季實際執行一次還原測試。
- 正式服務永遠只允許一個專案位置與一個執行實例。
