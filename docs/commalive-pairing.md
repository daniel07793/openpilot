# custin14 與 CommaLive 0.9.14 六位數配對

## 車主操作

1. 在 Android AI Box 安裝 CommaLive Box 0.9.14。已配對的盒子保留 App 資料，直接覆蓋安裝。車端升級不需要重新配對。
2. 停妥熄火、保持供電，讓 comma 4 和 AI Box 連上同一個可互通的私人 Wi-Fi。等 comma 4 進入 offroad，在「設定 → 裝置 → CommaLive → 安裝與配對」確認版本。首次使用先按「安裝」，再按「繼續」。
3. 在 comma 4 按「顯示配對碼」。在 AI Box 開啟「管理裝置 → 輸入六位數配對碼」。照畫面輸入全部六位，包含開頭的零。毋須相機、SSH、貼網址或匯入 CA。
4. 等 comma 4 顯示「AI Box 配對成功」。若要觀看影像，另在裝置頁啟用 CommaLive 並正常重開機。首次安裝預設關閉。offroad 可以配對，影像服務在 onroad 時才啟動。

配對碼有效 120 秒。連續失敗三次、手動取消、離開畫面、休眠或點火都會結束本次配對。失效後重新取碼。請勿分享畫面。如果搜尋不到，確認私人 Wi-Fi 允許裝置互通及區網廣播。更換車端 TLS 葉憑證後，先前以六碼綁定的盒子需要重新配對。

## 雙方確認的本機介面 v1

2026-12-21，兩端已在 [CommaLive 共用文件](https://github.com/daniel07793/commalive/blob/main/docs/custin-pairing.md) 確認。開發工作區可讀取同層的 `commalive/docs/custin-pairing.md`。

- CommaLive 維護車端 `vehicle/pair.py`、`vehicle/_pysrp.py`、探索、限制嘗試、憑證交換、Android 儲存與回覆。僅在使用者要求配對時，helper 才會使用私人 Wi-Fi 的 UDP/TCP 38770。原有串流及已配對探索仍使用 8767 和 38767。
- custin 在 `/data/commalive/app` 以一般使用者執行 `python3 -I -B vehicle/pair.py`，helper 自行取得 `manage.lock`。安裝、啟用或自動更新均不啟動配對。程式不接入 manager、模型或控制器。
- stdout 為單行 JSON，每行最多 512 bytes。10 秒內收到 `ready` 事件，`code` 為六個 ASCII 數字組成的字串，`ttl` 為 120 秒。UI 以單調時鐘倒數。收到 `paired` 才顯示成功，`expired` 或 `locked` 需重新取碼。`error` 支援 `wifi`、`busy`、`credentials`，其餘顯示一般錯誤。取消時關閉 stdin，回收子程序。輸出不進日誌。
- 車端套件只收錄 bundle.py 指定的 23 個公開檔案。0.9.13 與 0.9.14 共用監看程式，以另外兩個配對模組的 SHA-256 辨識新版。更新支援 0.9.5、0.9.12、0.9.13，保留原有 credentials、options 和 enabled。手動回復上版會暫停自動更新。舊版仍可使用原有配對，要新增六碼配對請先更新車端。
