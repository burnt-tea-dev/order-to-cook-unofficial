# Order To Cook 0.1.75 送審摘要

截至 2026-12-03 香港時間，分支為 `codex/otc-parity-20261201`，起始 HEAD `75a1a08` 已合入 main `482791d`。以該 main 比對下列內容。這份 clone 的主線另有 `github/main` 指標，同樣指向 `482791d`。現有十個 `awaiting root review` 提交保留。`.git/index.lock` 無法在唯讀檔案系統建立，這輪修改與兩份審查文件都留在工作目錄。

BP 和 RP 皆為 `[0, 1, 75]`，npm 版本為 `0.1.75-alpha.1`。包 UUID、模組 UUID、原生 Script API 依賴維持。BP 指向同版 RP。`baseline.json` 記錄兩包完整檔案樹指紋，`release-history.json` 追加 `0.1.75`。這是一組本機候選來源，離正式封裝、引擎驗收與發行尚有步驟。

## 按還原計畫核對

| 項目 | 此分支的成果與主要檔案 | 本機自動檢查 | 客戶端還要看 |
| --- | --- | --- | --- |
| **T0 釘選 Java** | `9c58e77` 將 `e59e3dbcabe19b783d9adb933db5fcb8bc1e4642` 納入 `upstream/reference/{common,forge-1.20.1}`，以 `upstream/source.lock.json` 和 `upstream/reference/UPSTREAM.json` 記錄。 | Git 檔案清單有 143 個 `.java`（common 4、Forge 139），達到 ≥140。合規檢查另核對 344 個素材清冊引用。 | 無畫面變動。 |
| **T1 爐灶** | `1a88518` 的七槽面板只掛到符合標題和格數的原生容器。`tools/otc_assets/ui.py` 生成 `runtime/RP/ui/ordertocook_stove.json`。`appliances.js` 依既有進度更新 `cook_stage`，T7 把箭頭、火焰和點火動畫接到 `stove_visual`。舊通用容器畫面整份覆寫已退役。 | `stove-ui`、`stove`、`stove-controls`、`stove-fire`、`stove-ignition` 和資源檢查通過，桌面及觸控各有索引 0–6。 | 桌面及觸控開啟與移物，第三方七槽容器保持原先排法。核對箭頭、火焰和原生快捷移物。 |
| **T2 冰箱手持** | `5d02fd3` 從 Java 的 `display` 讀取變形，第一人稱左／右手皆用 0.4。`tools/otc_assets/fridge.py`、`runtime/RP/models/blocks/refrigerator_item.geo.json`。 | `test_appliance_geometry.py` 比對左右手與其他視角的變形值，通過。 | 雙手第一人稱、第三人稱、掉落、展示框比例與貼圖。 |
| **T3 冰箱門** | `5d02fd3` 將兩扇門和櫃身改由一個 `fridge_visual` 播放原作骨架動畫。`appliances.js`、`block_visual.js`、`fridge.py`。整合補回舊 `closing`、`frame`、`root_frame` 方塊狀態和值域，兩半仍各只有 4 條元件覆寫規則。 | `native-fridge` 和 `test_appliance_geometry.py` 通過，涵蓋設備載入、兩層貨品、復用持久顯示實體及生成結果。兩半的相容狀態沒有用來選幀。 | 兩門獨立、同時關門、回彈和反向，四向與區塊重入。用舊存檔核格子和非零幀值。Java 的透明門內食品陳列仍有缺口。 |
| **T4 騎姿** | `1beb81c` 把機車第三人稱騎姿搬入 OTC 的 `entities.js`、`player_poses.py`、`motorcycle_rider.animation.json`。從原作關鍵格轉到標準玩家骨，使用 `Player.playAnimation` 與停止條件。OTC 沒有玩家實體定義覆寫。 | `entities`、`test_motorcycle_mapping.py`、`test_appliance_geometry.py` 通過。驗到呼叫、停止與來源輪廓，第三方包未列入檢查。 | classic、slim、persona 各騎一次，核對座位前後、手腳、轉向、動作收尾。第一人稱眼位、車頭與雙手是已知缺口，跨包舊鉤子交由其 owner。 |
| **T5 坐、拍手、手洗** | `1beb81c` 用 Java 鍵格重產 `chair_clap_player.animation.json`、`handwashing_player.animation.json`，`entities.js`／`appliances.js` 接開始及停止。手臂用標準骨旋轉。 | `chair-parity`、`appliances` 和 `test_appliance_geometry.py` 通過，包含轉用原作時間點、標準骨與剛性四肢。 | 看第一、第三人稱雙臂及旁觀視角，核對空手、持物、三種皮膚和取消。 |
| **T6 餐盤** | `cdc6f97` 讓用餐和備餐共用 `food_plate_display`，以 `dining` 區別。永久餐盤由方塊顯示，原 `dining_plate` 實體只播短放盤動作。`dining.js`、`plate.py`、`legacy_dining_plate.json`。 | `dining`、`dine-in-takeout`、`asset-motion`、`test_dining_assets.py` 通過，涵蓋舊餐盤轉換、重複領取、破壞與髒盤數量。 | 完整吃一次，另測中途拿走、破壞、滿包、升級舊世界。看地面貼合、食物分段與殘渣。 |
| **T7 設備動畫** | `cb5fe6f` 用 `block_visual.js` 和 `equipment_visual.py` 串接原作洗碗機、印單機、放袋和爐灶骨架，設備 owner 同步起始／狀態。這四組 geometry 檔從 `482791d` 的 131 份降至 8 份（含各一個物品模型）。 | `dishwasher-preview`、`printer-motion`、`bag-motion`、`stove-ignition`、動畫 JSON 與生成資源檢查通過。 | 核對抽屜與門、出紙和收紙、落袋、點火和冷卻。區塊重入、拆機和雙人視角。 |
| **T8 Blockbench** | `7c1f979`、`de258fa` 將 Java 靜態模型接到 `tools/convert_blockbench_models.py`、`tools/blockbench_export.mjs` 與 `assets/blockbench/`。`models.py` 讀入匯出，餐盤、爐灶和水面等仍有各自原生整合。 | `test_appliance_geometry.py` 的旋轉、30 像素邊界、UV／材質與局部生成測試通過。作用中的 RP geometry 全部有包內識別碼引用。未重跑全量 Blockbench 匯出。 | 逐方塊從多面及斜角比較，持物與碰撞一起看。數量架、水槽及食物階段仍有多份有效 geometry，未全改成同一份模型切換骨骼。 |
| **T9 指令** | `7496e64` 加入原生 `/ordertocook:{neworder,newnpc,removenpc,rank,custommenu}`，`32d2261` 補 `/ordertocook:config`。`commands.js` 在 startup 註冊，寫世界的操作延後執行。 | `commands`、`delivery-config`、`script-event-namespaces` 和穩定 API 型別檢查通過。 | 核對專用伺服器的主機、管理員、一般玩家與主控台權限，錯參數和開發模式提示。Java `totlemoney` 聲望指令未移植。 |
| **T10 狀態** | `6cee45a` 在 `appliances.js` 將舊儲物實體改成只尋回、搬移與善後，新爐灶／冰箱用原生格。`store.js` 仍管理餐廳／設備進度。`settings.js` 擴充同一世界設定。全量搬進方塊 dynamic properties 未落地。 | `store`、`machine-timing`、`world-read-costs`、`native-fridge`、`stove` 和 `dining` 通過。既有壞資料保留、曾中斷遷移及重載由測試替身覆蓋。 | 由真 Bedrock 舊世界副本升級並重啟，特別看已放的袋、餐盤、冰箱、爐灶和等待中的訂單。 |
| **T11 參考畫面** | `5b61abe` 增加 `docs/reference/INDEX.md`、27 張 Java 影片畫面。`3c4af5e` 補 GUI 對照。根目錄 [CARY-CHECKLIST.md](CARY-CHECKLIST.md) 可直接使用。 | 參考檔案與 checklist 路徑已核對。影片片頭說明為 1.3.1，原始碼釘選的 source 記為 1.3.7a。 | 缺爐灶、冰箱、洗碗機、騎車第一人稱等 Java 操作畫面，表內註明待補拍。 |
| **TG 生成器拆分** | `e1e181b` 把 `tools/convert_assets.py` 大單檔拆成入口與 `tools/otc_assets/` 各功能模組，之後整合使用這個入口。 | 該提交記載拆分時輸出逐位元相同。本輪以四組 Python 資產測試驗局部產物，依作業範圍未重做 TG 全量位元比較。 | 無獨立畫面項。以各消費功能的畫面為準。 |

