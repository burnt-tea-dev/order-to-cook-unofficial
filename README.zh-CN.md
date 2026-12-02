# Order To Cook／下单了 — 非官方基岩版移植

**简体中文** · [繁體中文](README.md) · [English](README.en.md)

0.1.53-alpha.1 是本地、尚未发布的洗碗机显示原型：四种外观值保留真实 0–16 批次及原盘片模型，减少声明组合。旧 palette／同世界重启尚未原生验证，不能当作可安全升级的交付。[范围](docs/PARITY.md#洗碗機顯示狀態本地原型0153尚未發布)。

0.1.52-alpha.1 让打包沿 Java 在受阻台面上掉出完整袋子，保留原成品；装盘仍需空位。沿原扣料、包材设置与订单凭据，已知掉落失败会恢复本次交易。来源回归已过，尚未新增原生／客户端结果。[规则与范围](docs/PARITY.md#受阻台面的打包掉袋0152)。

0.1.51-alpha.1 来源补上已接外送单的坏地址恢复，保留原订单、包裹凭据、期限及已接报酬；同一包裹只在使用时更新自有坐标行。未加载或已有顾客／anchor 的地址不移动。规则和未验证范围见 [PARITY](docs/PARITY.md#已接外送單的壞地址恢復0151)。

0.1.48-alpha.1 是**已整合至 #75 合并后主线、尚未发布的候选**。修正小电驴 7 根静态骨骼 X 旋转符号及 41 个 box UV 镜像配置，保留原贴图与全部玩法、转向／轮速行为。9 张原始共同编辑器图片支持有限静态对照，不代表原生或动态车辆验收。配对身份已冻结，套件绑定整合后的确切候选提交；来源再次变更时必须重新验证并重建。[范围、身份与限制](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.48-alpha.1/MOTORCYCLE_STATIC_MAPPING.md)。

0.1.47 候选补回冰箱共同根变形：上下门保留各自姿态，两半共用原关门 root 样本；下门 close 按 controller 顺序覆盖上门，包括中性样本。也修正上半读取抛异常时下半保留旧变形的问题，不削弱库存迁移保护。配对身份已冻结但尚未发布；有限采样、SRT 剪切近似、反转／STOP 差异与两方块非原子写入仍需保留。[来源、版本与验证](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.47-alpha.1/FRIDGE_SHARED_ROOT.md)。

0.1.46 补回炉灶点火时原版骨骼的倾斜与伸缩：独立20 tick倒数，19个来源姿态沿用每2 tick更新，不改燃料、烹饪或物品。这是有限采样，并非Java连续动画／封包／STOP复位完全等价。[来源、版本与验证](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.46-alpha.1/STOVE_IGNITION.md)及[38张云端Blockbench图](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/visual-audio/blockbench-20261108/remaining-static/README.md)涵盖灶台前后与家具／供应架／头盔局部对照；原生透明材质、实际穿戴及客户端仍未验收。

0.1.45 源码候选补回洗碗台原版 renderer 的水面，11 个盘数状态保留原位置与贴图；物品另用干台模型，不误加世界水面。同步三语装袋指南来源，避免重新生成资产时退回旧外送文字。[源码／测试](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.45-alpha.1/WASHING_WATER.md)及[16 张 Blockbench 前后图](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/visual-audio/blockbench-20261108/washing-water/README.md)保留透明排序与原生物品显示的未验收边界，不代表 Java 100% 还原。

0.1.44 源码候选补上随身纸单及堂食／外送包裹的具名期限提醒：剩 5 分钟、1 分钟及超时各一次，不必选中物品；标记随实体物品保存，新打包物重新开始。沿用每 20 tick 检查，一般背包最多 36 格，餐盘及世界容器不提醒。保留记录会排除已完成／取消／旧补印纸单；孤立包裹不能恢复已裁掉的历史。保存与聊天不是原子事务，CPU 成本另随被引用餐厅的保留记录数增加，没有原生性能或完整 Java 等价声明。见[源码验证、成本及适配边界](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.44-alpha.1/CARRIED_ORDER_ALERTS.md)。尚未发布，未做本轮原生／客户端验收。

0.1.43 补上餐厅命名收费：当前无自定义名称免费，有名称时每次确认收 1 单位当前实物货币，同名及清除也收费；清除后下次恢复免费。普通员工不可改名，保留本包店主／管理员权限。新旧存档、portable 命名状态、完整物品退款与无法恢复的旧名称歧义见 [命名修复报告](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.43-alpha.1/RESTAURANT_RENAME.md)。仅源码／adapter 验证，尚未发布，也未做本轮原生／客户端验收。

0.1.42 接入全局 `deliveryRate`（默认 `0.3`）：`0` 让打单机只生成堂食候选，`1` 只生成外送。现有订单与普通到店单不改类型；重新加载或部分餐厅设置保存失败后，后续候选仍读当前全局值。[管理入口与源码证据](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.42-alpha.1/DELIVERY_RATE.md)。

0.1.41 接入全局 `maxOrderMachinesWithin24`：默认／最低 `1`；`2` 允许附近两台、阻挡第三台。原有各轴 [-24, +25] 放置盒、已登记／可读取范围、portable 完整物品取消与设备球形绑定保持。重设 `1` 只影响后续放置。源码／adapter 验证不等于原生排序、性能或完整还原。[设置与证据](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.41-alpha.1/MACHINE_COUNT.md)。

0.1.40 接入全局 `countertopConsumeLeather`：默认 `true` 仍消耗一份包材；`false` 让外送与明确选择的堂食袋不需要包装架，装盘仍需干净餐盘。仅完成源码／adapter 验证，未做原生／客户端验收。[行为与证据](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.40-alpha.1/LEATHER_CONFIG.md)。

0.1.39 修正新打单机的默认放置范围：旧机器减新位置，各轴 [-24, +25] 含端点。设备半径 24 的球形查找、portable 数据与旧有密集餐厅保持不变；仍不发现未登记／未加载机器；目前候选另接入以下可调数量。仅有源码和 adapter 验证，未做原生／客户端验收。[来源与边界](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.39-alpha.1/MACHINE_PLACEMENT.md)。

0.1.38 让堂食可选择打包带走：普通点击和持票快捷仍默认装盘；潜行点击操作台才打开装盘／打包选择。打包只使用包材，不改订单类型、期限、报酬或到店统计；交付后不生成用餐盘、脏盘或爆炸加成。此变更仅完成源码和原生 I/O doubles 回归，未做客户端／正式世界验收。[范围与证据](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.38-alpha.1/DINE_IN_TAKEOUT.md)。

0.1.37减少两处多余读取：最近餐厅查找先排序再找到首间有效店即停止，洗碗机每次只做一轮视觉更新。没有新增缓存，权限与保存规则不变；这是来源调用数减量，不是原生MSPT／POI性能验收。偶发视觉API失败改在下次更新重试。见[读取验证](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.37-alpha.1/WORLD_READS.md)。

0.1.36在到店尝试尚未建立实体、当下找不到可用已加载空椅时，只撤回此次新单，避免满座或头部受阻仍累积无顾客新单。旧待重试单、冷却与同tick刷新保留；生成／清理结果不明仍走原流程，并非完整admission或POI性能修复。见[到店验证](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.36-alpha.1/WALKIN_ADMISSION.md)。

0.1.35让普通机器订单顾客依固定Java的x升序、z升序、y降序，选首张合格的已注册椅子；到店顾客仍随机选空椅。保留加载、占用与头部空间保护，不等于完整生成还原或性能改善。见[普通选椅验证](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.35-alpha.1/NORMAL_CHAIR_SCAN.md)。

0.1.34阻止到店顾客保存失败、回滚后，机器计时器再次提交旧对象而复活订单。保留一般生成失败的待重试订单与冷却规则；这不是整个tick／原生世界事务保证，也不含POI性能或客户端验收。见[保存回归](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.34-alpha.1/CANONICAL_COMMIT.md)。

0.1.33把到店生成／接单的椅子范围统一为水平半径24、高低±8，避免拒绝合法高差座位；到店顾客从通过占用／头部空间检查的空椅等概率选取。冰箱球形范围不变，没有POI／性能改善或真人验收声明。见[座位验证](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.33-alpha.1/CHAIR_PARITY.md)。

0.1.32修正选牌：有效绑定持续使用原牌；初选／失效重选依水平半径24、高度±8、最高营养及距离。升级与收益另取附近单牌最高营养，不改已绑菜单的取菜来源。保留未加载与权限保护，未整合POI或做真人验收。见[选牌规则验证](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.32-alpha.1/BOARD_SELECTION.md)。

菜单换绑现在会即时保存，包括休息中、升级取消／失败与空菜单刷新；已绑立牌暂未加载时保留原快照并延后相关操作，确认移除才清空。0.1.31仍使用稳定API，未修复POI性能或完成真人验收。见[菜单持久化验证](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.31-alpha.1/MENU_PERSISTENCE.md)。

当前源码修正设备先验权再认领，以及操作台两种供应架的每轴 ±5 立方范围；冰箱仍使用原球形范围。这是 stable API 修正，未整合 POI，也不代表真人验收完成。见 [0.1.30 验证](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.30-alpha.1/STATION_BOUNDARIES.md)。

**当前源码版本见 [package.json](package.json)（尚未发布）：冰箱改为上 27／下 54 格原生容器，炉灶和操作台减少操作步骤，洗碗机加强批次存取。需要 Bedrock 26.60 和 Upcoming Creator Features。完整 Java 等价及真实客户端验收尚未完成。** [容器验证（0.1.5）](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.5-alpha.1/CONTAINER_GUI.md) · [原生容器能力与限制](docs/NATIVE-CONTAINERS.md)

历史 `0.1.2-alpha.3` 的限定客户端记录含冰箱几何、手洗粒子和进度灰字 FAIL，不能作为本版验收结果：[历史实机记录](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.2-alpha.3/client-20261101-linux-dot.md) · [按钮可读性修复](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/UNRELEASED-button-contrast.md)。

**当前源码的视觉／音效改动**：修正冰箱内壁与开关曲线、洗碗机变形及预览、餐盘初始食物、顾客时序、打单机／外卖袋动画，以及已确认的声音和粒子差异。修正与可复现证据见 [VISUAL_AUDIO_PARITY.md](docs/VISUAL_AUDIO_PARITY.md)。已完成部分云端 Blockbench 交互检查，包括[顾客与设备抽样](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/visual-audio/blockbench-20261108/README.md)及[餐盘、订单机与袋子有限姿态](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/visual-audio/blockbench-20261108/stage-review/README.md)。全项视觉与 Java／Bedrock 客户端画面复验仍未完成；这些证据不改写上述历史实测结果，也不代表完整一比一完成。


原作作者：**breezeth** — [CurseForge](https://www.curseforge.com/minecraft/mc-mods/order-to-cook) · [Java 源代码](https://github.com/breezeth-CN/OrdertoCook)。本项目由 `casama233`／`burnt-tea-dev` 维护，保留上游 GPLv3、作者署名和素材来源。有关补充素材使用范围的询问尚未收到回复，作为非阻塞事项记录；作者未回复不阻止功能开发，但实际许可证冲突仍须处理。

## 下载与安装

本次更改**不恢复曾撤回的旧包、不建立正式 Release**，也不将同版本新源码冒称为已验证的旧包。历史文件状态见 [artifacts/README.md](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/artifacts/README.md)。可以按下方开发流程构建当前源码，产物位于 `dist/`；新候选须独立标注版本、commit、SHA-256 和实际测试范围。

本地测试请使用可丢弃世界，同时启用对应行为包和资源包。声明的最低目标为 **Bedrock 26.60（manifest：1.26.60）**，依赖稳定版 `@minecraft/server 2.11.0` 和 `@minecraft/server-ui 2.0.0`。**必须开启 Upcoming Creator Features**，供冰箱使用原生方块容器；不要求 Beta APIs 或 POI 实验功能。版本依据见 [容器能力核对](docs/NATIVE-CONTAINERS.md)。这并不意味着所有版本／设备都已实测。首次加入会获得指南，也可在工作台合成指南及基础设备。

**指南书：** Order To Cook 保留自己的 `ordertocook:guide`，不是 Cookery 的章节，也无需安装 Cookery 才能使用。其组织方式参考 Cookery 三级分类，包含 6 大章、13 个主题组与 26 篇教程，支持图标、前一页／后一页、返回目录及繁中／简中／英文。物品与合成配方不变。基岩版仍使用原生表单，**没有复制 Cookery 的书本外观**。图标来源与目前客户端观察范围见[独立指南结构](docs/GUIDEBOOK.md)。

原作者补充确认不再是全面发布门槛，但原署名、GPL、对应源代码、来源哈希和实际品质检查仍须保留。依据见[素材登记](docs/ASSET_LICENSE_REGISTER.md)、[第三方声明](THIRD_PARTY_NOTICES.md)和[发布检查](docs/RELEASE_COMPLIANCE.md)。本项目未获原作者或 Mojang／Microsoft 背书。

### 升级到 0.1.5-alpha.1（尚未发布的源码）

先备份整个世界，在 Bedrock 26.60 测试副本开启 Upcoming Creator Features，确认 BP／RP 均为 **0.1.5**。两包保留原 UUID，不要同时启用新旧副本。旧冰箱的 81 格实体库存由设备服务逐槽移入上下原生容器；未加载或无法安全搬移时会等待，期间不能开柜或供操作台取料。不要手动删除旧储物实体。回滚须使用升级前的完整备份；迁移与实测边界见 [容器说明](docs/NATIVE-CONTAINERS.md)。

### 历史：0.1.2-alpha.2／alpha.1 升级到 alpha.3

以下仅记录旧版流程：先备份整个世界，再导入 alpha.3，确认 BP／RP 均为 0.1.2；两包 UUID 保持不变。alpha.2 → alpha.3 的真实世界升级须由 dot 按交接手册验收，不能沿用其他版本测试结果。

个人进度从本功能开始记录的交单结算起算。旧营业额未记录交餐玩家，不能作为店主或员工的历史个人收入。餐厅已有等级、订单、库存和营业额继续沿用原存档。alpha.1 升级还包含 alpha.2 的持久脏餐盘机制；已经完成的旧订单不会凭空补发盘子。回滚须使用升级前的完整备份。

## 生存模式开店步骤

1. **建立餐厅。** 合成并放置打单机、菜单立牌、操作台、包装架、餐盘架、椅子和洗碗池。新放置会计算已登记、目前可读取的其他机器，不分所有者；“旧位置减新位置”的 X／Y／Z 都在 **[-24, +25]** 内（含边界）便计入，数量达全局 `maxOrderMachinesWithin24`（默认／最低 `1`）时取消。任一轴相隔 26 格即可排除该台，斜向超过 24 格并不保证可放。设备绑定仍找 **半径 24 格球形** 内最近餐厅；旧有密集餐厅不删除或迁移。未登记／未加载机器的发现仍未实现。[设置与验证](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.41-alpha.1/MACHINE_COUNT.md)。
2. **设置菜单。** 用食品点击立牌加入菜式，不消耗食品。空手／潜行点击可管理菜单。每道菜只计算一份营养，不按手上堆叠数累加。
3. **补货。** 默认包材设置下用皮革补包装架；用干净餐盘补餐盘架。两架必须在操作台 **5 格内**；操作台、椅子与相关冰箱必须在餐厅附近 **24 格内**。
4. **营业和接单。** 点击打单机开启营业并选择一张候选单。接下一单后，同批其他候选会消失；到店顾客的独立订单不受影响。
5. **准备成品食物。** 将订单要求的食物放在背包或可使用的附近冰箱。手持有效订单点击操作台可直接装盘／打包；空手点击可在同一页查看菜名、数量和缺料。**操作台不会自动制作整道料理**，它消耗已经做好的食品。
6. **交付。** 操作台上方须留空，成品盘／包裹会出现于台面。点击拿起，在手持时点击对应顾客交餐。蹲下摆放再取回会[保留完整成品资料](docs/PARITY.md#未交付的展示餐點)。外送包裹和订单可显示目的地与方向。
7. **收款、收盘与清洗。** 完成订单领取 oTc 币和可能的小费。堂食约 5 秒吃完，脏盘留在桌前；店主或员工点击盘子／桌面收取，放进洗碗池，空手点击并连续看向池子 **4 秒**。将干净盘补回餐盘架。同一桌的旧盘必须先收走才能交下一餐。
8. **扩建。** 用金币升级餐厅，在打单机购买设备。工具箱可将两格高的空木桶升级为冰箱、空烟熏炉升级为三槽炉灶、无餐盘洗碗池升级为洗碗机。

普通单 **30 分钟**、加急单 **10 分钟**，从生成时开始倒计时。打单机默认累计 **10 分钟营业运作时间**刷新，暂停／区域停止运作／关服时停计并保存余时；餐厅最高 **8 级**。订单期限按世界总 tick 计算，关服不倒数；服务器运行时离开区域仍会到期。厨房电器所在区域未加载时不补算烹饪进度。

> 默认立牌只有四道菜；40 种原版食品总营养为 159，只靠原版表最多升至 Lv.3。尚未发布的源码加入 67 种正营养森罗食品及 72 种零营养饮品，完整目录营养合计 490，可支持 Lv.7，仍不足原版 Lv.8 的 600。喜糖活动已结束，排除后为 470；其他获取限制见[食品目录](docs/FOOD-CATALOG.md)。饮品不增加营养，升级门槛保持原值。

## 厨房电器操作（0.1.5-alpha.1）

| 设备 | 操作方式 |
| --- | --- |
| 冰箱 | 点击上半或下半，直接打开 27 格或 54 格原生容器；使用 Bedrock 自带的格子移动操作，没有翻页式储物菜单。 |
| 炉灶 | 手持支持的原料／燃料点击即可整叠存入；空手打开单页七槽控制，点槽取出，也可收全部成品或从背包补料。 |
| 洗碗机 | 沿用手持脏盘点击、从背包装入最多 16 盘的批次操作；洗好后腾空双手点击取出整批。背包放不下时留在机内。 |
| 操作台 | 手持有效订单直接处理该单；空手在同页选择可制作订单或查看缺料。台上成品仍须点击取走，再交给对应顾客。 |

炉灶和操作台关闭表单即退出；重新打开会读取最新状态。键鼠、触控和手柄沿用原生容器／表单的输入方式，三种设备的实际体验仍需客户端验收。

## 本版本实现的内容

| 系统 | 本版本可执行内容 |
| --- | --- |
| 订单 | 普通／堂食／外送／加急／远距／到店订单；五档品质、候选互斥、超时、取消、打包、交付和防重复领款 |
| 经营 | Lv.0–8、原作升级成本与营养门槛、营养／等级报酬倍率、小费、实物货币与找零、餐厅排行榜 |
| 个人进度 | 原作 11 条定义，已接入 11 条；首单、加急、远距、100／1000／10000 结算、设备升级、八星与金牌餐厅；跨店累计和持久对账 |
| 准星信息 | 货架、洗碗池、洗碗机、冰箱上下层和炉灶读数；每 10 ticks 更新，统一显示手洗／外送信息并重新检查权限 |
| 菜单 | 每牌最多 150 道非消耗物品模板；40 种原版食品、67 种可选森罗食品、72 种零营养饮品、自动供应接口及原有管理员覆盖；同菜的呈现／品质别名合并 |
| 操作台 | 从背包及允许访问的 24 格内冰箱取料，消耗 5 格内货架材料；持单直接装盘／打包、同页显示可制作／缺料，摆放并取回原生盘／袋 |
| 餐盘 | 原放盘食物及 0.5 秒动画、十种餐点分阶段吃完、持久脏盘、店主／员工收盘、提前收盘打断、手动或自动清洗 |
| 厨房电器 | 上 27／下 54 格原生冰箱、每门开／关各 11 姿态；三槽炉灶单页七槽控制；最多 16 盘和 82 姿态的洗碗机，批次存取错误回滚；工具箱升级 |
| 打印及包装外观 | 完整原打单机 Geo、16 个打印姿态及待取纸张；外卖袋使用原放置材质和 11 姿态短动画 |
| 顾客 | 两套原版外观、四种待机变体、七个出场／取餐／用餐动作；普通顾客没椅子可站立，到店顾客必须有椅子；惊喜反应与加赏 |
| 小电驴 | 原版模型、四种颜色、原生骑乘、54 格保温箱、喇叭、发光灯面、遥控器及回收 |
| 多人 | 餐厅店主／员工、材料权限、脚本操作返回后重新验权、重启后保留存档；已开原生冰箱无法即时强制关闭，详见下方限制 |
| 素材 | 原始贴图／声音，以及生成的方块、物品、实体、模型与动画；详见[来源清单](docs/ASSET_PROVENANCE.md)，实际资源量由pack检查输出 |

“资源文件存在”不代表“全部原版动画由玩法正确驱动”。参见[完整还原对照](docs/PARITY.md)、[美术来源](docs/ASSET_PROVENANCE.md)和[实体／厨房电器适配](docs/RUNTIME_ADAPTATIONS.md)。

## 明确改编和未完成项

- 冰箱使用真实原生容器；炉灶和操作台采用直接操作及单页表单，没有完全相同的 Java 专用槽位布局和快捷键。
- 蹲下空手点击冰箱上／下层可整理当前那层：同数据合并，按原先出现顺序收拢；保留名称和 metadata。原生堆叠上限不变，仍无食品限定和每格 128 件。
- 洗碗机持脏盘准星预览已接线，由合资格玩家共用方块姿态；Java 是每客户端独立预览。外卖袋放置动画在卸载时暂停，打单机重启后恢复待取纸张；实机播放节奏仍待比较。
- 立牌／打单机的掉落物已带菜单及原店主／等级／统计等持久资料；Bedrock 记录仍按放置坐标识别，不等于 Java 数字机器 ID。见 [原生资料证据](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.10-alpha.1/PORTABLE_NATIVE.md)。
- 26.60 没有可用的原生容器强制关闭 API：撤权后不能保证立即终止已打开的冰箱界面。新开入口的 before-event 取消是否能拦截原生窗口仍待真 Player 验收；不能将当前冰箱当作已验证的私人保险箱。详见 [权限边界](docs/NATIVE-CONTAINERS.md)。
- 源码核对确认原版顾客也是直接生成，并非从门口寻路。普通堂食优先使用 24 格内座椅，无椅则在 5 格内站立；到店顾客必须有座椅。七位彩蛋人物的姓名、身份、小费与反应已接线；线上玩家皮肤下载及女仆联动尚未完成。
- 普通坐席顾客有原版 10% 惊喜反应和 `1–4＋餐厅等级` 加赏。加赏在约6秒动画结束后支付；提前收盘会打断原生查询顺序中的第一位附近进食者，取消该人的待付加赏，可能影响另一桌。第5秒后取脏盘及打破餐盘不取消。离线者不补发个人币，餐厅仍计入加赏。同位置旧盘须先收走，而 Java 会替换并掉落旧盘。
- 手洗FP已补臂长及肩端补位；安坐／拍手接原全身、前臂与足端，拍手分TP／FP且保持原持物玩法。空手左臂须接共享多request设置，独立安装不保证可见。真肘膝、Java ACTION绝对校准、Slim／自定义骨架、可见动作及骑车仍有差异。见[当前玩家动作范围](docs/PARITY.md#玩家動作的來源與骨架)。
- 小电驴使用 Bedrock 原生载具物理；跳跃键／控制面板触发喇叭。灯面发光，但不能动态照亮周围地形。
- 炉灶保留 9 条原版烟熏配方，安装有效物品后再接入烟火的烤鸡翅、烤番薯；其他供应商可通过明确的烟熏配方接口接入。三路共用 200 tick，支持实际产量及成品堵塞。调酒、烤串、炒锅仍用原设备；食品目录不会自动变成炉灶配方。详见 [配方对照与供应契约](docs/STOVE-RECIPES.md)。
- Jade 设备信息改用 addon action bar，并非 Jade 本身。SDM Currency、Touhou Little Maid、Aeronautics／Sable 等 API 未直接移植，可配置已有的 Bedrock 货币物品及登记特殊食物。
- 个人进度是包内的清单与通知，不会解锁 Xbox 官方成就或额外给金币。过期外送包必须由原生食用动作吃完才解锁，且不补饱食度。
- 增加基础设备合成和商店获取路径，避免生存开局拿不到第一批设备；商店价格属于首版适配值。

## 菜单与食品变体（尚未发布的源码修复）

已经公开 `senluo.public.food.v1` 的食品使用 `nativeVariant`，以物品 ID＋变体创建菜品与订单；备料仅消耗匹配变体，缺料会提示所缺变体。热度、品质与调味不会成为新菜或报酬倍率。未公开变体的旧菜单／订单继续只按 ID 匹配。同一 ID 的通用菜与指定变体不能同时加入菜单；须先移除通用菜再添加指定变体。

菜名与营养在登记时固定；修改虚拟营养设置不再偷偷改写已有菜品和订单，须移除并重新登记。背包选择菜品后还会重新检查原物品，避免表单开启期间物品移走或被替换却登记成功。

食品目录已接入烟火 59 种、酒馆 4 种葡萄及世界名酒 4 种甜点；秘制串、串盘、花椒按 Java 基础营养各计 1。饮品另有酒馆 45 款、世界名酒 27 款，涵盖 282 个实际 ID；以明示的 Bedrock 扩展允许营养 0 的饮品进入菜单和订单，沿用既有基础服务报酬。森罗共 139 种菜品／425 个实际 ID，直接持有即可登记，呈现／品质别名随订单保存，旧菜单和订单保留原匹配规则。其他 Addon 可用[食品供应接口](docs/FOOD-PROVIDERS.md)自动登记；V1 本身不提供营养。完整 ID、花椒手持食用缺口及获取限制见[食品目录](docs/FOOD-CATALOG.md)，执行结果见[本轮验证](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/UNRELEASED-food-catalog.md)。

## 个人进度与设备信息

通过指南“个人进度”或有权限管理的打单机打开入口。11 条清单可查看条件；可返回清单，关闭后回游戏。成功交单的结算（含小费与惊喜加赏）记在**实际交餐玩家**名下，跨店累计；消费或拾取金币不改变这个累计值。

金牌餐厅根据原版源码逐维度判定：同一玩家在**同一维度**拥有至少 4 家仍放置的餐厅，其中一家营业额并列或独占维度第一。暂停营业或区块未加载的餐厅仍计数，确认已拆除的不计数。零营业额并列有效；跨维度的 2＋2 家不等于 4 家。参见[PROGRESSION.md](docs/PROGRESSION.md)。

看向 6 格内有权限使用的设备，HUD 显示真实盘数、包装物资、洗碗阶段、冰箱上下层占用格数或炉灶进度。冰箱上层 27 格、下层 54 格。观察不会创建库存或移动物品。第一行优先手洗进度；第二行保留主手有效外送票据／包裹导航。手洗需双手空；结束后重新拿外送物品即可恢复导航。

## 已做验证与界限

- `0.1.6-alpha.1` 视觉／音效候选的[本轮复测](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.6-alpha.1/VISUAL_RETEST.md)记录 354 项 Node、16 项 Python，以及 BDS 1.26.60.6 首轮 138／138、重启 15／15；两轮内容错误为零。离线对照图与原生服务端结果不等于客户端画面验收。
- 历史 alpha.3 有 **254 项**自动化测试；新源码的测试须以对应 commit 的 CI 结果为准。
- `npm run check` 运行官方 stable `@minecraft/server 2.11.0`／`@minecraft/server-ui 2.0.0` 类型检查和 JSON／geometry／动画／图标／recipe／custom component 检查。
- `npm run build` 构建 BP、RP、整合包及哈希；一般验证工作流不会发布包，候选流程单独核验生成文件。
- alpha.3 已有 [2026-11-01 限定客户端记录](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.2-alpha.3/client-20261101-linux-dot.md)，含限定通过与三项 FAIL，不代表整张验收表已通过。新修复需要新候选复测。
- alpha.2 历史 127／15／12 原生断言只对应当时的 runtime 指纹。键鼠、触控、手柄、真实双人、RP 画面和表单不能由 CI 代为通过。

本轮 0.1.5-alpha.1 的执行结果、指纹和待测项目见 [CONTAINER_GUI.md](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.5-alpha.1/CONTAINER_GUI.md)。[VALIDATION.md](docs/VALIDATION.md) 保留历史版本证据；旧 [DOT_HANDOFF.md](docs/DOT_HANDOFF.md) 和 [REMAINING-SINGLEPLAYER.md](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.2-alpha.3/REMAINING-SINGLEPLAYER.md) 不代表本轮已通过。

个人账本在 profile 暂时写入失败后可补同步；升级也会重试记账而不重复扣款或升级。拆店前必须完成账本对账；待确认的设备操作事件会在正常拆除前保存。

存档和原生物品栏并非单一原子事务。收盘时先持久化“已领取”标记，防止重试或正常重启后再次领取；如果程序恰好在标记保存后、物品栏写入前被强制结束，可能少一个盘子。已知同步写入失败有恢复处理，但不保证任意崩溃时间点零损失。

## 管理员设置与兼容

只有创造模式玩家、带 `otc_admin` 标签的玩家或服务端命令可以更改全局设置。控制台没有玩家时不能发放个人测试套组。

```mcfunction
/tag @s add otc_admin
/scriptevent ordertocook:kit
/scriptevent ordertocook:refresh
```

`kit` 为测试套组，`refresh` 是 24 格内打单机的测试刷新，**正常生存开店不需要**。

已经接入目录或供应接口的食品会自动识别。管理员若需覆盖其他已安装食品的明确营养值，仍可使用原命令：

```mcfunction
/scriptevent ordertocook:food {"typeId":"example:your_dish","nutrition":12,"label":"你的料理"}
/scriptevent ordertocook:config {"currencyItem":"minecraft:emerald"}
/scriptevent ordertocook:config {"currencyItem":""}
```

`example:your_dish` 是示例 ID，必须换成实际已安装物品。空货币 ID 恢复默认 oTc 币。自定义货币每件视作 1 单位；切换仅影响之后的付款，不自动兑换已持有的旧币。

管理员可设置**本世界所有后续放置**的全局机器数量：

```mcfunction
/scriptevent ordertocook:config {"maxOrderMachinesWithin24":2}
/scriptevent ordertocook:config {"maxOrderMachinesWithin24":1}
```

Server 事件、创造模式与 `otc_admin` 玩家可使用。只接受 signed 32-bit 范围 `-2147483648..2147483647` 的 JSON 整数；小于 `1` 一律保存／生效为 `1`，不是无上限。旧存档缺值或字段无效时使用 `1`，加载不自动改写文档。设置 `2` 时可在另一台合格机器旁放置，但已有两台便阻挡。每次读取最新全局值，不看店主或 portable 快照。重设 `1` 不删除、迁移或停用密集旧餐厅；只改数量的指令也不重写餐厅记录。共用设备仍在原球形范围找最近餐厅，密集布局可能改变控制设备的餐厅。[保存、发现与原生排序边界](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.41-alpha.1/MACHINE_COUNT.md)。

管理员可切换**本世界所有餐厅**的皮革消耗：

```mcfunction
/scriptevent ordertocook:config {"countertopConsumeLeather":false}
/scriptevent ordertocook:config {"countertopConsumeLeather":true}
```

只接受 JSON 布尔值。Java 默认为 `true`；旧存档缺少字段或字段类型错误时安全使用默认值，不自动改写存档。`false` 让外送与明确选择的堂食袋完全跳过包装架；不改现有架子库存或成品，装盘仍需并消耗干净盘。设置跨 worldLoad 保留，菜单关闭后制作时会重读最新值。设置文档损坏时停止初始化而不清除数据。这是全局设置，不是附近餐厅选项。[范围与保存边界](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.40-alpha.1/LEATHER_CONFIG.md)。

管理员可设置**全世界餐厅后续打单机候选单**的配送概率：

```mcfunction
/scriptevent ordertocook:config {"deliveryRate":0}
/scriptevent ordertocook:config {"deliveryRate":1}
/scriptevent ordertocook:config {"deliveryRate":0.3}
```

只接受 `0..1` 的有限 JSON 数字，不转换字符串／布尔值；最后一条恢复 Java 默认值。Server／创造模式／`otc_admin` 权限不变。这是 Bedrock 沿用的管理事件入口；Java 已核对的入口是启动时加载全局配置文件，不是玩家 GUI 或已验证的即时文件重载。旧存档缺值／无效字段使用 `0.3`，不自动改写原始文档；损坏文档保留并停止初始化。

设置跨 worldLoad 保留，现有、新放、portable 还原机器的首次营业、管理员刷新及原生 tick 刷新都使用当前全局值。设置本身不重抽或重定型候选／已接／已备妥／已完成单，不改 proof、期限、承载物；普通到店单仍是堂食。全局提交后若某餐厅保存失败，提交不撤销，旧餐厅快照也不能控制下次生成。写入前失败或静默未写不改即时设置；写入后异常／读回失败可能使存档比内存新，直到重载才生效。这不是所有设置传播的原子事务。[证据与边界](https://github.com/burnt-tea-dev/order-to-cook-unofficial/blob/cd110b40ea0e2cf3d8bbddd1100f5d2014e49a02/docs/validation/0.1.42-alpha.1/DELIVERY_RATE.md)。

可以测试其他刷新周期／升级门槛，例如：

```mcfunction
/scriptevent ordertocook:config {"refreshSeconds":30,"upgradeNutrition":[0,25,40,60,80,100,120,140,159]}
```

**示例会偏离原版平衡。** 原版升级门槛是 `[0,40,80,120,160,200,300,400,600]`，刷新 600 秒。烹饪扩展入口见 `SMOKING_RECIPES`、`FUEL_TICKS` 及 [RUNTIME_ADAPTATIONS.md](docs/RUNTIME_ADAPTATIONS.md)。

## 开发与复现

需要 Node.js 22+、Python 3.12+。生成资源纳入版本控制；正常构建不需要重新下载原作或安装美术工具。

```sh
npm ci
npm run verify
python3 tools/check_compliance.py
```

`npm run verify` 默认运行订单／付款、物品交付、容器保存及真实交互 owner 的核心测试，再做类型／资源检查和构建。`npm test -- tests/delivery-recovery.test.js` 只运行指定文件，可列多档；`npm test -- --full` 运行全部现有 JS，`npm run verify:full` 再加类型／资源和构建。模型、像素及逐资产矩阵保留在手动 build 工作流的 `full_validation` 选项及版本 tag／候选检查。修改对应素材时另跑相关现有测试或完整手动入口；普通 PR 不重放全部素材矩阵。详见[统一测试入口](README.md#開發與重現)。

`dist/` 包含 `.mcaddon`、独立 `.mcpack`、`SHA256SUMS.txt` 和 runtime 指纹。若修改原始模型或转换器：

```sh
python3 -m pip install Pillow==12.3.0
python3 tools/convert_assets.py
npm run verify
```

转换器默认使用 `upstream/reference/` 固定来源子集，也可指定 `--source /path/to/full/OrdertoCook`。固定基线见 [upstream/source.lock.json](upstream/source.lock.json)。

原生服务器测试须从 [Minecraft 官网](https://www.minecraft.net/en-us/download/server/bedrock) 自行获取 Linux BDS，解压到**没有其他世界的独立临时测试目录**：

```sh
python3 tools/bedrock_smoke.py --server-dir /path/to/disposable-bds --mode initial
python3 tools/bedrock_smoke.py --server-dir /path/to/disposable-bds --mode reload
```

探针不在正式安装包中启用，仅由测试工具注入一次性副本。

## 原作版本与许可证

固定对照中的 CurseForge 公开版为 **1.3.6**；选定 GitHub 提交 `e59e3db` 的 Forge 源码版本为 **1.3.7a**，不可混为同一版本。规则与来源行号见 [UPSTREAM_RULES.md](docs/UPSTREAM_RULES.md)。

移植代码采用 **GPL-3.0-only**，完整条款见 [LICENSE](LICENSE)。原作者署名、修改说明和素材范围见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。**不分发原版 Java JAR**。
