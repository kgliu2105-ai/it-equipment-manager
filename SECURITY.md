# Security Policy

本專案定位為內部區域網路工具，不應直接公開到 Internet。

## 部署前必要事項

1. 設定新的 IP_MANAGER_SECRET_KEY。
2. 設定新的 IP_MANAGER_ADMIN_PASSWORD，首次登入後立即更換。
3. 僅在 Windows Private／Domain 網路開放服務埠。
4. 定期備份 SQLite，並測試還原。
5. 不要提交 instance、Excel 匯入檔、日誌、備份、.env 或 environment.local.ps1。

若要回報安全問題，請勿在公開 Issue 貼上真實設備 IP、使用人姓名、帳號、密碼、資料庫或日誌內容。