第 4 波額外整合 `b593b31`、`8c6dc80`、`f68a95c`、`900f5ca` 的五個餐廳畫面。`main.js`、`ui.js` 和 `tools/otc_assets/form_ui.py` 讓佈局只套到帶 OTC 標記的表單，存貨與交易仍由原有路徑處理。`32d2261` 的管理員世界設定和顧客外觀變化也在此分支。`288d4c7` 將跨包訊息按 `ordertocook`／`senluo` 分流，沒有預期的遊戲畫面變更。五個畫面均待焦點、觸控、按鈕索引及與普通表單共存的實機核對。[五個畫面與已知取捨](docs/reference/JAVA-GUI.md)

## 與 main 的檔案大小

以下是未壓縮的 `runtime/BP`、`runtime/RP` 原始檔加總。main 讀 Git blob 大小，候選讀工作目錄檔案大小。geometry 與動畫分別按 `.geo.json`、`.animation.json` 檔名計算，控制器另列。`validate_pack.py` 的 59 是 RP 動畫條目數。

| 項目 | main `482791d` | 0.1.75 工作目錄 | 變化 |
| --- | ---: | ---: | ---: |
| BP 原始檔 | 105 檔／990,812 B | 111 檔／805,882 B | −184,930 B（−18.7%） |
| RP 原始檔 | 545 檔／2,688,637 B | 268 檔／1,644,177 B | −1,044,460 B（−38.8%） |
| geometry（全在 RP） | 405 檔／1,803,579 B | 104 檔／732,637 B | −301 檔 |
| animation（全在 RP） | 6 檔／135,537 B | 12 檔／71,406 B | +6 檔，−64,131 B |
| 動畫控制器（RP） | 1 檔 | 6 檔 | +5 檔 |

