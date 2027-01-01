# custin 與 CommaLive 車端服務

六位數配對自 custin14（CommaLive 0.9.14）起提供。custin15 內建 0.9.15，custin16 內建 0.9.16，custin17 內建 0.9.17，custin18 內建 0.9.20，custin20 內建 0.9.21，custin22 內建 0.9.22，custin23 內建 0.9.23，custin31 內建 0.9.29，custin32 內建 0.9.36，2027.01.01-custin-v2 內建 0.9.54。

## 0.9.54 車內畫面配合相機節奏

- 車內畫面原本每 95 毫秒取一次，和相機的 50 毫秒節奏對不上。實車紀錄中，開著車內畫面時約有 4–5% 的前鏡頭畫面晚到，多半晚不到 8 毫秒，沒有掉幀。現在每兩張取一張，固定在最新車內畫面曝光後 58 毫秒開始。
- 取圖前 30 毫秒先等網路有空，再等取圖時間。順序不可對調：小畫面的封包就在取圖前送出，網路回應慢時，在取圖當下才檢查會一直判定沒空，畫面會停在第一張。
- 車內畫面每次啟動都預設關閉，按「車內鏡頭」才開啟。
- 與 0.9.36 相比改了 `server.py`、`cabin.py`、`vehicle/watch.py`、`web/app.js`、`web/cockpit.js`、`web/cockpit.css`、`web/index.html`、`web/style.css` 和 `web/devices.js`。23 個檔案的清單、配對、權限檔和選項不變。可從 0.9.36 及更早的支援版本更新，也可回復上一版。
- 時間點是從行車紀錄和 DGX 回放推算的，尚未在 comma 4 或實車驗證。

## 0.9.36 行駛中可同步行程和下載原始錄影

- `/archive/<key>/full`、`/journeys` 和 `/speed` 不再要求停妥排 P 檔。「AI Box 讀取行車影片」開關、一次一個檔案、限速和即時影像優先都不變。
- **配對仍須排 P 檔、完全靜止，而且輔助沒有介入**，這是車主的決定。設定畫面和 `vehicle/pair.py` 都沒有改，照舊各自檢查。若日後要放寬，必須先處理設定畫面在行駛中蓋住駕駛監控警告的問題（第一段無反應警告沒有聲音）。
- 安裝、更新、回復上一版和啟用開關仍須熄火。
- 車端套件取自 CommaLive 的 188abaa。不要用 4f8969c，那一版的 `vehicle/pair.py` 拿掉了 P 檔檢查。與 0.9.29 相比改了 `server.py`、`archive.py`、`journeys.py`、`vehicle/watch.py`、`web/app.js` 和 `web/cockpit.js`，23 個檔案的清單、權限檔和選項不變。可從 0.9.29 及更早的支援版本更新，也可回復上一版。
- 尚未在 comma 4 或實車驗證，行駛中的 CPU 負載也還沒在 comma 4 上量過。

## 0.9.29 行程同步跟著行車影片開關

- AI Box 的「同步行程」改由「設定 → 裝置 → AI Box 讀取行車影片」同一個開關管理，也就是權限檔 `/data/commalive/history`。先前要在 `options` 加上 `--trip-history` 才能用，安裝程式從不加入，所以一直無法同步。
- 開關開著的車更新後，已配對的盒子就能讀取行程摘要（車速、煞車、輔助狀態，不含 GPS 和影片），不會另外詢問。開關關閉時 `/journeys` 回應 403。只在車端服務執行中提供。0.9.36 之前還須停妥排 P 檔。
- 和影片一樣，開關檔存在時以開關為準，檔案不存在時才看 `options` 的 `--trip-history`。
- `/config` 多了 `tripSwitch`，`tripHistory` 每次要求都重新讀取開關。更新時不變更 `options`、權限檔和配對。
- 車端套件取自 CommaLive 的 d36d500。與 0.9.23 相比改了 `server.py`、`journeys.py`、`vehicle/watch.py`、`web/app.js`、`web/cockpit.js` 和 `web/sw.js`，23 個檔案的清單不變。可從 0.9.23 及更早的支援版本更新，也可回復上一版。
- 尚未在實車驗證。

## 0.9.23 原始畫質較不易中斷

