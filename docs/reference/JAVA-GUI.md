# 五個餐廳介面的 Java 對照

座標以各自面板的左上角為原點，單位是介面的像素。Java 基準是已釘選的 Forge 1.20.1 原始碼 `e59e3db`。基岩版位置來自 [介面生成器](../../tools/otc_assets/form_ui.py)。這份表是來源對照，遊戲中的位置、點擊和焦點仍待查驗。[作者影片畫面索引](INDEX.md)

五個畫面使用穩定版 `@minecraft/server-ui 2.0.0` 的 ActionForm。表單能傳文字和資源包圖示，玩家的選擇以按鈕索引回傳。排列與貼圖由 JSON UI 處理，只有帶本包畫面標記的 ActionForm 套用。冰箱的真實物品仍由 `@minecraft/server 2.11.0` 原生容器讀寫，並沿用 Upcoming Creator Features。 [Mojang 26.60 原版表單](https://github.com/Mojang/bedrock-samples/blob/v1.26.60.5/resource_pack/ui/server_form.json) · [原生容器](../NATIVE-CONTAINERS.md)

## 打單機

| 元素 | Java 位置與操作 | 基岩版位置與操作 |
| --- | --- | --- |
| 底圖、計時、等級 | `order_machine` 176×166。倒數位於 (8, 6)，提示在下一行，等級靠右；有效等級較低時下方另顯示紅字。 | 保留上半底圖以及左右分欄，餐廳名稱放在候選列下方。表單開啟時讀取倒數，留在同一畫面時暫不更新。 |
| 五個候選格 | (8, 35) 起，每隔 36 像素一格；指向訂單可看詳情，取走即接單。 | 五個同間距點按格覆蓋原底圖格位。點候選可看菜品、時間、目的地和收益，再確認接單；空格無動作。 |
| 右邊操作 | 由上至下為「升級、營業／休息、排行、餐廳命名」；滿級隱藏升級。 | 保留順序與滿級條件。命名用基岩版文字輸入表單。額外的進行中訂單、設備商店、員工設定、進度、指南和餐廳類型集中在下方「更多」。 |
| 背包格 | 在面板下半部，可接走實物訂單。 | 按接單後由既有流程發紙本訂單。 |

[OrderMachineScreen](../../upstream/reference/forge-1.20.1/src/client/java/cn/breezeth/ordertocook/screen/OrderMachineScreen.java) · [候選格原圖](order-ui-candidates.jpg) · [訂單詳情原圖](order-ui-details.jpg)

## 菜單看板

| 元素 | Java 位置與操作 | 基岩版位置與操作 |
| --- | --- | --- |
| 底圖、標題、飽食度 | `board_ui` 176×222。標題在 (8, 6)，總飽食度靠右。 | 取底圖上半部，標題與合計沿用左右位置。 |
| 菜單格 | (8, 18) 起，4 欄 × 6 列。食物圖示靠左，飽食度靠右，向下捲動。 | 同位置與欄列，使用 `board_item_bg` 和 `board_highlight`。格內顯示名稱與數值，點選可看完整名稱；下方按鈕換頁。 |
| 編輯與排序 | 右邊先編輯、再排序。編輯時可依飽食度、模組 ID 或設定時間輪換排序，也可點菜品移除。 | 保留右邊順序，編輯按鈕使用 `board_tab`。移除使用 `board_delete` 確認按鈕。排序只影響本次看板畫面，「設定時間」以既有菜單加入順序呈現。 |
| 背包加入 | 背包與快捷欄在下半部，編輯時點食物便加入。 | 在右邊按「加入菜品」後從背包清單選擇，保留菜品辨識與變體檢查。兩版均保留背包實物。 |

[BoardScreen](../../upstream/reference/forge-1.20.1/src/client/java/cn/breezeth/ordertocook/screen/BoardScreen.java) · [編輯原圖](menu-board-ui-edit.jpg) · [排序原圖](menu-board-ui-sort.jpg)

## 外帶台

| 元素 | Java 位置與操作 | 基岩版位置與操作 |
| --- | --- | --- |
| 底圖、訂單、菜品 | `takeout_box` 176×166。訂單槽在 (26, 20)，菜品預覽從 (62, 18) 起，4 欄 × 3 列；背包在下半部。 | 選定訂單後顯示上半底圖，原位置顯示票據圖示和各菜數量。查詢頁列出完整菜名與需求。表單格子只用於預覽。 |
| 查詢與狀態 | 右上 (156, 4) 的圖示顯示空白、缺料或齊全。點選會在聊天欄列出查詢。 | 右上同一處使用 `takeout_query_*`。點選以當下庫存重算並顯示表單。空白圖示是預設底圖，缺料／齊全依選定訂單的食材變化。 |
| 打包、裝盤 | 上方打包 (134, 23)，下方裝盤 (134, 45)。 | 保留順序與位置，依訂單種類和潛行狀態顯示可用動作。挑選訂單或查詢材料不扣物，按製作才進入既有出餐流程。手持有效訂單仍可直接製作。 |

[TakeoutBoxScreen](../../upstream/reference/forge-1.20.1/src/client/java/cn/breezeth/ordertocook/screen/TakeoutBoxScreen.java) · [TakeoutBoxScreenHandler](../../upstream/reference/forge-1.20.1/src/main/java/cn/breezeth/ordertocook/screen/TakeoutBoxScreenHandler.java)

## 餐廳排行

| 元素 | Java 位置與操作 | 基岩版位置與操作 |
| --- | --- | --- |
| 標題與表頭 | 標題居中。表頭由左至右是序號、餐廳、店長、等級、接單、利潤、最大配送距離、到店單。 | 同樣的欄位順序。接單欄以既有存檔的「完成（外送）」呈現，到店欄同樣讀既有完成統計。點序號可看遠距外送總數。 |
| 排序與翻覽 | 點表頭改排序，預設利潤由高到低。捲動瀏覽。 | 保留預設順序、方向與表頭操作，底部換頁，每頁七行。 |
| 前三名獎牌 | 按利潤決定金、銀、銅牌，畫在前三間店名旁。 | 保留 `medal_1st`、`medal_2nd`、`medal_3rd`，顯示在各自序號旁；切換排序仍以利潤決定獎牌。 |

[RestaurantRankingScreen](../../upstream/reference/forge-1.20.1/src/client/java/cn/breezeth/ordertocook/screen/RestaurantRankingScreen.java)

## 冰箱排序

| 元素 | Java 位置與操作 | 基岩版位置與操作 |
| --- | --- | --- |
| 排序按鈕 | 容器頂部正中 (82, 5)，12×12。指向會換圖並顯示「一鍵整理」。 | 空手潛行點上層或下層，開啟對應層的確認表單。兩張 `refrigerator_sort*` 貼圖用於正中的排序按鈕。普通點擊仍開啟該層的原生庫存。 |
| 排序規則 | 從第一格開始，按物品與資料完全相同的順序分組，填滿每組的格位，Java 每格上限 128。 | 整理當前那層，沿用原生的同資料堆疊比較及物品自身的堆疊上限。確認前重新查距離、權限和容器狀態。 |

[RefrigeratorScreen](../../upstream/reference/forge-1.20.1/src/client/java/cn/breezeth/ordertocook/screen/RefrigeratorScreen.java) · [RefrigeratorScreenHandler](../../upstream/reference/forge-1.20.1/src/main/java/cn/breezeth/ordertocook/screen/RefrigeratorScreenHandler.java)

## 實機待核對

- 五個畫面的貼圖、標題標記、空格、選擇索引、控制器焦點與觸控。用鍵鼠和觸控各開一次，另外開一個普通表單與原生容器，核對沒有被套用樣式。
- 打單機有單與休息兩種畫面、看板長菜名與換頁、外帶台齊料與缺料、排行換欄後的獎牌、冰箱上下層各開啟後取消與確認。