冰箱（含物品及顯示實體）177 → 3。洗碗機 82 → 2，印單機 18 → 2，爐灶 20 → 2，放置外帶袋 11 → 2。計畫的約 89 份是早期估數，表中採實際 main 檔案。節省的是檔案大小，客戶端幀率和記憶體仍未量測。

## 玩家看得到的變更與 Java 錨點

以下 Java 檔都屬 `upstream/reference/forge-1.20.1`。行號對應固定的 `e59e3db`。機器效果的動畫時間以同版 `common` 中的 GeckoLib 動畫檔為另一半來源。

| 玩家看到的變更 | Java 檔案與行號 |
| --- | --- |
| 七槽爐灶排成三進、燃料、三出，火焰和箭頭顯示在機身。點火會播放原模型動作。 | `screen/StoveScreenHandler.java:32–46`、`screen/StoveScreen.java:24–31`、`block/entity/StoveBlockEntity.java:312` |
| 冰箱物品改取 Java 各視角的變形，左右手第一人稱的縮放值由 0.8 改為 0.4。放置後兩層門各自開關，櫃身只繪一次。 | `client/renderer/RefrigeratorGeoModel.java:14–26`、`block/entity/RefrigeratorBlockEntity.java:323、577–588`。比例值在 `common` 的 `models/block/refrigerator.json`。 |
| 第三人稱機車騎姿跟座位、移動和控制動作走。離開會收回。 | `vehicle/motorcycle/MotorcycleEntity.java:319`、`client/OrderToCookModClient.java:312–321` |
| 坐椅、拍手與手洗用原作時間點重做，空手時有第一人稱動作請求。 | `client/OrderToCookModClient.java:271、458、516`、`client/gecko/RiderAnimatable.java:24、89` |
| 菜上桌時先有盤蓋與放盤效果，接著露出食物並逐段吃完，最後留一盤可取。 | `block/entity/FoodPlateBlockEntity.java:62、134` |
| 洗碗機抽屜、印單機出紙和外帶袋放下改用連續動畫。 | `block/entity/DishwasherBlockEntity.java:146、287`、`block/entity/OrderMachineBlockEntity.java:844`、`block/entity/TakeoutBagBlockEntity.java:53` |
| 家具與物品改用 Blockbench 的匯出，目標是保持原外形、貼圖、選取和碰撞。 | `block/PlateShelfBlock.java:30、47–53`、`block/ShelfBlock.java:29、46–52`、`block/WashingTableBlock.java:37、116–122`。具體網格與 UV 來自 `common` 的 Java 模型 JSON。 |
| 打單機有五個候選格和右側操作。詳情、紙單、進行中清單由對應表單打開。 | `screen/OrderMachineScreen.java:49–95`、`block/entity/OrderMachineBlockEntity.java:257–264` |
| 菜單看板以 4×6 排列，提供菜品詳情、排序、換頁及加菜。外帶台可查庫存並選擇包袋或裝盤。 | `screen/BoardScreen.java:138`、`screen/TakeoutBoxScreen.java:22–45` |
| 餐廳排行可切換欄位，前三名獎牌跟利潤。潛行空手操作冰箱會開該層排序確認。 | `screen/RestaurantRankingScreen.java:18、46–49`、`screen/RefrigeratorScreen.java:32–37、71–73` |
| 管理員可打開世界設定，具權限玩家可刷新、召喚、清除顧客或登記菜品營養。開發指令須先開發模式。 | `command/ModCommands.java:29–84、253`、`config/ModConfig.java:10–80` |