- 網路回應較慢時仍送即時原始畫質。讓路條件由小畫面 6 KB 未確認持續 0.25 秒，改為 20 KB 持續 0.5 秒。小畫面真的塞住時仍會先停原始畫質。
- 開關、權限檔、選項和配對都不變，也沒有新增讀取的訊息。
- 車端套件取自 CommaLive 的 f0a9858。與 0.9.22 相比改了 `server.py`、`vehicle/watch.py` 和 `web/cockpit.js`，23 個檔案的清單不變。`watch.py` 只多了供辨識版本的常數。可從 0.9.22 及更早的支援版本更新，也可回復上一版。
- 尚未在實車驗證。

## 0.9.22 原始畫質與行車影片

AI Box 的即時前方畫面可改用 comma 4 錄影的原始畫質，也能瀏覽和下載行車錄影，需要 0.9.22 以上的 APK。

- 開關在「設定 → 裝置 → AI Box 讀取行車影片」，不必停車或熄火就能切換。全新安裝或從舊版更新時預設開啟。之後的更新、回復上一版和重新安裝都保留車主的選擇。comma 4 有開啟錄音時，小檔會含車內聲音。
- 權限檔是 `/data/commalive/history`，內容 `1` 為允許。`vehicle/watch.py` 以 `--history-permit` 傳入路徑，`server.py` 每次要求都重新讀取，關閉後新的要求會被拒絕，傳輸中的檔案也會中斷。檔案不存在時才看 `options` 的 `--history`，更新時不變更 `options`。
- 開關只管錄好的影片，不管即時畫面。原始檔（`fcamera.hevc`）和 `/speed` 測速在 0.9.36 之前只在停妥排 P 檔時提供。小檔（`qcamera.ts`）行駛中也可讀取。
- 即時原始畫質 `/road` 讀取 `narrowRoadEncodeData`，不重新編碼。`encoderd` 在有人讀取時就會開始錄影，所以一定要先由 `loggerd` 讀取。車端只在小畫面有影像時才讀，影像停 1.5 秒就停止。改這個訊息的名稱或錄影啟動順序前，請先通知 CommaLive。
- 車端是較舊的版本時，開關顯示「請先更新 CommaLive」，不能開啟。
- 只讀取訊息和錄影檔，不發布訊息、不送 CAN、不寫 Params。
- 車端套件取自 CommaLive 的 94c3aab。與 0.9.21 相比改了 6 個檔案，23 個檔案的清單、配對協定、`vehicle/pair.py` 和 `telemetry.py` 不變。可從 0.9.21 及更早的支援版本更新，也可回復上一版。
- 三個畫面同時開啟時，comma 4 的 CPU、溫度與 Wi-Fi 負擔尚未在實車量測。

## 0.9.21 車內鏡頭

AI Box 可以在行駛中顯示 comma 4 的車內鏡頭，當作車內後視鏡。畫面選前方、車內或兩個一起，在 AI Box 上切換，需要 0.9.21 以上的 APK。

- 開關在「設定 → 裝置 → AI Box 車內鏡頭」，不必停車或熄火就能切換。全新安裝或從舊版更新時預設開啟。之後的更新、回復上一版和重新安裝都保留車主的選擇。
- 權限檔是 `/data/commalive/cabin`，內容 `1` 為允許，其他內容或檔案不存在都不允許。comma 4 設定畫面以整檔替換的方式寫入。`vehicle/watch.py` 以 `--cabin-permit` 傳入路徑，`server.py` 每次要求都重新讀取，關閉後立即停止車內畫面，前方畫面不受影響。這項權限不寫進 `options`。
- 車端是較舊的版本時，開關顯示「請先更新 CommaLive」，不能開啟。
- 只讀取相機畫面，不發布訊息、不送 CAN、不寫 Params。
- 車端套件取自 CommaLive 的 249f524。與 0.9.20 相比改了 8 個檔案，23 個檔案的清單、配對協定、`vehicle/pair.py` 和 `telemetry.py` 不變。可從 0.9.20 及更早的支援版本更新，也可回復上一版。
- 同時傳兩個畫面時，comma 4 的 CPU 負擔尚未在實車量測。

## 0.9.20 停妥即可配對、連線較穩

配對不再需要熄火。車輛發動中，只要排在 P 檔、完全靜止，而且縱向與橫向輔助都沒有介入，就能在設定畫面顯示配對碼。安裝、更新、回復上一版和啟用開關仍須熄火。

