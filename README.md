# Order To Cook／下單了 — 非官方基岩版移植

[简体中文](README.zh-CN.md) · **繁體中文** · [English](README.en.md)

0.1.55 的分類、來源／菜單名稱和餐盤面整合記錄見 [CHANGELOG](CHANGELOG.md#0155-alpha1-local-integration-unpublished)。目前未發布來源的玩家動畫與遊戲驗收範圍見 [PARITY](docs/PARITY.md#玩家動作的來源與骨架)。

0.1.53-alpha.1 是本地、尚未發布的洗碗機顯示原型：四種外觀值保留真 0–16 批次與原盤片模型，減少宣告組合。舊 palette／同世界重啟尚未原生驗證，不能當作可安全升級的交付。[範圍](docs/PARITY.md#洗碗機顯示狀態本地原型0153尚未發布)。

0.1.52-alpha.1 讓打包沿 Java 在受阻台面上掉出完整袋子，保留原成品；裝盤仍需空位。沿原扣料、包材設定與訂單證明，已知掉落失敗會回復本次交易。來源回歸已過，尚未新增原生／客戶端結果。[規則與範圍](docs/PARITY.md#受阻台面的打包掉袋0152)。

0.1.51-alpha.1 來源補上已接外送單的壞地址恢復，保留原單、袋子證明、期限與已接報酬；同一袋僅在使用時更新自有座標行。未載入或已有顧客／anchor 的地址不搬移。規則與尚未原生驗證的界線見 [PARITY](docs/PARITY.md#已接外送單的壞地址恢復0151)。

0.1.48-alpha.1 是**已整合至 #75 合併後主線、尚未發布的候選**。修正小電驢 7 根靜態骨骼 X 旋轉符號及 41 個 box UV 鏡像配置，保留原貼圖與全部玩法、轉向／輪速行為。9 張原始共同編輯器圖支援有限靜態比對，不代表原生或動態車輛驗收。配對身份已凍結，套件綁定整合後的確切候選提交；來源再次變更時必須重新驗證並重建。[範圍、身份與限制](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.48-alpha.1/MOTORCYCLE_STATIC_MAPPING.md)。

0.1.47 候選補回冰箱共同根變形：上下門保持各自姿態，整座櫃體共用四個原關門 root 樣本；同時關門依 Java controller 順序由下門覆寫，包含中性樣本。也修正上半讀取例外時下半保留舊變形的問題，不更動庫存遷移保護。有限取樣、SRT 剪切近似、反向／STOP 與兩方塊非原子寫入仍有差異；已凍結新的配對身份但尚未發布，也不代表原生驗收。[來源、版本與驗證](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.47-alpha.1/FRIDGE_SHARED_ROOT.md)。

0.1.46 補回爐灶點火時原版骨骼的傾斜與伸縮：獨立20 tick倒數，19個來源姿態沿用每2 tick更新，不改燃料、烹飪或物品。這是有限取樣，並非Java連續動畫／封包／STOP復位完全等價。[來源、版本與驗證](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.46-alpha.1/STOVE_IGNITION.md)及[38張雲端Blockbench圖](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/visual-audio/blockbench-20261108/remaining-static/README.md)涵蓋灶台前後與家具／供應架／頭盔局部對照；原生透明材質、實際穿戴及客戶端仍未驗收。

0.1.45 來源候選補回洗碗檯原版 renderer 的水面，11 個盤數狀態保留原位置與貼圖；物品另用乾檯模型，不誤加世界水面。同步三語裝袋指南來源，避免重新生成資產時退回舊外送文字。[來源／測試](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.45-alpha.1/WASHING_WATER.md)及[16 張 Blockbench 前後圖](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/visual-audio/blockbench-20261108/washing-water/README.md)保留透明排序與原生物品顯示的未驗收界線，不代表 Java 100% 還原。

0.1.44 來源候選補上隨身紙單及堂食／外送包裹的具名期限提醒：剩 5 分鐘、1 分鐘及逾時各一次，不必選中物品；旗標隨實體物品保存，新打包物重新開始。沿用每 20 tick 檢查，一般背包最多 36 格，餐盤及世界容器不提醒。保留紀錄會排除已完成／取消／舊補印紙單；孤立包裹不能恢復已裁掉的歷史。保存與聊天非原子交易，CPU 成本另隨被引用餐廳的保留紀錄數增加，沒有原生效能或完整 Java 等價聲明。見[來源驗證、成本及適配界線](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.44-alpha.1/CARRIED_ORDER_ALERTS.md)。尚未發布，未做本輪原生／客戶端驗收。

0.1.43 補上餐廳命名收費：目前無自訂名稱免費，有名稱時每次確認收 1 單位目前實物貨幣，同名及清除也收費；清除後下次恢復免費。普通員工不可改名，保留本包店主／管理員權限。新舊存檔、portable 名稱狀態、原物品退款及已知舊名歧義見 [命名修復報告](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.43-alpha.1/RESTAURANT_RENAME.md)。僅來源／adapter 驗證，尚未發布，也未做本輪原生／客戶端驗收。

0.1.42 接上全域 `deliveryRate`（預設 `0.3`）：`0` 讓打單機只生成堂食候選，`1` 只生成外送。既有訂單與普通到店單不改類型；重新載入或部分餐廳設定保存失敗後，未來候選仍讀當前全域值。[管理入口與來源證據](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.42-alpha.1/DELIVERY_RATE.md)。

0.1.41 接上全域 `maxOrderMachinesWithin24`：預設／最低 `1`；`2` 允許附近兩台、阻擋第三台。原有各軸 [-24, +25] 放置盒、已登記／可讀取範圍、portable 完整物品取消與設備球形綁定維持。重設 `1` 只影響後續放置。來源／adapter 驗證不等於原生排序、效能或完整還原。[設定與證據](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.41-alpha.1/MACHINE_COUNT.md)。

0.1.40 接上全域 `countertopConsumeLeather`：預設 `true` 仍消耗一份包材；`false` 讓外送與明確選擇的堂食袋不需要包裝架，裝盤仍需乾淨餐盤。僅完成來源／adapter 驗證，未做原生／客戶端驗收。[行為與證據](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.40-alpha.1/LEATHER_CONFIG.md)。

0.1.39 修正新打單機的預設放置範圍：舊機器減新位置，各軸 [-24, +25] 含端點。設備半徑 24 的球形查找、portable 資料與既有密集餐廳保持不變；仍不探索未登記／未載入機器；目前候選另接上以下可調數量。僅有來源與 adapter 驗證，未做原生／客戶端驗收。[來源與界線](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.39-alpha.1/MACHINE_PLACEMENT.md)。

0.1.38 讓堂食可選擇打包帶走：普通點台及持票快捷仍預設裝盤；蹲下點台才開啟裝盤／打包選擇。打包只使用包材，不改訂單類型、期限、報酬或到店統計；交付後不產生用餐盤、髒盤或爆炸加成。此變更僅完成來源與原生 I/O doubles 回歸，未做客戶端／正式世界驗收。[範圍與證據](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.38-alpha.1/DINE_IN_TAKEOUT.md)。

0.1.37減少兩處多餘讀取：最近餐廳查找先排序再找到首間有效店即停止，洗碗機每次只做一輪視覺更新。沒有新增快取，權限與保存規則不變；這是來源呼叫數減量，不是原生MSPT／POI性能驗收。偶發視覺API失敗改在下次更新重試。見[讀取驗證](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.37-alpha.1/WORLD_READS.md)。

0.1.36在到店嘗試尚未建立實體、當下找不到可用已載入空椅時，只撤回此次新單，避免滿座或頭部受阻仍累積無顧客新單。舊待重試單、冷卻與同tick刷新保留；生成／清理結果不明仍走原流程，並非完整admission或POI性能修復。見[到店驗證](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.36-alpha.1/WALKIN_ADMISSION.md)。

0.1.35讓普通機器訂單顧客依固定Java的x升序、z升序、y降序，選首張合格的已註冊椅子；到店顧客仍隨機選空椅。保留載入、佔用與頭部空間保護，不等於完整生成還原或性能改善。見[普通選椅驗證](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.35-alpha.1/NORMAL_CHAIR_SCAN.md)。

0.1.34阻止到店顧客保存失敗、回滾後，機器計時器再次提交舊物件而復活訂單。保留一般生成失敗的待重試訂單與冷卻規則；這不是整個tick／原生世界交易保證，也不含POI性能或客戶端驗收。見[保存回歸](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.34-alpha.1/CANONICAL_COMMIT.md)。

0.1.33把到店生成／接單的椅子範圍統一為水平半徑24、高低±8，避免拒絕合法高差座位；到店顧客從通過佔用／頭部空間檢查的空椅等機率選取。冰箱球形範圍不變，沒有POI／性能改善或真人驗收聲明。見[座位驗證](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.33-alpha.1/CHAIR_PARITY.md)。

0.1.32補正選牌：有效綁定持續使用原牌；初選／失效重選依水平半徑24、高度±8、最高營養及距離。升級與收益另取附近單牌最高營養，不改已綁菜單的取菜來源。保留未載入與權限保護，未整合POI或做真人驗收。見[選牌規則驗證](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.32-alpha.1/BOARD_SELECTION.md)。

菜單換綁現在會即時保存，包括休息中、升級取消／失敗與空菜單刷新；已綁立牌暫未載入時保留原快照並延後相關操作，確認移除才清空。0.1.31仍使用穩定API，未修復POI性能或完成真人驗收。見[菜單持久化驗證](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.31-alpha.1/MENU_PERSISTENCE.md)。

目前來源補正設備先驗權再認領，以及操作台兩種供應架的每軸 ±5 立方範圍；冰箱仍使用原球形範圍。這是 stable API 修正，未整合 POI，亦不代表真人驗收完成。見 [0.1.30 驗證](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.30-alpha.1/STATION_BOUNDARIES.md)。

**目前來源版本見 [package.json](package.json)（未發布）：冰箱改為上 27／下 54 格原生容器，爐灶與操作台縮短操作流程，洗碗機補強批次存取。需要 Bedrock 26.60 與 Upcoming Creator Features。完整 Java 等價及真實客戶端驗收尚未完成。** [容器驗證（0.1.5）](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.5-alpha.1/CONTAINER_GUI.md) · [原生容器能力與限制](docs/NATIVE-CONTAINERS.md)

歷史 `0.1.2-alpha.3` 的限定客戶端紀錄含冰箱幾何、手洗粒子及進度灰字 FAIL，不能當作本版驗收結果：[歷史實機紀錄](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.2-alpha.3/client-20261101-linux-dot.md) · [按鈕可讀性修正](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/UNRELEASED-button-contrast.md)。

**目前來源的視覺／音效改動**：修正冰箱內壁與開關曲線、洗碗機變形及預覽、餐盤起始食物、顧客時序、打單機／外賣袋動畫，以及已確認的聲音和粒子差異。修正與可重現證據見 [VISUAL_AUDIO_PARITY.md](docs/VISUAL_AUDIO_PARITY.md)。已完成部分雲端 Blockbench 互動檢視，包含[顧客與設備抽樣](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/visual-audio/blockbench-20261108/README.md)及[餐盤、訂單機與袋子有限姿態](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/visual-audio/blockbench-20261108/stage-review/README.md)。全項視覺與 Java／Bedrock 客戶端畫面複驗仍未完成；這些證據不改寫上述歷史實測結果，也不代表完整一比一完成。


原作由 **breezeth** 製作：[CurseForge 官方頁面](https://www.curseforge.com/minecraft/mc-mods/order-to-cook) · [Java 原始碼](https://github.com/breezeth-CN/OrdertoCook)。本專案由 `casama233`／`burnt-tea-dev` 維護，保留上游 GPLv3、原作者署名及素材來源。補充素材範圍詢問尚未收到確認，現作非阻塞紀錄，不會因作者未回覆就停止功能開發；具體授權衝突仍須處理。

椅上喝彩已接入原生攻擊／挖掘動作：三秒雙臂片段、三次聲音，離座即停止。來源測試與原生模擬玩家場景通過；完整前臂、第一人稱及實際畫面仍未確認。見[實作與原生範圍](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.13-alpha.1/CHAIR_CLAP.md)。

用餐餐盤改為原生方塊，保留原作兩層碰撞、40個進食階段與放盤短動畫；舊餐盤記錄自動恢復，不覆蓋玩家佔位方塊。點擊提前收盤才中斷顧客，打破只落地一盤。原作本來沒有餐盤重力；選取框仍採外接長方體。見[實作與驗證範圍](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.15-alpha.1/NATIVE_PLATE.md)。

## 下載與安裝

本次變更不恢復先前撤下的舊封包、不建立正式 Release，也不將同版本的新來源假稱為已驗收的舊封包。歷史檔案狀態見 [artifacts/README.md](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/artifacts/README.md)。可由下方開發流程建置目前來源，輸出在 `dist/`；後續候選需標明自己的版本、commit、SHA-256 及實測範圍。

本地測試請使用可棄置世界，同時啟用對應的行為包與資源包。宣告最低目標為 **Bedrock 26.60（manifest：1.26.60）**，依賴穩定版 `@minecraft/server 2.11.0`、`@minecraft/server-ui 2.0.0`。**必須啟用 Upcoming Creator Features**，供冰箱使用原生方塊容器；不要求 Beta APIs 或 POI 實驗功能。版本依據見 [容器能力核對](docs/NATIVE-CONTAINERS.md)。這不是所有版本／裝置均已實測的聲明。首次加入會收到指南；也可用工作台合成指南及基本設備。

**指南書**：Order To Cook 沿用自己的 `ordertocook:guide`，不是 Cookery 內的章節，也不要求安裝 Cookery 才能閱讀。指南參照 Cookery 的三級分類，提供六大章、十三個主題組與二十六篇教程，包含圖示、上一頁／下一頁、返回目錄及繁中／簡中／英文。既有物品與合成配方不變；基岩版仍以原生表單呈現，並非直接複製 Cookery 書本外觀。圖示來源與目前客戶端觀察範圍見 [獨立指南結構](docs/GUIDEBOOK.md)。

原作者補充確認不再是全面發布門檻；原署名、GPL、對應源碼、來源雜湊與實際品質檢查仍保留。證據及政策見 [素材登記](docs/ASSET_LICENSE_REGISTER.md)、[第三方聲明](THIRD_PARTY_NOTICES.md) 與 [發布檢查](docs/RELEASE_COMPLIANCE.md)。本作品不代表原作者或 Mojang/Microsoft 背書。

### 升級到 0.1.5-alpha.1（未發布來源）

先備份整個世界，在 Bedrock 26.60 測試副本啟用 Upcoming Creator Features，確認 BP／RP 均為 **0.1.5**。兩包保留原 UUID，不要同時啟用新舊副本。舊冰箱的 81 格實體庫存由設備服務逐槽移入上下原生容器；未載入或無法安全搬移時會等待，期間不能開櫃或供操作台取料。不要手動刪除舊儲物實體。回退須使用升級前的完整備份；遷移與實測邊界見 [容器說明](docs/NATIVE-CONTAINERS.md)。

### 歷史：0.1.2-alpha.2／alpha.1 升級到 alpha.3

以下僅記錄舊版流程：先備份整個世界，再匯入 alpha.3，確認 BP／RP 均為 0.1.2；兩包 UUID 保持不變。alpha.2 → alpha.3 的真實世界升級需由 dot 按交接手冊驗收，不能沿用其他版本測試結果。

個人進度從本功能開始記錄的交單結算起算。舊餐廳營業額沒有交餐玩家歸屬，不會自動當作店主或員工的歷史個人收入；餐廳既有等級、訂單、庫存與營業額仍使用原存檔。從 alpha.1 升級也包含 alpha.2 的持續髒盤行為，已完成訂單歷史不會憑空補發餐盤。需要回退時使用升級前的完整備份。

## 生存開店流程

1. **建立餐廳。** 合成並放置打單機、菜單立牌、操作台、包裝架、餐盤架、椅子及洗碗池。新放置會計算已登記、目前可讀取的其他機器，不分擁有者；「舊位置減新位置」的 X／Y／Z 都在 **[-24, +25]** 內（含邊界）便計入，數量達全域 `maxOrderMachinesWithin24`（預設／最低 `1`）時取消。任一軸相隔 26 格即可排除該台，斜向超過 24 格並不保證可放。設備綁定仍找 **半徑 24 格球形** 內最近餐廳；既有密集餐廳不刪除或遷移。未登記／未載入機器的探索仍未實作。[設定與驗證](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.41-alpha.1/MACHINE_COUNT.md)。
2. **設定菜單。** 點擊立牌開啟菜單管理，再從背包選擇食品或飲品加入；不消耗物品。每種菜只算一份營養，不按背包中的堆疊數量計算。
3. **補充物資。** 預設包材設定下用皮革補包裝架；用乾淨餐盤補餐盤架。兩架要在操作台 **5 格內**；操作台、椅子及相關冰箱在餐廳附近 **24 格內**。
4. **開始營業並接單。** 水平 24 格、上下 8 格內放椅子，點打單機開始營業，等待候選刷新再選一張；開業不立即贈單。接下打單機的一單後，同輪其他候選會消失；到店顧客的單獨訂單保留。自動到店客另按等級抽機率，見[來單節奏與條件](docs/UPSTREAM_RULES.md#來客與來單節奏)；這是 2026-11-10 未發布來源修正，尚未部署或觀察遊戲結果。
5. **準備成品食品。** 將訂單要求的食物放在背包或可使用的附近冰箱。手持有效訂單點操作台可直接裝盤／打包；空手點台可在同一頁查看菜名、數量與缺料。**操作台不是自動合成整道菜的機器**，它消耗的是已做好的食品。
6. **取成品交付。** 保持操作台上方空置；完成的盤子／包裹會擺在台上。點擊取走，拿在手上點擊相應顧客。蹲下擺放再取回會[保留整件成品資料](docs/PARITY.md#未交付的展示餐點)。外送包裹與訂單可顯示目的地及方向。
7. **收款、收盤與洗碗。** 完成訂單取得 oTc 幣及可能的小費。堂食餐點約 5 秒吃完，髒盤會保留在桌前；店主或員工點擊餐盤或下方桌面收取，再放進洗碗池，空手點擊開始並保持望著池子 4 秒。把乾淨盤補回餐盤架後可再次使用。同一桌前的舊盤須先收好才能交下一餐。
8. **擴建。** 用金幣升級餐廳、在打單機內買設備。工具箱可把兩格高的空木桶升為冰箱、空煙燻爐升為三槽爐灶、沒有盤子的洗碗池升為洗碗機。

普通單 **30 分鐘**、加急單 **10 分鐘**，從生成時計時。打單機預設累計 **10 分鐘營業運作時間**刷新，暫停／區域停止運作／關服時停計並保存餘時；餐廳最高 **8 級**。訂單期限按世界總tick計算：關服不倒數，伺服器運行時離開區域仍會到期。顧客反應、餐盤食品及廚電則只在原生區域模擬時累計tick，保存重開不補算關服時間。

> 預設立牌只有四道菜；40 種原版食品總營養為 159，只靠原版表最多升至 Lv.3。未發布來源加入 67 種正營養森羅食品及 72 種零營養飲品，完整目錄營養合計 490，可支持 Lv.7，仍不足原版 Lv.8 的 600。喜糖活動已結束，排除後為 470；其他取得限制見 [食品目錄](docs/FOOD-CATALOG.md)。飲品不增加營養，升級門檻維持原值。

## 廚電操作（0.1.5-alpha.1）

| 設備 | 操作方式 |
| --- | --- |
| 冰箱 | 點上半或下半，直接開啟 27 格或 54 格原生容器；使用 Bedrock 本身的格子移動操作，沒有翻頁式儲物選單。 |
| 爐灶 | 點擊開原生七槽容器：三格原料、一格燃料、三格成品。首次認領後若提示再點，按提示重新開啟。 |
| 洗碗機 | 沿用持髒盤點擊、從背包裝入最多 16 盤的批次操作；洗好後騰空雙手點擊取出整批。背包放不下時留在機內。 |
| 操作台 | 手持有效訂單直接處理該單；空手在同頁選可製作訂單或查看缺料。台上成品仍須點取，再交給對應顧客。 |

爐灶關閉原生容器、操作台關閉表單即退出；再次開啟會取得最新狀態。鍵鼠、觸控與手把沿用原生容器／表單的輸入方式，三種裝置的實際體驗仍需客戶端驗收。

## 本版包含什麼

| 系統 | 本版可執行內容 |
| --- | --- |
| 訂單 | 普通／堂食／外送／加急／遠距／到店訂單；五種品質；候選互斥、逾時、取消、打包、交付和防重複領款 |
| 經營 | Lv.0–8、原版升級成本與營養門檻、營養及等級報酬倍率、小費、實物幣面額及找零、餐廳排行 |
| 個人進度 | 原作 11 條均已接線；首單、加急、遠距、100／1000／10000 結算、設備升級、八星、金牌餐廳與吃完逾時包裹；跨店累積與持久對帳 |
| 設備提示 | 未發布來源已移除自加的設備視線讀數；手洗回饋、外送導航與互動後訊息保留，見[適配界線](docs/RUNTIME_ADAPTATIONS.md#設備準星資訊與個人進度) |
| 菜單 | 每牌最多 150 道不消耗物品的範本；40 種原版食品、67 種可選森羅食品、72 種零營養飲品、自動供應介面及原有管理員覆寫；同菜的呈現／品質別名合併 |
| 操作台 | 背包與允許使用的 24 格內冰箱取料，5 格內供應架耗材；持單直接裝盤／打包、同頁顯示可製作／缺料，原生盤／袋擺放及取回 |
| 餐盤 | 原放盤食物及 0.5 秒動畫、十種餐點逐段吃完、持續髒盤、店主／員工收盤、提前收盤中斷、手動及自動清洗 |
| 廚電 | 上 27／下 54 格原生冰箱、上下門各自播放原作動畫；爐灶原生七槽容器；最多 16 盤及 82 姿態的洗碗機，批次存取錯誤回退；工具箱升級 |
| 列印及包裝外觀 | 完整原打單機 Geo、16 個列印姿態及待取紙張；外賣袋使用原放置材質和 11 姿態短動畫 |
| 顧客 | 兩套原版外觀、四種閒置變體、七個出場／取餐／用餐動作；普通無椅站立、到店需椅；原作普通坐席顧客的驚喜反應與加賞 |
| 小電驢 | 原車模型、四種染色、原生騎乘、54 格保溫箱、鳴笛、燈面發光、遙控器與回收 |
| 多人 | 餐廳店主／員工、供應來源權限、腳本操作返回後重新驗權、跨重啟存檔；已開原生冰箱無法即時強制關閉，詳見下方限制 |
| 素材 | 原始貼圖／聲音，以及生成的方塊、物品、實體、模型與動畫；詳見[來源清單](docs/ASSET_PROVENANCE.md)，實際資源量由pack檢查輸出 |

「資源存在」和「完整原版動畫已由玩法驅動」是不同狀態。請參閱 [完整還原對照與缺口](docs/PARITY.md)、[視覺素材來源](docs/ASSET_PROVENANCE.md) 和 [實體／廚電適配說明](docs/RUNTIME_ADAPTATIONS.md)。

## 明確的改編與未完成項

- 冰箱與爐灶使用真實原生容器；爐灶加掛專用七槽面板，方塊正面顯示燃燒與八段烹調進度。逐槽放入限制仍缺，畫面仍待真實客戶端驗收。操作台沿用直接操作及單頁表單。
- 蹲下空手點擊冰箱上／下層可整理目前那層：同資料合併，依原先出現順序收攏；保留名稱與 metadata。原生堆疊上限不變，仍無食品限定與每格 128 件。
- 洗碗機持髒盤準星預覽已接線，由合資格玩家共用方塊姿態；Java 是每客戶端獨立預覽。外賣袋放置動畫在卸載時暫停，打單機重啟後恢復待取紙張；實機播放節奏仍待比對。
- 洗碗檯 0–10 盤補入原 renderer 的半透明水面，物品另保留乾檯。全方塊 blend 的排序、背面與盤子遮擋仍須原生畫面驗收，見[水面來源及測試](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/UNRELEASED-washingtable-water.md)。
- 立牌／打單機的掉落物已帶菜單及原店主／等級／統計等持久資料；Bedrock記錄仍按放置座標識別，不等於Java數字機器ID。見 [原生資料證據](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.10-alpha.1/PORTABLE_NATIVE.md)。
- 26.60 沒有可用的原生容器強制關閉 API：撤權後不能保證立即終止已開的冰箱介面。新開入口的 before-event 取消是否能攔截原生視窗仍待真 Player 驗收；不能把目前冰箱當作已驗證的私人保險箱。詳見 [權限界線](docs/NATIVE-CONTAINERS.md)。
- 核對源碼後確認原作顧客也是直接生成，並非進門尋路。普通堂食優先安排 24 格內的椅子，無椅才在 5 格內站立；到店顧客必須有椅子。七位彩蛋人物的姓名、身份、小費與反應已接線；後續未版本化來源加入七個官方 UUID 的皮膚快照、模型及自訂皮膚生成／開關，見 [顧客皮膚](docs/CUSTOMER_SKINS.md)。尚未部署或觀察；非即時線上皮膚更新，女僕聯動仍未完成。
- 一般坐席堂食顧客有原作 10% 驚喜反應及 `1–4＋餐廳等級` 加賞；加賞在約6秒動畫結束後支付；提前收盤會中斷原生查詢順序中的第一位附近進食者，取消該人的待付加賞，可能影響另一桌。第5秒後取髒盤及打破餐盤不取消。離線者不補發個人幣，餐廳仍計入加賞。同位置的舊盘需先收走，Java 則會替換並掉落舊盘。
- 安坐、拍手、手洗和騎乘由原作關鍵格轉成基岩版標準玩家骨骼。空手左臂、合掌與握把位置、離開後回到原姿勢等仍待客戶端核對。見[玩家動作](docs/PARITY.md#玩家動作的來源與骨架)。
- 小電驢採基岩原生載具物理；跳躍鍵／控制面板鳴笛。燈面會發光，沒有照亮周圍地形的動態投射光。
- 爐灶保留 9 條原版煙燻配方，安裝有效物品後再接入煙火的烤雞翅、烤番薯；其他供應商可用明確的煙燻配方介面接入。三路共用 200 tick，支援實際產量及成品堵塞。調酒、烤串、炒鍋仍用原設備；食品目錄不會自動變成爐灶配方。詳見 [配方對照與供應契約](docs/STOVE-RECIPES.md)。
- 爐灶點火已接入來源骨骼的晃動與縮放：20 tick 獨立倒數選擇有限姿態，沿既有每 2 tick 服務更新。這不是連續 Java／原生客戶端等價；[來源驗證與限制](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/stove-ignition/README.md)。
- Jade 是 Java 的可選相容層；本版不再以常駐設備 action bar 代替它，見[設備提示來源](docs/RUNTIME_ADAPTATIONS.md#設備準星資訊與個人進度)。SDM Currency、Touhou Little Maid、Aeronautics／Sable 等 API 沒有直接移植，可以設定已安裝的基岩貨幣物品及註冊特殊食品。
- 個人進度是包內清單與通知，不解鎖 Xbox 官方成就、不額外給幣。逾時包裹長按空氣食用，吃完才解鎖，不增加飽食度。
- 本版增加基本設備合成及商店取得途徑，避免生存開局無法取得第一批設備。商店價格屬首版適配值。

## 菜單與食品變體（未發布來源修正）

已有 `senluo.public.food.v1` 公開 `nativeVariant` 的可識別食品，現在按物品 ID＋變體建立菜品及訂單；備料只扣相符變體，缺料會標明所缺變體。熱度、品質、調味不被當成新菜或報酬倍率。沒有公開變體的舊菜單／訂單仍維持 ID 匹配；通用菜品與同 ID 的指定變體不能重複列入菜單，要改用指定變體須先移除通用菜品。

菜名和營養固定在登記時；修改虛擬營養設定不再暗中改寫已有菜單及已接訂單，需移除並重新登記才採用新設定。從背包選菜後會重新檢查原物品，避免表單開啟期間被移走／換料仍登記成功。

食品目錄已接入煙火 59 種、酒館 4 種葡萄及世界名酒 4 種甜點；秘製串、串盤、花椒按 Java 基礎營養各計 1。飲品另有酒館 45 款、世界名酒 27 款，涵蓋 282 個實際 ID；以明示的 Bedrock 擴充允許營養 0 的飲品進入菜單與訂單，沿用既有基本服務報酬。森羅共 139 種菜品／425 個實際 ID，可從菜單管理畫面選取背包中的食品登記，呈現／品質別名隨訂單保存，舊菜單及訂單保留原匹配規則。其他 Addon 可用 [食品供應介面](docs/FOOD-PROVIDERS.md) 自動登記；V1 本身不提供營養。完整 ID、花椒手持食用缺口及取得限制見 [食品目錄](docs/FOOD-CATALOG.md)，執行結果見 [本輪驗證](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/UNRELEASED-food-catalog.md)。

## 個人進度與設備資訊

使用指南選「個人進度」，或在可管理的打單機表單開啟同名入口。11 條清單可點開條件；詳情可以返回清單，關閉回遊戲。成功交單的結算金額（含小費與驚喜加賞）算在**實際交餐玩家**，跨店累計，花掉或撿起金幣不會改變該數字。

金牌餐廳按原作程式逐維度判定：同一玩家在同一維度擁有至少 4 間仍放置的餐廳，其中一間收益並列或獨占該維度第一。休息及區塊未載入的店仍算；已確認被拆的店不算。0 收益並列有效，跨維度 2＋2 間不等於 4 間。完整條件與來源見 [PROGRESSION.md](docs/PROGRESSION.md)。

看向 6 格內可使用的設備，HUD 顯示實際盤數、包材、洗碗 phase、冰箱分區占用槽位或爐灶進度。冰箱上層 27、下層 54 格。只看設備不建立庫存或搬動物品。第一行優先手洗進度；第二行保留主手有效外送票據／包裹的導航。手洗需雙手空，完成後重新持外送物品即可恢復導航。

## 已做的驗證與界線

- `0.1.6-alpha.1` 視覺／音效候選的 [本輪重測](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.6-alpha.1/VISUAL_RETEST.md) 記錄 354 項 Node、16 項 Python，以及 BDS 1.26.60.6 首輪 138／138、重啟 15／15；兩輪內容錯誤為零。離線對照圖及原生服務端結果不等於客戶端畫面驗收。
- 歷史 alpha.3 有 **254 項**自動化測試；後續來源新增的測試以相應 commit 的 CI 結果為準。
- `npm run check` 執行官方 stable `@minecraft/server 2.11.0`／`@minecraft/server-ui 2.0.0` 型別檢查及 JSON／geometry／動畫／圖標／recipe／custom component 驗證。
- `npm run build` 建置 BP、RP、整合包及雜湊。一般驗證工作流程不發布封包；候選流程另行核對生成檔。
- alpha.3 已有 [2026-11-01 限定客戶端紀錄](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.2-alpha.3/client-20261101-linux-dot.md)，包含限定通過及三項 FAIL；不是整份驗收表通過。新來源修正必須使用新候選重測。
- 歷史 alpha.2 的 127／15／12 原生斷言只適用其原始 runtime 指紋。鍵鼠、觸控、手把、真雙人、RP 畫面與表單不能由 CI 代填通過。

本輪 0.1.5-alpha.1 的執行結果、指紋及待驗項目見 [CONTAINER_GUI.md](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.5-alpha.1/CONTAINER_GUI.md)。[VALIDATION.md](docs/VALIDATION.md) 保留歷史版本證據；舊 [DOT_HANDOFF.md](docs/DOT_HANDOFF.md) 與 [REMAINING-SINGLEPLAYER.md](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.2-alpha.3/REMAINING-SINGLEPLAYER.md) 不代表本輪已通過。

已保存的個人帳簿可在 profile 暫時寫入失敗後補同步；升級操作也會重試進度，不再扣款或重做升級。拆店前需完成個人帳簿對帳，待確認的設備操作事件則在正常拆除前保存。

存檔與原生物品欄不是同一個原子交易。收盤先保存已領取標記，防止重試或正常重啟後重領；若剛好在保存標記後、寫入物品欄前強制終止程序，可能少一個盤子。已知同步寫入錯誤有回復處理，但不宣稱任意崩潰時刻都能零損失。

## 管理員設定及相容

只有創造模式玩家、具有 `otc_admin` 標籤的玩家或伺服器端指令可更改全域設定。伺服器主控台沒有玩家時不能發放個人套組。

```mcfunction
/tag @s add otc_admin
/scriptevent ordertocook:kit
/scriptevent ordertocook:refresh
```

`kit` 是測試套組，`refresh` 是 24 格內打單機的測試刷新；**正常生存開店不需要它們**。

### 原生管理指令

先由伺服器端執行 `/scriptevent ordertocook:config {"devMode":true}` 開啟開發模式。測試完可將 `true` 改成 `false` 關閉。使用主機玩家執行這項設定時，也要符合上方原有的設定權限。

| 指令 | 用途 | 權限 |
| --- | --- | --- |
| `/ordertocook:config` | 開啟本世界的餐廳設定。選類別後可修改及儲存，也可直接關閉表單取消。 | 具 `Admin` 權限的玩家。開發模式限 `Host`。 |
| `/ordertocook:rank` | 以文字顯示目前維度的餐廳統計，最多 30 間。 | `Host`，須開啟開發模式。 |
| `/ordertocook:neworder` | 刷新最近打單機的候選訂單。 | 具 `Host` 權限的玩家，須開啟開發模式。 |
| `/ordertocook:newnpc [caidan]` | 在最近打單機的空椅召喚到店顧客。填 `caidan` 可指定彩蛋顧客。 | 具 `Host` 權限的玩家，須開啟開發模式。 |
| `/ordertocook:removenpc` | 移除附近 12 格內的顧客及座位，保留訂單。 | 具 `Host` 權限的玩家，須開啟開發模式。 |
| `/ordertocook:custommenu <hand\|inventory> <營養值>` | 設定主手或整個物品欄的菜單營養值。物品留在原處。 | 具 `Admin` 權限的玩家。 |

`custommenu` 沿用 1 到 10000 的整數範圍和 150 種食品設定的上限。指令允許的玩家與 Java 的差異，以及排行的資料限制，見 [Java 同等性紀錄](docs/PARITY.md#原生管理指令)。

餐廳設定分為打單機與到店顧客、訂單種類、貨幣與報酬、顧客外觀與小費、包裝與開發模式。表單用目前的世界設定填值，新世界用 Java 預設值。原有 `/scriptevent ordertocook:config` 指令仍可使用。支援範圍見 [全域設定表單](docs/PARITY.md#全域設定表單)，加裝圖片見 [自訂顧客皮膚](docs/CUSTOMER_SKINS.md#custom-skins)。

已接入目錄或供應介面的食品會自動識別。管理員若要覆寫其他已安裝食品的明確營養值，仍可使用原指令：

```mcfunction
/scriptevent ordertocook:food {"typeId":"example:your_dish","nutrition":12,"label":"你的料理"}
/scriptevent ordertocook:config {"currencyItem":"minecraft:emerald"}
/scriptevent ordertocook:config {"currencyItem":""}
```

`example:your_dish` 是說明用佔位 ID，必須替換成真的已安裝物品。空貨幣 ID 恢復 oTc 幣。自訂貨幣每件視為 1 單位；更改只影響之後的付款，不會把已持有的舊貨幣自動兌換。

管理員可設定**本世界所有後續放置**的全域機器數量：

```mcfunction
/scriptevent ordertocook:config {"maxOrderMachinesWithin24":2}
/scriptevent ordertocook:config {"maxOrderMachinesWithin24":1}
```

Server 事件、創造模式與 `otc_admin` 玩家可使用。只接受 signed 32-bit 範圍 `-2147483648..2147483647` 的 JSON 整數；小於 `1` 一律保存／生效為 `1`，不是無上限。舊存檔缺值或欄位無效時使用 `1`，載入不自動改寫文件。設定 `2` 時可在另一台合格機器旁放置，但已有兩台便阻擋。每次讀取最新全域值，不看店主或 portable 快照。重設 `1` 不刪除、遷移或停用密集舊餐廳；只改數量的指令也不重寫餐廳記錄。共用設備仍在原球形範圍找最近餐廳，密集佈局可能改變控制設備的餐廳。[保存、探索與原生排序界線](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.41-alpha.1/MACHINE_COUNT.md)。

管理員可切換**本世界所有餐廳**的皮革消耗：

```mcfunction
/scriptevent ordertocook:config {"countertopConsumeLeather":false}
/scriptevent ordertocook:config {"countertopConsumeLeather":true}
```

只接受 JSON 布林值。Java 預設為 `true`；舊存檔缺欄位或欄位型別錯誤時安全使用預設，不自動改寫存檔。`false` 讓外送與明確選擇的堂食袋完全跳過包裝架；不改既有架子庫存或成品，裝盤仍需並消耗乾淨盤。設定跨 worldLoad 保留，選單關閉後製作時會重讀最新值。設定文件損壞時停止初始化而不清除資料。這是全域設定，不是附近餐廳選項。[範圍與保存界線](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.40-alpha.1/LEATHER_CONFIG.md)。

管理員可設定**全世界餐廳未來打單機候選單**的配送機率：

```mcfunction
/scriptevent ordertocook:config {"deliveryRate":0}
/scriptevent ordertocook:config {"deliveryRate":1}
/scriptevent ordertocook:config {"deliveryRate":0.3}
```

只接受 `0..1` 的有限 JSON 數字，不轉換字串／布林值；最後一條重設 Java 預設。Server／創造模式／`otc_admin` 權限不變。這是 Bedrock 沿用的管理事件入口；Java 已核對的入口是啟動時載入全域設定檔，不是玩家 GUI 或已驗證的即時檔案重載。舊存檔缺值／無效欄位使用 `0.3`，不自動改寫原始文件；損壞文件保留並停止初始化。

設定跨 worldLoad 保留，既有、新放、portable 還原機器的管理員刷新及原生 tick 刷新都使用當前全域值；首次開業沿原計時等待，不即時生成。設定本身不重抽或重定型候選／已接／已備妥／已完成單，不改 proof、期限、承載物；普通到店單仍是堂食。全域提交後若某餐廳保存失敗，提交不撤銷，舊餐廳快照也不能控制下次生成。寫入前失敗或靜默未寫不改即時設定；寫入後例外／讀回失敗可能令存檔比記憶體新，直到重載才生效。這不是所有設定傳播的原子交易。[證據與界線](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.42-alpha.1/DELIVERY_RATE.md)。

測試刷新間隔及門檻也可調整，例如：

```mcfunction
/scriptevent ordertocook:config {"refreshSeconds":30,"upgradeNutrition":[0,25,40,60,80,100,120,140,159]}
```

上例**會偏離原版平衡**。原版門檻為 `[0,40,80,120,160,200,300,400,600]`，刷新 600 秒。烹調對應擴充入口見 `SMOKING_RECIPES`、`FUEL_TICKS` 及 [RUNTIME_ADAPTATIONS.md](docs/RUNTIME_ADAPTATIONS.md)。

## 開發與重現

需求：Node.js 22+、Python 3.12+。已生成的資源納入版本控制，正常建置不需要下載原作或安裝美術工具。

```sh
npm ci
npm run verify
python3 tools/check_compliance.py
```

`npm run verify` 預設執行訂單／付款、物品交付、容器保存及實際互動 owner 的核心測試，再做型別、可載入 JSON／資源連結與建置檢查。常設檔案由 [tools/run_tests.mjs](tools/run_tests.mjs) 選定，原模型、像素、逐資產與其他完整回歸全部保留：

```sh
npm test -- tests/delivery-recovery.test.js   # 只跑本次受影響的檔案，可列多檔
npm test -- --full                           # 全部既有 JavaScript 測試
npm run verify:full                          # 全部 JS、型別／資源與建置
```

普通 PR／main 使用核心檢查；CI 仍依 [tools/ci_scope.py](tools/ci_scope.py) 略過已確認的純說明改動，並保留打包、署名、素材來源與發布規則檢查。手動執行 [build.yml](.github/workflows/build.yml) 並勾選 `full_validation`，或推送版本 tag，才執行完整 JS 及原有模型／指南／雙 native 幾何來源矩陣。明確的 `bedrock/**` 候選分支仍走完整檢查。修改特定模型或轉換器時，另執行對應既有測試或完整手動入口；普通驗證不冒稱已重現所有素材。

輸出位於 `dist/`，包含 `.mcaddon`、獨立 `.mcpack`、`SHA256SUMS.txt` 及 runtime 指紋。若修改來源模型或轉換器：

```sh
python3 -m pip install Pillow==12.3.0
python3 tools/convert_assets.py
npm run verify
```

轉換器預設使用 `upstream/reference/` 的固定來源子集，也可用 `--source /path/to/full/OrdertoCook` 指定完整上游 checkout。固定基準記錄於 [upstream/source.lock.json](upstream/source.lock.json)。

原生服務端測試需要從 [Minecraft 官方網站](https://www.minecraft.net/en-us/download/server/bedrock) 自行取得 Linux BDS，解壓到**沒有其他世界的獨立測試目錄**：

```sh
python3 tools/bedrock_smoke.py --server-dir /path/to/disposable-bds --mode initial
python3 tools/bedrock_smoke.py --server-dir /path/to/disposable-bds --mode reload
```

探針不隨正式安裝包啟用；它只會被測試工具注入一次性的測試副本。

## 原作版本與授權

固定比對記錄中的 CurseForge 公開版是 **1.3.6**；選取的 GitHub 固定提交 `e59e3db` 的 Forge 版本欄位為 **1.3.7a**，兩者沒有混稱為同一版。規則及來源行號見 [UPSTREAM_RULES.md](docs/UPSTREAM_RULES.md)。

本移植程式標示 **GPL-3.0-only**。完整授權見 [LICENSE](LICENSE)，原作署名、修改說明及素材範圍紀錄見 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。不分發原版 Java JAR。