畫面沿用 Java 佈局，但操作有 Bedrock 取捨。例如候選詳情點開再確認、看板用換頁、冰箱排序走確認表單、爐灶進度放到機身。顧客多皮膚從既有世界設定控制，Java 客戶端自訂皮膚上傳方式仍有缺口。顧客站姿和坐姿控制器與 main 相同，此輪修正的是過時的檢查。Java 來源為 `entity/CustomerEntity.java:274、444`。[已知差異](docs/PARITY.md)

## 舊世界怎樣接續

| 資料 | 更新方式 | 已核到的證據 |
| --- | --- | --- |
| 世界 `ordertocook:r:`、`s:`、`p:` 和其 `:part:` 分段，`ordertocook:settings` | 沿用原世界鍵和 BP UUID。舊單段 JSON 可讀，下一次正常儲存轉成現有分段格式。設定欄位在同一 JSON 擴充。缺省以既有預設讀入，格式損壞時保留原資料。 | `store` 測舊值、分段及寫入失敗回復。`delivery-config` 測原始設定、部分失敗及重載，`commands` 測設定和權限。 |
| 冰箱 `refrigerator`／`refrigerator_upper`、`half`／`open`／`closing`／`frame`／`root_frame` | 保留方塊 ID、舊狀態和值域。容器觀看者決定 `open` 和顯示實體的門姿態。重新載入後，沒有開櫃的那一半回到關門。舊幀值留在舊世界。遠古存檔中 `refrigerator` 的上半值仍由既有相容入口讀。舊 `ordertocook:storage` 的 `station_id`／`storage_anchor` 和設備記錄 `storageId` 延用，確認原生 27／54 格可用後，以 `Container.moveItem` 搬到對應空槽。搬完保存標記才清走空 helper。 | 定向重生只改兩半方塊定義。`test_appliance_geometry.py` 驗狀態與 4 條覆寫，`native-fridge` 驗 81 格搬移、metadata、目的槽衝突、斷點再試與重複呼叫。 |
| 爐灶槽位及舊 `lit`／`fire_frame`／`ignition_frame`／`ignition_frame_high`，新增 `cook_stage=0..8` | 七格原生物品與原有進度／燃料資料照讀。進度圖案從設備保存資料重新推算。顯示實體只收顯示用屬性。 | `stove` 驗舊記錄補欄後續煮和燃料，`stove-ignition` 驗動畫與續接，`stove-ui` 驗槽位。 |
| 用餐 `pendingDishes`、`ordertocook:food_tick:<token>`、`ordertocook:meal_token` 和 `dining_plate_block`／`dining_plate` | 保留世界紀錄、食用時計與識別值。舊 `dueAt` 在首次保存標為 v2，同單重複紀錄保留已領狀態，對合法餐盤移除 `visualEntityId`。載入舊盤後轉成 `food_plate_display` 加 `dining=true`，重建階段。舊顯示實體沿原 ID 載入時被清走。無法讀的紀錄保留。 | `dining` 測舊方塊及舊實體一輪轉換、舊期限、重複記錄、失敗回復和單次發髒盤。 |
| 其他設備、訂單、顧客及新顯示實體 | `ordertocook:machine_ticks:<id>`、訂單證明、`ordertocook:block_data`、顧客與座位的既有實體 ID 沿用。新設備實體使用 `ordertocook:visual_anchor` 認出所屬方塊，區塊載入重用同位置實體。外帶袋的 `bagMotion` 只補到既有設備記錄給顯示續播，物品仍在原生容器。 | `machine-canonical`、`portable-runtime`、`bag-motion`、`printer-motion` 與 `native-fridge` 驗保存、既有堆疊、取回和顯示復用。 |