- 設定畫面檢查 `carState` 的 `gearShifter`、`standstill`、`vEgo`，以及 `selfdriveState.enabled`、`selfdriveStateSP.mads.active`。每一筆都要有效且在 1 秒內。`mads.enabled` 在開過車後會維持開啟，不列入條件。
- `vehicle/pair.py` 另外自行訂閱同樣三個訊息再檢查一次。離開 P 檔、移動、輔助介入或點火狀態改變時，本次配對立即結束，需要時由使用者重新取碼，不自動重試。
- `error` 新增原因 `parked`。介面 v1、配對協定和 23 個檔案的清單不變。
- 觀看連線遇到短暫 Wi-Fi 停頓時不再立刻中斷，掉格後在同一條連線等下一個完整畫面。同一台盒子重新連線時會取代自己的舊連線。
- 車端套件取自 CommaLive 的 afa7c04。0.9.18、0.9.19 的車端檔案與 0.9.17 相同，因此顯示為 0.9.17。從 0.9.15 至 0.9.17 更新時不變更任何選項，也可回復上一版。

## 0.9.17 決定來源

「專業數據」的決定來源原本只在 openpilot 控制縱向時顯示。0.9.17 起，未控制時改顯示「原廠 SCC」或「駕駛（油門／煞車／滑行）」。車輛參數確認為原廠巡航時才標示 SCC，無法判斷或靜止且未踩踏板時留白。車端套件取自 CommaLive 的 be7c4e8。只供顯示，不發布訊息、不送 CAN、不寫 Params。從 0.9.15、0.9.16 更新時不變更任何選項，也可回復上一版。

另讀取下列既有欄位，更名或改變語意前請先通知 CommaLive。

| 資料 | 訊息欄位 |
| --- | --- |
| 原廠巡航 | `carParams.pcmCruise`、`openpilotLongitudinalControl`。另從 Params 的 `CarParams` 讀取一次（唯讀） |
| 巡航與踏板 | `carState.cruiseState.enabled`、`gasPressed`、`brakePressed`、`vEgo`，`carControl.longActive` |

0.9.17 APK 的新導航、多條路線、即時路況和隧道推算都在盒子端，不需要車端配合。盒子搭配 0.9.16 車端時仍可使用，只是沒有新的決定來源。

## 0.9.16 專業數據版面

新增「專業數據」版面，顯示相對速度、縱向目標與決定來源、轉向輸出、橫向 G、彎道狀態、前車由雷達或視覺確認及續航里程。道路名稱由 AI Box 以內建離線地圖查詢，車端不提供。只供顯示，不發布訊息、不送 CAN、不寫 Params。從 0.9.15 更新時保留原有權限，也可回復 0.9.15。

除 0.9.15 的欄位外，另讀取下列既有訊息。沒有觀看者時不接收。

| 資料 | 訊息欄位 |
| --- | --- |
| 橫向 G、彎道 | `controlsState.curvature`、`desiredCurvature`（右為正）、`modelV2.orientationRate.z` |
| 轉向輸出 | `carControl.actuators.torque`（左為正） |
| 前車來源 | `radarState.leadOne.radar` |
| 續航里程 | `can` 的 bus 0、0x50C（CLU13）`CF_Clu_DTE`。約 5 Hz 抽樣，只在辨識為 Custin 時解讀 |
| 車型 | `carParams.carFingerprint`、Params 的 `CarParams`（唯讀） |

## 0.9.15 即時畫面提示

新增盲點、旁車道同向車輛、模型預估停止點及減速原因。四項都只供顯示，不影響車輛控制。comma 4 在 offroad 時自動更新車端服務，保留配對、其他權限和啟用狀態（車端 GPS 見下方），也可在「安裝與配對」手動更新或回復上一版。AI Box 需另行安裝 0.9.15 以上的 APK 才會顯示新提示。兩端版本不同時，原有功能預期照常使用。

車端只讀取下列既有訊息，不需要新增欄位。更名、改單位或改正負號前請先通知 CommaLive。

| 提示 | 訊息欄位 |
| --- | --- |
| 盲點 | `carState.leftBlindspot`、`rightBlindspot`。只在有車時送出，畫面無法區分沒有車與沒有配備 |
| 旁車道車輛 | `radarTracks.points` 的 `trackId`、`dRel`、`yRel`（公尺，左為正）、`vRel`（相對速度，m/s） |
| 停止點 | `modelV2.velocity.x`、`position.x`，兩者長度相同 |
| 減速原因 | `longitudinalPlan.aTarget`、`longitudinalPlanSource`。來源為 cruise 時改看 `longitudinalPlanSP.longitudinalPlanSource` |

## 車主操作

