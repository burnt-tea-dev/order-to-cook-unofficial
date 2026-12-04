# CARY 並排驗收｜Order To Cook 0.1.75

以下全數待看。左邊放 Java 參考，右邊拍本候選的同一操作、朝向和視角。圖片來自作者影片的 1.3.1，玩法細節以釘選的 Forge 1.20.1 原始碼 `e59e3db` 為準。動畫請留一小段影片，讓起點、轉場和停止都看得到。記錄裝入的 BP／RP 版本、遊戲版本、輸入裝置、皮膚和結果。每列的判定為 `PASS`、`FAIL` 或 `缺 Java 對照`。機器和 UI 檢查用 root 指定的驗收環境。[影片畫面與時間索引](docs/reference/INDEX.md)

## 有 Java 參考圖的畫面

| 要並排看的操作 | Java 參考圖 | PASS 條件 |
| --- | --- | --- |
| 打單機休息、營業、看候選、接一張外送單 | [休息](docs/reference/order-ui-closed.jpg)、[五格](docs/reference/order-ui-candidates.jpg)、[詳情](docs/reference/order-ui-details.jpg) | 休息時倒數暫停，營業後從原進度走。五個格的位置清楚，空格沒有動作。有單的格可查看菜品、時間、地址和收益，確認後拿到所選紙單。右側升級、營業、排行、命名順序相同，滿級隱藏升級。鍵鼠及觸控均可選到對的格。 |
| 打單機待機 → 出紙 → 接單收紙 | [待機](docs/reference/printer-idle.jpg)、[出紙](docs/reference/printer-paper-ready.jpg)、[收紙](docs/reference/printer-paper-cleared.jpg) | 出紙口的位置、紙張高度與朝向對得上。刷新只升紙一次，等待期間紙留在原位，接完候選便收起。遠離再走回時只有一個機身。影片切鏡漏掉升紙起點，晃動節奏另用 Java 實拍核對。 |
| 看板上的圖示、長菜名、編輯、排序與換頁 | [菜品詳情](docs/reference/menu-board-ui-food-details.jpg)、[編輯](docs/reference/menu-board-ui-edit.jpg)、[排序](docs/reference/menu-board-ui-sort.jpg) | 4 欄 × 6 列可讀，營養合計正確。長名可在詳情看全，排序後點到對的菜，加入、移除及翻頁都能完成。加入菜品後原物留在背包。鍵鼠及觸控選擇同一格結果一致。 |
| 普通單顧客入座 | [接單後的顧客](docs/reference/customer-after-order-accepted.jpg) | 接單後同一位顧客到空椅，腳、座位和面向對得上。抬手或等待的動作只在對應階段出現。 |
| 到店顧客出現 → 等人接單 → 接單 | [先出現](docs/reference/customer-walk-in-first-seen.jpg)、[等待](docs/reference/customer-walk-in-waiting.jpg)、[接單後](docs/reference/customer-walk-in-accepted.jpg) | 顧客能先入座，等待者能從其他顧客中辨識。接單拿到對應紙單，等待提示隨即結束。另記黃色名字和輪廓是否都與 Java 相符。 |
| 裝盤、上桌、吃完和收盤 | [上桌帶蓋](docs/reference/plate-served-covered.jpg)、[露出餐點](docs/reference/plate-food-revealed.jpg)、[用餐](docs/reference/customer-eating.jpg)、[髒盤](docs/reference/plate-after-eating.jpg) | 餐盤貼桌且朝向顧客。盤蓋短暫可見，餐點露出後逐步變少。顧客頭和手靠近同一盤，吃完留下髒盤。正常取走與敲掉各走一遍，每次只發一個髒盤。滿背包時落地也只有一個。另留一輪中途收盤，確認顧客反應和餐盤都能結束。 |
| 外帶袋在檯面和手上的樣子 | [檯面袋](docs/reference/takeout-bag-counter.jpg)、[手持袋](docs/reference/takeout-bag-held.jpg) | 成品袋貼桌且朝向正確，放置動作只播一次，走回來仍只有一個袋子。取回後手持尺寸、貼圖和方向相近，原本的訂單與名稱仍在。 |
| 第三人稱坐下、拍手、離座 | [坐下](docs/reference/chair-sit-third-person.jpg)、[拍手](docs/reference/chair-clap-third-person.jpg) | 坐在椅面且腳能輕晃。拍手兩臂抬起靠攏再分開，音效跟動作對上，結束後回到坐姿，離座回站姿。用 classic、slim、persona 各看一次，旁觀者也看到同一動作。 |
| 第一人稱空手拍手 | [第一人稱雙臂](docs/reference/chair-clap-first-person.jpg) | 左右臂同時可見，從兩側往準星下方合攏後分開。結束或離座後回復。用三種皮膚核對。切成持物時記錄有沒有遮住持物或殘留手臂。 |
| 洗碗池手洗，開始、洗完和取消 | [第一人稱](docs/reference/sink-wash-first-person.jpg)、[第三人稱](docs/reference/sink-wash-third-person.jpg)、[洗完](docs/reference/sink-wash-finished.jpg) | 空手操作時兩臂對準池中盤子，第三人稱面向水槽。完整洗一盤只得到一個乾淨盤，未洗的留在池內。途中離開或切換持物後正確停止，原髒盤仍在。用三種皮膚核對左右臂和旁觀者畫面。 |
| 機車上下車、側面直行、從背後轉向 | [側面](docs/reference/motorcycle-third-person-side.jpg)、[背面](docs/reference/motorcycle-third-person-rear.jpg) | classic、slim、persona 騎士都貼住座墊，手靠近各自把手，腳靠近踏板。起步、轉向、按喇叭、切燈和下車時沒有錯姿或殘留安全帽。旁觀者同步看到。記下前後偏移和視角切換情形。 |