模擬寫入和重載驗到上述合約。未以 Minecraft 舊世界驗證實際方塊狀態的解碼、原生庫存重啟和各份存檔在突然終止時的一致性。沿用 [原生容器的保存與多人限制](docs/NATIVE-CONTAINERS.md)。

## CI、清理與待確認

- **通過**。`npm ci --ignore-scripts --offline`，Node 22.23.4。`npm test`，18／18 檔。`npm run test:full`，59／59 檔。`npm run check`，TypeScript 與 234 個 JSON 無錯。CI scope 測試 9／9 並以 `482791d` 和分支 HEAD 得到 `full=true`。Python 資產檢查依序為設備 16／16、機車 9／9、用餐 3／3、指南語系 3／3，每項使用 600 秒限時。來源合規檢查通過，授權補充確認仍為既有待辦。
- **環境差異**。宿主以 Python 3.14.4、Pillow 12.1.1、NumPy 2.3.5 執行。CI 釘選 Python 3.12／Pillow 12.3.0。套件安裝遇到代理缺 SOCKS 依賴。完整工作流的 `npm run build`、封裝內容／SHA256SUMS／release tag 查驗和 artifact 上傳本次略過。`tests/check_release_policy.py` 實測需要 `dist/build-info.json`，待正式允許封裝時再跑。
- **已清理**。移除唯一依賴早已退役設備 HUD 模組的 `tests/equipment_inspection.test.js`，以及冰箱生成器掃除更早臨時幀模型的殘留路徑和舊玩家骨架用的 UV 裁切函式。`docs/validation` 在此 clone 從 `78b46fb` 起已退役，工作目錄無檔。`git grep` 無舊 Java cube 轉換識別、逐模型補丁和冰箱舊幀 geometry 參照。仍被實際使用的洗碗池、架子與餐盤狀態 geometry 保留。
- **模型與 API 待實機**。2.11.0 套件型別有 startup 的 `customCommandRegistry`、`BlockInventoryComponent`、`Entity.playAnimation`。原生容器要求 Upcoming Creator Features。Block 的腳本型別未提供目前 T10 規劃的方塊 dynamic property 讀寫，JSON 設定的 `dynamic_properties` 也不能單獨證實有可用腳本入口。26.60 真機仍要核對指令權限、開關容器事件、before-event 能否阻止原生視窗、觸控介面、Molang／動畫發送與 `stopExpression`。特別留意已開原生視窗撤權、第一人稱左臂與 persona、機車座位 Z 軸、Blockbench 逐面對照、顧客與設備同步。所有玩家畫面待驗。
- **文件與實作差異**。舊文字把首次開業當成立刻刷新，實際從保存進度計時，已修正 `docs/PARITY.md`。原容器文件描述門的逐幀 state 及爐火姿態由方塊送出，現有顯示實體接手，已修正 `docs/NATIVE-CONTAINERS.md`。計畫要求與 Grilling／TaCZ 共用玩家合成一起退役，這輪僅確認 OTC 自己的包。T10 的全量方塊 dynamic properties、T4 的第一人稱與共用包、T8 的全量重匯出及原生存檔重啟留待各自驗收。

