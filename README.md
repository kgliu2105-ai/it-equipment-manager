# IT 設備管理系統

以 Flask + SQLite 製作的內部資訊設備管理工具，適合部署在 Windows 區域網路主機。採模組化架構，將登入權限、設備資料、IP 資源、Excel、主檔與稽核紀錄分開維護。

## 主要功能

- 管理員可新增、編輯、永久刪除及批次刪除設備；一般使用者僅能查詢與匯出。
- 設備清單支援欄位排序、條件查詢及每頁 10／30／50 筆。
- IPv4 依數值排序，例如 .2 會排在 .10 前面。
- 顯示環境變數 IP_MANAGER_SUBNETS 指定之 IPv4 /24 網段使用率與可用 IP。
- 可從可用 IP 清單直接建立設備。
- Excel 固定八欄匯入：IP、電腦名稱、使用人、作業系統、單位部門、設備類型、設備型號、備註。
- 匯入採正確列寫入、錯誤列排除；重複 IP／電腦名稱會標示 Excel 列號與資料序號。
- 可匯出全部資料或目前查詢結果。
- 管理員可維護設備類型、系統帳號與操作日誌。
- 支援響應式版面與個人字體、字級、配色偏好。

## 下載與啟動

需求：Windows 10/11 或 Windows Server、Python 3.11 以上。

    git clone https://github.com/kgliu2105-ai/it-equipment-manager.git
    Set-Location -LiteralPath '.\it-equipment-manager'
    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install --upgrade pip
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt

建立本機環境設定：

    Copy-Item '.\environment.example.ps1' '.\environment.local.ps1'
    notepad '.\environment.local.ps1'
    . '.\environment.local.ps1'

請至少更換 IP_MANAGER_SECRET_KEY、IP_MANAGER_ADMIN_PASSWORD，並將 IP_MANAGER_SUBNETS 設為實際管理的 IPv4 /24 網段（多個網段以逗號分隔）。可用下列命令產生隨機密鑰：

    python -c "import secrets; print(secrets.token_hex(32))"

啟動：

    .\.venv\Scripts\python.exe run.py

瀏覽器開啟 http://127.0.0.1:5055 。初次登入帳號預設為 admin，密碼由 IP_MANAGER_ADMIN_PASSWORD 決定；登入後系統會要求立即修改密碼。

若只想快速測試、尚未載入環境設定，程式仍可使用內建開發預設值啟動，但不可直接當成正式部署設定。

## 區域網路部署

本系統設計為可信任內網中的 HTTP 工具，不應直接暴露到 Internet。正式長駐使用 Waitress：

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File '.\ops\start_server.ps1'

Windows 開機啟動、每日 SQLite 備份、防火牆與換機還原步驟，請參考 [IT 設備管理系統換機移植與長駐操作說明](IT設備管理系統_換機移植與長駐操作說明.md)。

## Excel 匯入

第一個工作表第一列必須完全符合以下八欄，順序固定：

    IP、電腦名稱、使用人、作業系統、單位部門、設備類型、設備型號、備註

目前僅接受 .xlsx。樓層不在 Excel 匯入欄位內，可在系統內手動補充。

## 資料與隱私

GitHub 儲存庫不包含任何正式資料：

- instance/ip_manager.sqlite3：設備、登入帳號、密碼雜湊與操作日誌。
- instance/import_previews：使用者上傳的 Excel 與匯入預覽。
- logs、PID、備份、虛擬環境及本機環境設定。

clone 後第一次啟動會在 instance 目錄建立新的空白 SQLite 資料庫。請勿將正式資料庫、匯入檔、日誌或環境密鑰提交到 Git。

## 測試

    .\.venv\Scripts\python.exe smoke_test.py

測試使用暫存資料庫，不會讀寫正式資料庫。GitHub Actions 也會在每次 push 與 pull request 自動執行相同測試。

## 授權

本專案使用 [MIT License](LICENSE)。