## 需補拍 Java 的畫面

下列格使用索引或釘選來源定位。能先完成 Bedrock 操作核對，取得對應 Java 實拍才判定並排結果。

| 要看的操作 | 現有參考及缺圖 | PASS 條件 |
| --- | --- | --- |
| 七槽爐灶，桌面與觸控各一次 | [索引的缺圖條目](docs/reference/INDEX.md#片中未確認的畫面)，`StoveScreen.java:24–31`、`StoveScreenHandler.java:32–46`。補拍開啟、烹調中、完成。 | 三食材、一燃料、三成品各連到對應格，鍵鼠與觸控都能放、取、切格。世界中的火焰與箭頭隨點火、烹調、冷卻及結束更新，方向正確。別的七槽容器及普通箱子保持原 UI，記錄快捷移動和滿格的差異。 |
| 冰箱上下門、四個方向與出入區塊 | [索引的缺圖條目](docs/reference/INDEX.md#片中未確認的畫面)，`RefrigeratorBlockEntity.java:323、577–588`。補拍兩門各開、停、關和中途反向。 | 每半維持 27／54 格，操作哪一半只動該層門，另一門狀態保持。關門回彈、門軸、櫃身朝向、同時關門及中途反向對得上。重入區塊只有一個完整櫃身。用另一玩家核對容器能否依權限阻止開啟。 |
| 冰箱物品比例 | [索引的缺圖條目](docs/reference/INDEX.md#片中未確認的畫面)，Java `models/block/refrigerator.json` 的 `display`。補拍雙手第一人稱、第三人稱、掉落及展示框。 | 第一人稱比例與 Java 0.4 變形對得上。左右手無偏移或遮擋。第三人稱、掉落、展示框保留各自比例，貼圖正反面相符。 |
| 洗碗機放盤、洗滌、出盤 | [索引的缺圖條目](docs/reference/INDEX.md#片中未確認的畫面)，`DishwasherBlockEntity.java:146、287`。手洗照片只用於上表。補拍門和抽屜動作。 | 能沿正常路徑放入髒盤、開始洗、開抽屜及取回清潔盤。門與抽屜互斥的部分不互穿，盤數正確，走回或重入區塊後不重播已完成的動作。 |
| 機車第一人稱直行、轉向和下車 | [索引的缺圖條目](docs/reference/INDEX.md#片中未確認的畫面)，補拍騎乘中第一人稱。 | 分別記錄眼位、車頭遮擋、視角自動切換與雙手到握把的相對位置。這些 Java 特徵一致才可判為並排 PASS。候選目前只接第三人稱騎姿，第一人稱差距單獨記錄。 |
| 外帶台的缺料、齊料、查詢、打包及裝盤 | [Java 介面對照](docs/reference/JAVA-GUI.md#外帶台)，補拍各狀態。 | 訂單、菜品格與右側打包／裝盤順序對得上，查詢反映當下存貨且不扣物。材料齊後只扣實際使用的份數。普通、潛行和手持紙單入口交出對應成品。 |
| 排行切換欄位及冰箱整理 | [排行](docs/reference/JAVA-GUI.md#餐廳排行)、[排序](docs/reference/JAVA-GUI.md#冰箱排序)，各補一組實拍。 | 排行預設按利潤降序，換欄後金銀銅仍屬原來三家，各欄與換頁可點。上、下層冰箱可分別確認或取消，只整理所選一層，具名或不同資料的堆疊不混合。記下兩版的統計與原生堆疊上限差異。 |
| 靜態方塊與物品輪巡 | [參考索引](docs/reference/INDEX.md)、[模型來源](docs/ASSET_PROVENANCE.md#java-模型)。補齊影片沒拍到的設備和各面。 | 每個方塊取正、背、兩側、上、下、斜角，核對輪廓、貼圖方向、透明面、選取和碰撞。持物／掉落／展示對應可用視角也比對。置入盤架、架子與洗碗池的低、中、高數量時，數量層及水面正確。 |

## 同場順手核對的相容性

- 開五個餐廳畫面前後各開一次普通表單與原生容器。鍵鼠、觸控按鈕可用，控制器焦點和返回路徑正常，普通面板仍用原版排法。
- 由 root 提供的舊世界副本核對一次中途用餐、停在中途姿態的冰箱、含具名物品的上／下層與舊 81 格庫存、燃燒中的爐灶和有待印單的餐廳。升級後拍升級前後的同一槽位和方塊，正常重啟一次。只有物品、資料、計時和動作續上，且未多出餐盤或顯示實體，才算通過。
- 實機的 `/ordertocook:config` 由管理員打開，普通玩家不可執行。主機在開發模式下試刷新、召喚、清除顧客和餐廳排行。另核對關閉開發模式與錯誤參數的提示。