1. 在 Android AI Box 安裝 CommaLive Box 0.9.14 或更新版本。已配對的盒子保留 App 資料，直接覆蓋安裝。車端升級不需要重新配對。
2. 讓 comma 4 和 AI Box 連上同一個可互通的私人 Wi-Fi。首次使用或需要更新時，先停妥熄火、保持供電，等 comma 4 進入 offroad，在「設定 → 裝置 → CommaLive → 安裝與配對」按「安裝」或更新，再按「繼續」。車端已是 0.9.20 以上時，排 P 檔停妥即可進入同一畫面，毋須熄火。
3. 在 comma 4 按「顯示配對碼」。在 AI Box 開啟「管理裝置 → 輸入六位數配對碼」。照畫面輸入全部六位，包含開頭的零。毋須相機、SSH、貼網址或匯入 CA。
4. 等 comma 4 顯示「AI Box 配對成功」。若要觀看影像，另在裝置頁啟用 CommaLive 並正常重開機。首次安裝預設關閉。影像服務在 onroad 時才啟動。

配對碼有效 120 秒。連續失敗三次、手動取消、離開畫面、休眠、點火狀態改變或離開停妥狀態都會結束本次配對。失效後重新取碼。請勿分享畫面。如果搜尋不到，確認私人 Wi-Fi 允許裝置互通及區網廣播。更換車端 TLS 葉憑證後，先前以六碼綁定的盒子需要重新配對。

## 車端 GPS 權限

custin15 起，在 comma 4 上全新安裝時預設開放車端 GPS（`--gps`）。從 0.9.14 或更早版本更新時也會加上一次，其餘選項不變。從 0.9.15 或之後的版本更新時不變更任何選項。座標只在區網內經 HTTPS 提供給已配對且主動要求的盒子，AI Box 還需開啟「車端 GPS」才會收到。APK 0.9.16 起這個開關預設開啟，定位中斷時改用盒子 GPS。先前手動選過的設定會保留。導航路線（`--nav-route`）仍預設關閉。行車影片（0.9.22 起）和行程（0.9.29 起）改由「AI Box 讀取行車影片」開關管理，預設開啟。

comma 4 畫面沒有這項開關。要關閉時，從電腦執行 `./vehicle.sh install <主機>` 並只列出要保留的選項。用 `cat /data/commalive/options` 可查看目前設定。之後同版本的自動更新檢查不會再加回。

## 雙方確認的本機介面 v1

2026-12-21，兩端已在 [CommaLive 共用文件](https://github.com/daniel07793/commalive/blob/main/docs/custin-pairing.md) 確認。開發工作區可讀取同層的 `commalive/docs/custin-pairing.md`。

- CommaLive 維護車端 `vehicle/pair.py`、`vehicle/_pysrp.py`、探索、限制嘗試、憑證交換、Android 儲存與回覆。僅在使用者要求配對時，helper 才會使用私人 Wi-Fi 的 UDP/TCP 38770。原有串流及已配對探索仍使用 8767 和 38767。
- custin 在 `/data/commalive/app` 以一般使用者執行 `python3 -I -B vehicle/pair.py`，helper 自行取得 `manage.lock`。安裝、啟用或自動更新均不啟動配對。程式不接入 manager、模型或控制器。
- stdout 為單行 JSON，每行最多 512 bytes。10 秒內收到 `ready` 事件，`code` 為六個 ASCII 數字組成的字串，`ttl` 為 120 秒。UI 以單調時鐘倒數。收到 `paired` 才顯示成功，`expired` 或 `locked` 需重新取碼。`error` 支援 `wifi`、`busy`、`credentials`、`parked`，其餘顯示一般錯誤。取消時關閉 stdin，回收子程序。輸出不進日誌。
- 車端套件只收錄 bundle.py 指定的 23 個公開檔案。0.9.13 至 0.9.17 共用監看程式，先以兩個配對模組的 SHA-256 區分 0.9.13，再以 `telemetry.py` 區分 0.9.14 至 0.9.17。0.9.20 至 0.9.23 以監看程式辨識，並核對配對模組與 `telemetry.py`。自行改過這些檔案的安裝會顯示為不支援的版本，不會被覆寫。更新支援 0.9.5、0.9.12、0.9.13、0.9.14、0.9.15、0.9.16、0.9.17、0.9.20、0.9.21、0.9.22，保留原有 credentials、enabled 和 options，僅在從 0.9.14 或更早版本更新時補上一次 `--gps`。手動回復上版會暫停自動更新。舊版仍可使用原有配對，要新增六碼配對請先更新車端。