## 本機改動的建議提交順序

| 建議提交訊息 | 檔案 | 行為 |
| --- | --- | --- |
| `Load runtime tests without nesting module source in import URLs` | `tests/main.harness.js` | 每份模組只寫一次到測試暫存目錄，避免測試載入時重複展開相依。遊戲行為不變。 |
| `Exercise naming and reprinting through the current machine screens` | `tests/restaurant-rename.test.js`、`tests/carried-order-alerts.test.js` | 使用現在的命名按鈕和「更多」入口，保留費用、回復和紙單旗標檢查。遊戲行為不變。 |
| `Check machine refresh timing and Java walk-in admission through current callbacks` | `tests/delivery-config.test.js`、`tests/machine-canonical.test.js`、`tests/walkin-admission.test.js` | 用實際方塊計時和互動回呼，移除舊的開業立即發單、地形不明時完全無候選、每 tick 寫盤的假設。現行備用地址仍由 `core` 測試涵蓋。遊戲行為不變。 |
| `Check the active customer and printer animation paths` | `tests/asset-motion.test.js`、`tests/menu-persistence.test.js` | 修合併殘括號，檢查站坐狀態和到點重新選動作，改看印單機顯示實體上的紙張狀態。遊戲行為不變。 |
| `Stub the current native inventory imports in food tests` | `tests/menu-identity.test.js`、`tests/senluo-food-fallback.test.js`、`tests/senluo-food.test.js` | 原生模組替身補上 `EquipmentSlot`，讓現有食品交易檢查可載入。遊戲行為不變。 |
| `Reject conflicting smoker recipes in the regression case` | `tests/smoking-recipes.test.js` | 重複配方 ID 或同原料不同成品才是現行拒絕條件，測試改送真正衝突的資料。遊戲行為不變。 |
| `Remove coverage for the retired equipment inspection HUD` | 刪除 `tests/equipment_inspection.test.js` | 模組和入口已由 `dc0c00b` 退役。移除失效測試。遊戲行為不變。 |
| `Keep saved refrigerator states while retiring frame-mesh generator remnants` | `tools/otc_assets/fridge.py`、兩個 `runtime/BP/blocks/refrigerator*.json`、`tests/test_appliance_geometry.py` | 保留舊存檔的狀態和值域，清理退役生成路徑和函式，動作照用同一顯示實體。新版操作與外觀設計不變。 |
| `Document the current appliance indicators and refresh flow` | `docs/PARITY.md`、`docs/NATIVE-CONTAINERS.md` | 說明開業計時、冰箱舊狀態和機身進度的實際行為。遊戲行為不變。 |
| `Freeze OTC 0.1.75 paired release identity for the parity review` | `baseline.json`、`release-history.json`、`package*.json`、BP／RP `manifest.json` | 追加新版本與兩包指紋，保持包 UUID 與 API 版本。玩法不變。 |

`REVIEW-SUMMARY.md` 和 `CARY-CHECKLIST.md` 只供本機審查，維持未追蹤。
