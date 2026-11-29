# MEI API 参考手册

> 返回目录：[README](README.md) · 当前扩展 API 版本：`API_VERSION = 2`

本手册列出 MEI 对外提供的全部组件、门面对象、方法签名与行为约定。如需上手教程与完整示例，请配合同目录下的指南阅读。

**阅读约定：**
- 纯新增接口不递增 `API_VERSION`。标注 **（建议探测）** 的成员在较旧版本的 MEI 中可能不存在，调用前请使用 `getattr` / `hasattr` 做兼容判断。
- 类型标注沿用 Python 2.7（网易 ModSDK 客户端运行环境）风格。
- 物品、配方等数据类统一通过 `ctx.Types` 获取，请勿直接 `import MEIScripts`。

**快速导航：**
[1. 组件 MeiApi](#component) · [2. 扩展基类 MeiExtension](#extension) · [3. 上下文 ctx](#ctx) · [4. ctx.Registry](#registry) · [5. ctx.Types](#types) · [6. ctx.UI](#ui) · [7. ctx.Utils](#utils) · [8. ctx.Const](#const) · [9. 其他 ctx 属性](#ctx-misc) · [10. 版本与限制](#limits)

---

<a id="component"></a>
## 1. 客户端组件 `MoreEnoughItems:MeiApi`

通过 `clientApi.CreateComponent(local_player_id, "MoreEnoughItems", "MeiApi")` 获取。玩家未安装 MEI 时返回 `None`（需判空）。详见 [01 §2](01-getting-started.md#component)。

| 方法 | 返回值 | 说明 |
|---|---|---|
| `GetExtensionCls()` | `type` | 获取扩展基类 `MeiExtension` |
| `RegisterExtension(cls)` | `bool` | 注册扩展**类**（非实例）；MEI 未就绪时自动排队，就绪后立即装配 |
| `GetApiVersion()` | `int` | 返回扩展 API 版本号，用于能力判断 |
| `GetModVersion()` | `str` | 返回 MEI 模组版本号，仅用于展示 |
| `IsReady()` | `bool` | MEI 是否已完成初始化（由于内部排队机制，通常无需手动检查） |
| `ListExtensions()` | `list` | 返回已加载扩展的 `(id, name, version, author)` 元组列表 |

---

<a id="extension"></a>
## 2. 扩展基类 `MeiExtension`

通过 `mei.GetExtensionCls()` 获取。详见 [01 §4](01-getting-started.md#lifecycle)。

```python
class MeiExtension(object):
    ID = ""              # 必填，带命名空间前缀（如 "yourmod:machines"）
    NAME = ""            # 显示名称（本地化键）
    DESCRIPTION = ""     # 简介（本地化键）
    AUTHOR = ""          # 作者
    VERSION = "0.0.1"    # 扩展自身版本
    MIN_API_VERSION = 1  # 要求的最低 MEI API 版本

    def OnInit(self, ctx): ...      # 最先执行：注册前置基础数据
    def OnRegister(self, ctx): ...  # 核心注册阶段：类型、来源、脚本、物品、界面等
    def OnReady(self, ctx): ...     # 全部扩展 OnRegister 完毕后：跨扩展追加操作
    def OnUnload(self, ctx): ...    # 退档或热重载前：注销本扩展注册的资源
```

**准入与隔离规则**：
- 必须满足 `ID` 含冒号 `:`、`ID` 未重复、`MIN_API_VERSION <= API_VERSION`、传入的是 `MeiExtension` 子类本身，否则拒绝加载并记录日志。
- 任一生命周期抛出异常时，MEI 捕获并输出 `[MEI/ext:<ID>]` 日志，仅跳过当前阶段，不影响其他扩展。

---

<a id="ctx"></a>
## 3. 上下文对象 `ctx`

传递给每个生命周期方法的唯一参数。每个扩展拥有独立的 `ctx` 实例（四个阶段共享同一份）。

| 属性 | 说明 | 参考章节 |
|---|---|---|
| `ctx.Registry` | 配方、物品、分组、搜索、筛选与标签注册查询 | [§4](#registry) |
| `ctx.Types` | 物品、配方、类型、来源、转移处理器、编辑器积木等数据类 | [§5](#types) |
| `ctx.UI` | 控件、槽位、绑定、界面挂载、放置目标、配方转移、操作、焦点与积木 | [§6](#ui) |
| `ctx.Utils` | 本地化、字符串转换、稳定哈希、缓存与分帧队列等工具 | [§7](#utils) |
| `ctx.Const` | 常用常量定义 | [§8](#const) |
| `ctx.Log` / `ctx.Extension` / `ctx.ApiVersion` / `ctx.Scripts` | 日志、扩展元信息、API 版本与逃生舱 | [§9](#ctx-misc) |

---

<a id="registry"></a>
## 4. `ctx.Registry`

<a id="source-registry"></a>
### 4.1 `SourceRegistry` — 配方类型与来源（[02 §2、§3](02-recipes.md#category)）

| 方法 | 返回值 | 说明 |
|---|---|---|
| `RegisterCategory(category)` | `bool` | 注册配方类型；重复 ID（含内置类型）将被拒绝并输出警告 |
| `UnRegisterCategory(category_id)` | `None` | 注销配方类型及其名下全部来源 |
| `RegisterSource(source)` | `bool` | 为已注册的类型挂载配方来源；对应类型不存在时返回 `False` |
| `UnRegisterSource(source)` | `None` | 注销单个配方来源 |
| `GetCategory(category_id)` | `RecipeCategory or None` | 获取已注册的配方类型 |
| `ListCategoryIds()` | `list` | 获取全部已注册的类型 ID |
| `GetSources(category_id)` | `list` | 获取指定类型下的全部配方来源 |
| `FindCategoriesByStation(item)` | `list` | 按 `(ItemId, AuxValue)` 反查该物品作为工作站关联的全部类型 |
| `Revision()` | `int` | **（建议探测）** 每次类型或来源变更时递增，可用于自定义缓存失效判断 |

<a id="recipe-ui-manager"></a>
### 4.2 `RecipeUIManager` — 配方页脚本（[03 §2](03-recipe-page.md#script)）

| 方法 | 返回值 | 说明 |
|---|---|---|
| `RegisterScript(category_id, script_cls, params=None)` | `bool` | 为类型绑定 `RecipeUIScript` 子类（重复注册同一类型会被拒绝）。`params` 支持 `{"max_rows": N}` 限制每页最大行数（[03 §10](03-recipe-page.md#single-row)） |
| `UnRegisterScript(category_id)` | `bool` | 注销该类型的配方页脚本 |
| `GetScriptData(category_id)` | `tuple or None` | 获取已注册的 `(script_cls, params)` |

<a id="recipe-manager"></a>
### 4.3 `RecipeManager` — 配方查询（[02 §7](02-recipes.md#query)）

| 方法 | 返回值 | 说明 |
|---|---|---|
| `QueryRecipe(item, query_by="output", types=None)` | `OrderedDict` | 按产物（`"output"`）或原料（`"input"`）查询配方，返回 `{category_id: [Recipe]}`（按 `sort_index` 与注册序排列）。`types` 可限定类型列表；查询工作站用途时自动包含其关联类型的全部配方 |
| `QueryRecipeFull(item, query_by="output", types=None)` | `(OrderedDict, set)` | **（建议探测）** 与 `QueryRecipe` 相同，额外返回仍在后台扫描全量表的类型 ID 集合 |
| `QueryAll(category_id)` | `(list, bool)` | **（建议探测）** 获取指定类型的全部配方及是否完整；引擎来源首次调用时启动分帧扫描，完成前返回 `complete=False` |
| `IsCategoryBuilding(category_id)` | `bool` | **（建议探测）** 判断指定类型的全量配方表是否仍在扫描中 |
| `GetDisplayText(category_id)` | `unicode` | 获取类型的本地化显示名称 |
| `GetDisplayItemData(category_id)` | `(str, int)` | 获取页签展示物品 `(item_id, aux)`（若图标为贴图则回退为首个工作站或书本） |
| `GetDisplayTexture(category_id)` | `str or None` | **（建议探测）** 若类型图标配置为贴图路径则返回该路径，否则返回 `None` |
| `GetAllCraftingTypes()` | `list` | 按 `sort_index` 排序的全部配方类型 ID |
| `GetCategory(category_id)` | `RecipeCategory or None` | 获取类型对象 |
| `GetCraftingStations(category_id)` | `list` | 获取类型的工作站列表 |
| `GetControlDef(category_id)` | `str or None` | 获取配方页控件定义 |
| `GetPreviewDef(category_id)` | `str or None` | 获取 Tooltip 配方预览控件定义 |

> **性能提示**：MEI 内部按物品缓存引擎查询结果，但缓存未命中时会同步向引擎发起查询，请避免在每帧或 UI 绑定回调中频繁调用。

<a id="item-manager"></a>
### 4.4 `ItemManager` — 物品表管理（[04 §1](04-items.md#immutable)）

| 方法 | 返回值 | 说明 |
|---|---|---|
| `AddItems(specs)` | `int` | 追加物品或变体（`list[ItemSpec]`），自动跳过重复项，返回实际新增数量 |
| `SetHidden(item_id, aux_value=0, hidden=True)` | `None` | 按 `(item_id, aux_value)` 在物品栏中隐藏或恢复显示（同时影响同键下带 `userData` 的变体） |
| `SetPlainHidden(item_id, aux_value=0, hidden=True)` | `bool` | **（建议探测）** 仅隐藏或恢复不带 `userData` / 附魔 / 耐久的原件（`Item.IsPlain`），保留同键下的特殊变体 |
| `IsHidden(item)` | `bool` | 判断物品当前是否隐藏 |
| `GetBrowsableItems(include_hidden=False)` | `list` | 返回物品栏可浏览物品列表（按 ID 排序）；`include_hidden=True` 包含隐藏物品 |
| `GetItems()` / `GetItemsById(item_id)` / `GetItemById(item_id)` / `GetItemsByName(name)` | `list` / `Item or None` | 查询只读 `Item` 对象 |
| `LookUpItem(item_id)` | `bool` | 判断指定物品 ID 是否存在于物品表中 |
| `ResolveTag(tag)` | `list` | 返回拥有指定物品 Tag 的 `Item` 列表（按物品表顺序，含同 ID 变体），底层优先查询引擎标签接口（见 [§4.9](#tag-lookup)） |
| `Version()` | `int` | 物品表或旁表（隐藏、分组等）每次变更时递增，派生缓存据此自动刷新 |
| `Touch()` | `None` | **（建议探测）** 手动递增版本号（`ItemOrganizer` 写操作已自动触发，通常无需调用） |

<a id="item-factory"></a>
### 4.5 `ItemFactory` — 物品与堆栈构造

| 方法 | 返回值 | 说明 |
|---|---|---|
| `GetStacksFromIds(item_ids, count=1)` | `list` | 将物品 ID 列表批量转换为 `aux=0` 的 `list[ItemStack]` |
| `GetItem(ItemId=..., AuxValue=...)` | `Item` | 按指定 ID 与附加值获取物品；ID 不在物品表中时抛出 `ValueError` |
| `GetItemStackFromItemDict(item_dict)` | `ItemStack` | 将 ModSDK 物品信息字典转换为 `ItemStack` |
| `LoadInfo(item_id, aux_value=0, enchanted=False)` | `ItemInfo or None` | **（建议探测）** 向引擎查询物品基础信息，引擎无法识别时返回 `None`。可将结果直接传入 `ItemSpec(info=...)` 避免重复查询 |

<a id="item-organizer"></a>
### 4.6 `ItemOrganizer` — 物品分组与类别（[04 §2](04-items.md#organizer)）

| 方法 | 返回值 | 说明 |
|---|---|---|
| `AddGroup(group, name="")` | `bool` | 新建分组（已存在时返回 `False`）。`name` 为本地化键，省略时显示分组 ID |
| `RemoveGroup(group)` | `bool` | **（建议探测）** 移除整个分组 |
| `SetGroupName(group, name)` | `None` | 修改分组显示名称的本地化键 |
| `AddGroupItem(group, item_id)` | `None` | 向分组添加单个物品 ID |
| `AddGroupItemFromList(group, item_ids)` | `None` | 向分组批量添加物品 ID |
| `RemoveGroupItem(group, item_id)` | `bool` | **（建议探测）** 从分组移除单个物品 ID；向共享分组追加过物品的扩展卸载时应使用此方法 |
| `GetGroupItems(group)` | `set / list` | 获取分组内的物品 ID |
| `GetGroupOrder(group)` | `list` | **（建议探测）** 按加入顺序返回分组内的物品 ID |
| `GetGroupName(group)` | `str` | 获取分组名称键 |
| `GetAllGroups()` | `dict / list` | 获取全部已注册分组 |
| `AddCategory(category)` / `RemoveCategory(category)` / `AddCategoryItem(category, item_id)` | — | 类别登记与注销（`RemoveCategory` 建议探测；目前仅作记录，物品栏暂未展示类别视图） |

**分组行为与共享分组键**：
- 物品栏未开启排序时，组内物品按加入顺序排列；开启排序后按排序规则排列。
- 增删分组、成员或改名会自动更新物品表版本号并即时刷新物品栏（展开/收起状态不触发版本号变更）。
- 同一物品被放入新分组时以后登记者为准。推荐在 `OnReady` 中将同类物品并入共享分组：
  - 创造栏原版分组：`minecraft:itemGroup.name.<name>`（如 `ore`、`pickaxe`、`sword`、`axe`、`shovel`、`hoe`、`helmet`、`chestplate`、`leggings`、`boots` 等）；
  - MEI 内置同类分组：`mei:group.ingot`、`mei:group.raw_ore`、`mei:group.nugget`、`mei:group.raw_ore_block`、`mei:group.mineral_block`、`mei:group.bucket`、`mei:group.torch`、`mei:group.egg`、`mei:group.froglight`、`mei:group.amethyst`、`mei:group.quartz_block`、`mei:group.prismarine`、`mei:group.nether_brick`、`mei:group.resin_block`、`mei:group.brick`、`mei:group.ice`、`mei:group.dirt`、`mei:group.moss`、`mei:group.vine`、`mei:group.fishing_rod`；
  - 跨模组约定共享分组：`mei:group.dust`（金属粉，本地化键 `mei.group.dust`，由首个用到的模组创建）。

<a id="search"></a>
### 4.7 `ItemSearchIndex` — 物品搜索（[04 §3](04-items.md#search)）

| 方法 | 返回值 | 说明 |
|---|---|---|
| `Search(query, include_hidden=False)` | `list` | 使用与搜索栏一致的语法检索 `list[Item]`；`include_hidden=True` 包含隐藏物品 |

<a id="item-filters"></a>
### 4.8 `ItemFilters` / `ItemFilter` / `ItemSort` — 筛选与排序（[04 §4](04-items.md#filters)）

> 本子模块整体**建议探测**。

| 方法 | 返回值 | 说明 |
|---|---|---|
| `AddFilter(filter_id, name, test, order=90, additive=False)` | `bool` | 注册筛选项：`name` 为本地化键（无匹配时原样显示），`test(item) -> bool`，重复 ID 被拒。`additive=True` 表示加法筛选（从隐藏物品中召回命中项） |
| `AddSort(sort_id, name, key, order=90)` | `bool` | 注册排序规则：`key(item)` 返回可比较值，返回 `None` 排在末尾 |
| `RegisterFilter(ItemFilter(...))` / `RegisterSort(ItemSort(...))` | `bool` | 传入对象形式的完整注册接口 |
| `UnregisterFilter(filter_id)` / `UnregisterSort(sort_id)` | `bool` | 注销筛选项或排序规则 |
| `ListFilters()` / `ListSorts()` | `list` | 按 `order` 排序返回全部已注册项 |
| `Apply(items, filter_ids=(), sort=None)` | `list` | 对物品列表执行筛选与排序；`sort` 格式为 `(sort_id, "asc" / "desc")` |

内置参考顺序：筛选为防具、武器、食物、有耐久、可附魔、已附魔、不可堆叠、模组物品（`order` 为 `10 ~ 80`；原版扩展「燃料」为 `35`；加法项「隐藏物品」为 `1000`）；排序为名称、ID、攻击力、护甲值、耐久、营养值、最大堆叠、挖掘等级（原版扩展「燃烧时长」为 `65`）。

<a id="tag-lookup"></a>
### 4.9 `TagLookup` — 按 Tag 查询物品与方块

> 本子模块整体**建议探测**。

MEI 直接对接 ModSDK 3.10+ 提供的 `LookupItemsByItemTag` / `LookupBlocksByBlockTag`（支持 `netease_tags`、`#` 嵌套引用自动展开、多模组同名合并与原版 Tag），并在低版本引擎上自动降级。

| 方法 | 返回值 | 说明 |
|---|---|---|
| `ItemIds(tag)` | `frozenset` | 返回拥有该物品 Tag 的物品 ID 集合；引擎不支持或调用失败时降级读取物品信息中的 tags |
| `BlockNames(tag)` | `frozenset` | 返回拥有该方块 Tag 的方块名集合（ModSDK 3.10 之前返回空集） |
| `EngineHas(kind="item")` | `bool` | 判断当前引擎是否支持按 Tag 查询（`kind` 为 `"item"` 或 `"block"`） |

查询结果按 Tag 缓存，物品表版本更新（如重进世界）时自动失效。若需要 `Item` 实例列表，请使用 `ItemManager.ResolveTag(tag)`。

---

<a id="types"></a>
## 5. `ctx.Types`

| 名称 | 说明 | 指南 |
|---|---|---|
| `Item` / `ItemStack` / `Stack` / `ItemAttr` / `ItemInfo` / `ItemSpec` | 物品模型（`Item` 只读；`IsPlain` 建议探测）、堆栈、条目基类、属性、信息与新增描述 | [04 §1](04-items.md#immutable) |
| `Ingredient` / `IngredientLike` | 配方槽位候选项，支持 Tag 折叠、数量与概率 | [02 §4](02-recipes.md#recipe) |
| `Recipe` | 配方对象（属性：`Type` / `Inputs` / `Outputs` / `Catalysts` / `Data` / `Id`） | [02 §4](02-recipes.md#recipe) |
| `RecipeCategory` | 配方类型定义（含 `page_host`、`tree` 等可选参数） | [02 §2](02-recipes.md#category) |
| `RecipePageHost` | **（建议探测）** 托管配方页基类（`CONTAINER`、`TREE`、`PageSize` / `Show` / `Hide` / `Tick` / `RecipeAt`） | [03 §9](03-recipe-page.md#hosted) |
| `RecipeSource` / `StaticRecipeSource` | 配方来源抽象基类与静态表实现 | [02 §3](02-recipes.md#source) |
| `TransferHandler` / `TransferRequest` / `TransferSlot` / `TransferError` | **（建议探测）** 配方转移处理器基类、材料清单、单格明细与错误/提醒对象 | [05 §3](05-screens-and-tools.md#transfers) |
| `BlockType` / `BlockProp` | **（建议探测）** MEI 编辑器自定义积木基类与属性描述 | [05 §7](05-screens-and-tools.md#blocks) |
| `register_recipe_class` / `get_recipe_class` / `keys` | 自定义 `Recipe` 子类序列化登记与物品键工具 | [02 §4](02-recipes.md#recipe) |

常用读取方法速查：
- **`Recipe`**：`GetInputs()`、`GetOutputs()`、`GetPrimaryOutput()`、`GetByproducts()`、`GetCatalysts()`、`GetShownCatalysts()`、`GetShape()`（有序配方返回 `(width, height)`，无序返回 `None`）。
- **`Ingredient`**：`get_stacks()`、`get_amount()`、`get_chance()`、`get_tag_id()`、`first()`、`accepts(stack)`、`is_empty()`。

---

<a id="ui"></a>
## 6. `ctx.UI`

<a id="ui-controls"></a>
### 6.1 `ctx.UI.Controls` — 控件封装

导出的控件类：`ItemPanel`、`MultiItemPanel`、`GroupItemPanel`、`BroderItemPanel`、`ItemsGrid`、`HistoryItemsGrid`。

- **`ItemPanel`**：`SetLore(lines)`、`AddLore(line)`（[03 §5](03-recipe-page.md#lore)）、`AddMirror(control)`（建议探测）、`Controls()`。
- **`MultiItemPanel`**：`Candidates`、`Current`、`Select(i, manual=True)`、`Next()`、`Prev()`、`AutoRotate`、`ResumeRotate()`、`AddListener(fn)`、`RemoveListener(fn)`（[03 §7](03-recipe-page.md#multi)）。
- **底层绑定器 `Bindings`**：`ItemsGrid` / `HistoryItemsGrid` / `RecipesGridBind` / `RecipeActionBind` 均通过 `Bindings`（`ScreenBinder`）管理绑定，提供 `Bind(callback, flag, binding_name, collection_name=None)`（返回句柄）与 `Unbind(handle)`。

<a id="ui-slots"></a>
### 6.2 `ctx.UI.Slots` — 槽位渲染与自定义类型（[03 §3、§6](03-recipe-page.md#slots)）

| 成员 | 说明 |
|---|---|
| `render_slot(control, slot, kind=None)` | 渲染单格并返回面板对象（0 候选画空槽，1 候选画普通格，多候选画轮播格）；渲染非物品空槽时通过 `kind` 指定类型 |
| `resolve_input_slot(recipe, ui_index, columns)` | 将网格下标映射为对应的 `Ingredient`（有序配方保持原宽，无序配方按序平铺） |
| `Register(kind, panel_cls, multi_cls=None)` | 注册自定义条目类型的单格面板与可选轮播面板 |
| `Unregister(kind)` | **（建议探测）** 注销自定义条目类型 |
| `DEFAULT_KIND` | 默认物品类型常量 `"item"` |

<a id="ui-binding"></a>
### 6.3 `ctx.UI.Binding` — 配方页脚本与动作绑定（[03 §2、§8](03-recipe-page.md#script)）

导出：`RecipeUIScript`（脚本基类）、`RecipeBinder`（`@RecipeBinder.Group(prefix_list)` 装饰器，`prefix_list` 不得为空）、`RecipesGridBind`、`RecipeAction`、`RecipeActionBind`、`ActionButton`、`ActionContext`。

<a id="ui-screens"></a>
### 6.4 `ctx.UI.Screens` — 界面挂载（[05 §1](05-screens-and-tools.md#screens)）

> 本子模块整体**建议探测**。适用于原版界面、`netease:block_container` 界面及 `RegisterUI` + `PushScreen` 自定义界面。

| 方法 | 返回值 | 说明 |
|---|---|---|
| `Register(screen_def, params=None)` | `bool` | 注册界面挂载配置 |
| `Unregister(screen_def)` | `bool` | 注销界面挂载配置 |
| `IsRegistered(screen_def)` | `bool` | 判断界面是否已注册 |
| `GetParams(screen_def)` | `dict or None` | **（建议探测）** 返回已注册参数的浅拷贝，未注册返回 `None` |

**`params` 配置项（均可选）**：

| 参数 | 默认值 | 说明 |
|---|---|---|
| `ContentPaths` | `["/"]` | 需避让的控件路径列表（相对 `RootPath`），首项为主内容；`[]` 表示不避让 |
| `Conditions` | `{}` | `{path: condition(get) -> bool}`，按需补充控件的避让条件 |
| `MainPath` | `ContentPaths[0]` | 主内容区路径 |
| `VisibleControlPath` | `MainPath` | 内嵌打开配方页时隐藏的控件路径 |
| `AllowChangeVisible` | `True` | 是否允许隐藏上述控件（支持布尔值或 `{"main_content_control": False}`） |
| `RootPath` | 原版根面板 `.../root_screen_panel` | MEI 覆盖层挂载点及上述相对路径的基准 |
| `MountMode` / `mount_mode` | `"full"` | 挂载形态：`"full"`（两侧栏）、`"float"`（悬浮窗起步）、`"headless"`（静默仅快捷查询）、`"none"`（黑名单禁止挂载） |
| `RecipeTarget` / `recipe_target` | `headless` 为 `"screen"`，其余 `"inline"` | 查配方展示目标：`"inline"`（当前界面内嵌）或 `"screen"`（跳转 MEI 独立界面；`headless` 下强制为 `"screen"`） |

<a id="ui-drops"></a>
### 6.5 `ctx.UI.Drops` — 工具模式放置目标（[05 §2](05-screens-and-tools.md#drops)）

> 本子模块整体**建议探测**。

| 方法 / 常量 | 返回值 | 说明 |
|---|---|---|
| `Register(screen_def, path, callback, alias=None, point=False, accepts=None)` | `token or None` | 注册放置目标。`screen_def` 传 `ANY_SCREEN` 或 `None` 匹配所有界面；`path` 为界面根路径；命中后调用 `callback(alias_or_path, item_stack)`，`point=True` 时追加全局坐标 `(x, y)`；`accepts(item_stack) -> bool` 返回 `False` 时跳过该目标 |
| `Unregister(token)` | `bool` | 注销单个放置目标 |
| `UnregisterAll()` | `int` | 注销本扩展名下全部放置目标（卸载时 MEI 也会自动清理） |
| `Held()` | `ItemStack or None` | 获取当前界面在工具模式下拿起的物品堆栈 |
| `ANY_SCREEN` | `"*"` | 匹配任意界面的通配符 |

**回调返回值约定**：`None` / `True` 表示接收并放下手中物品；`False` 表示拒收且不放下；非空字符串表示拒收并通过引擎 tip 消息向玩家提示该文案；抛异常视为拒收并记录日志。

<a id="ui-actions"></a>
### 6.6 `ctx.UI.Actions` — 主动操作与查询（[05 §4](05-screens-and-tools.md#actions)）

> 本子模块整体**建议探测**。作用于当前已挂载 MEI 的界面，无挂载界面时返回 `False` / `None`。**请勿在 UI 绑定回调中直接调用。**

| 方法 | 返回值 | 说明 |
|---|---|---|
| `ShowRecipes(item, category=None, open_screen=False)` | `bool` | 打开物品的合成配方页；`category` 可指定初始页签；`open_screen=True`（建议探测）在无挂载界面时打开 MEI 独立界面 |
| `ShowUses(item, category=None, open_screen=False)` | `bool` | 打开物品的用途页（工作站自动包含关联类型的全部配方） |
| `OpenTree(item, count=1)` | `bool` | 计划于下一拍打开目标数量为 `count` 的配方树 |
| `ItemAt(x, y)` | `Item or None` | 获取屏幕全局坐标 `(x, y)` 处的物品（兼容 MEI、原版与其他模组槽位） |
| `ItemUnderCursor()` | `Item or None` | 获取 PC 当前光标下的物品 |
| `Mode()` | `str` | 返回当前模式（`ctx.Const.ModeConst.Normal / Tool / Cheat`） |
| `CheatAllowed()` | `bool or None` | 返回服务端最近一次回复的作弊权限（操作员）状态 |
| `IsBookmarked(item)` / `SetBookmarked(item, on=True)` | `bool` | 查询或修改当前页签的物品收藏状态（修改后即时刷新收藏栏） |
| `ClickItem(item, path=None, secondary=False)` | `bool` | **（建议探测）** 延迟到下一帧调用，按 MEI 原生槽位规则处理点击（工具/作弊模式优先接管；触屏开二级菜单；PC 左键查来源、右键查用途）。`path` 为物品渲染器的根路径 |
| `OpenItemMenu(item, path)` | `bool` | **（建议探测）** 在指定物品渲染器旁直接打开触屏二级操作菜单 |
| `RefreshRecipes(category=None)` | `bool` | **（建议探测）** 若当前正展示指定类型（省略表示当前查看类型），保留页码重建配方页（修改 `ControlDef` 后使用） |
| `GetSearchText()` / `SetSearchText(text)` | `str or None` / `bool` | **（建议探测）** 读取或修改物品栏搜索框文本（修改后立即触发搜索） |
| `HoverText(item, lore=None)` | `str` | **（建议探测）** 生成与 MEI 原生槽位一致的悬停文字（物品基础信息 + `lore` + 设置中的 ID/命名空间行） |

<a id="ui-transfers"></a>
### 6.7 `ctx.UI.Transfers` — 按界面注册的配方转移（[05 §3](05-screens-and-tools.md#transfers)）

> 本子模块整体**建议探测**。

| 方法 | 返回值 | 说明 |
|---|---|---|
| `Register(screen_def, handler, categories=None, accepts=None)` | `token or None` | 为已挂载 MEI 的 `screen_def` 注册转移处理器。`handler` 为 `TransferHandler` 子类或鸭子类型对象（亦兼容旧版 `callback(Recipe)` 函数）；`categories` 为类型 ID 列表或单个字符串（`None` 表示全部类型）；`accepts(Recipe) -> bool` 提供额外过滤 |
| `Request(recipe, grid=None)` | `TransferRequest` | 按当前背包内容计算一条配方的材料清单；`grid=(cols, rows)` 按网格排布 |
| `Unregister(token)` | `bool` | 注销单个处理器 |
| `UnregisterAll()` | `int` | 注销本扩展名下全部处理器（卸载时 MEI 也会自动清理） |

**处理器接口（鸭子类型，类属性均可省略取默认值）**：

| 成员 | 默认值 | 说明 |
|---|---|---|
| `GRID` | `None` | `(cols, rows)` 网格维度，按 `resolve_input_slot` 展开；`None` 按配方输入顺序排列 |
| `CONSUMES` | `True` | `True` 表示消耗背包物品（默认 `Check` 在材料不足时置灰）；`False` 表示仅写入配方 |
| `HINT` | `""` | `+` 按钮可用时的悬停提示 |
| `SCREEN_HINT` | `""` | **（建议探测）** 玩家未打开目标界面时 `+` 置灰显示的悬停提示 |
| `Check(request)` | 内置检查 | 返回 `None`/`True` 允许点击；`False`/字符串/`TransferError(blocking=True)` 置灰禁用；`TransferError(blocking=False)` 允许点击并提示缺料 |
| `Transfer(request)` | 必填 | 返回 `True` 表示成功（自动关闭配方页）；返回 `False`/字符串/`TransferError` 表示失败并在配方页顶栏短暂提示原因 |

同界面同类型下后注册者优先级更高，且优先于类型自身的转移策略。检查结果按 `Recipe.Id` 缓存，在翻页、切换类型或转移完成后刷新。

<a id="ui-focus"></a>
### 6.8 `ctx.UI.Focus` — 焦点提供器（[05 §4.1](05-screens-and-tools.md#focus)）

> 本子模块整体**建议探测**。仅用于绘制在 **MEI 覆盖层内部** 的自绘物品格；普通模组界面无需注册。

| 方法 | 返回值 | 说明 |
|---|---|---|
| `Register(provider)` | `token or None` | 注册探针 `provider(x, y)`（全局坐标）。返回 `None` 表示不归管辖；返回单个或列表形式的根控件路径交由 MEI 沿内置规则扫描物品渲染器；直接返回 `(Item 或 (id, aux), renderer_path)` 表示直接命中。查询优先级：MEI 原生格 → 已注册提供器（按注册顺序）→ 其他界面 |
| `Unregister(token)` | `bool` | 注销单个提供器 |
| `UnregisterAll()` | `int` | 注销本扩展名下全部提供器（卸载时 MEI 也会自动清理） |

<a id="ui-blocks"></a>
### 6.9 `ctx.UI.Blocks` — MEI 编辑器自定义积木（[05 §7](05-screens-and-tools.md#blocks)）

> 本子模块整体**建议探测**。即使玩家在设置中关闭「启用自定义配方」，积木注册仍正常执行，不会产生错误。

| 方法 | 返回值 | 说明 |
|---|---|---|
| `Register(block_type)` | `bool` | 注册 `BlockType` 实例。ID 需带命名空间且仅含 ASCII 字符；ID 冲突（含内置积木）时拒绝并记录日志 |
| `Unregister(block_id)` | `bool` | 仅可注销本扩展自己注册的积木 |
| `UnregisterAll()` | `int` | 注销本扩展名下全部积木（卸载时 MEI 也会自动清理） |
| `Get(block_id)` / `List()` | `BlockType or None` / `list` | 查询单个或按控件池排序的全部积木 |

#### `BlockType` 构造与成员

```python
BlockType(
    block_id,
    name_key,
    control_def,
    size=(18, 18),
    limit=4,
    holds=False,
    props=None,
    icon=None,
    sort_index=0,
    unit="",
)
```

| 成员 | 说明 |
|---|---|
| `Id` / `NameKey` / `Icon` | 唯一 ID、名称本地化键、控件池图标贴图路径 |
| `ControlDef` | 积木 JSON 控件定义名。**必须左上角锚点**；支持变尺寸时使用绝对尺寸 |
| `Size` / `SizeOf(block)` | 默认尺寸；尺寸依赖属性变化时覆写 `SizeOf(block)` |
| `Limit` | 单页允许放置的该类积木上限（整页所有积木总上限为 192 块） |
| `Holds` / `Unit` | `holds=True` 表示承载配方槽位（原料/产物/催化剂），由 MEI 管理角色与编号并通过 `view.Entry` 传入；`unit` 为数量单位（如 `"mB"`） |
| `Props` | `list[BlockProp]`，编辑器左侧属性栏据此自动生成配置项（位置与角色由 MEI 内置管理） |
| `Paint(view)` | 渲染回调（排版、物品或字段变化时触发）；抛异常仅跳过当前积木并记录日志 |
| `IsAnimated(block)` / `Tick(view, ticks)` | 声明是否需要动画节拍及 0.2 秒节拍回调 |
| `ShownItem(view)` | 返回该积木展示的物品以接入 MEI 悬停与点击交互；默认返回 `view.Stack`，非槽位积木可覆写 |
| `TEMPLATE` | 可选类属性 `{(op, sub_path): default_value}`，声明 JSON 初始状态以跳过首次渲染时的冗余写操作（`op` 支持 `visible` / `text` / `tcolor` / `item` / `hover` / `sprite` / `color` / `alpha` / `clip` / `size`）。必须与 JSON 默认值严格一致，省略亦可正常运行 |
| `Normalize(block)` / `Defaults()` / `Prop(key)` | 规范化积木字典（保留未声明键）、获取默认属性字典、查询属性定义 |

#### `BlockProp`

```python
BlockProp(
    key, kind, name_key="", default=None, choices=None,
    minimum=0, maximum=255, step=1, max_length=32, ascii_only=False,
)
```

支持的属性类型 `kind`：
- `BlockProp.INT`：整数步进调节；
- `BlockProp.CHOICE`：枚举左右切换，需传入 `choices=[(value, name_key), ...]`；
- `BlockProp.BOOL`：开关；
- `BlockProp.TEXT`：文本输入（支持 `{字段名}` 占位符，`ascii_only=True` 仅允许 ASCII）；
- `BlockProp.FIELD`：绑定当前配方页的某个数值字段（或留空）；
- `BlockProp.ITEM`：物品选择器（支持从物品栏点选或输入 `namespace:name[:aux]`，存为 `{"id", "aux"[, "attr"]}` 或 `None`，在 `Paint` 中通过 `view.PropItem(key)` 读取 `Item`）。

#### `Paint` / `Tick` 中的 `view` 对象

| 类别 | 成员 | 说明 |
|---|---|---|
| **只读状态** | `Data` / `Size` / `Control` / `Path` | 规范化后的积木属性字典（只读）、当前尺寸、控件实例与路径 |
| **槽位数据** | `Entry` / `Stack` / `Stacks` / `Amount` / `Chance` / `Role` / `Number` / `Label` | 承载槽位的 `Ingredient`、当前轮播显示的 `ItemStack`、全部候选、数量、概率、角色、同角色序号（从 0 起）与编辑器占位标签 |
| **数值字段** | `Fields` / `FieldValue(f)` / `FieldText(f)` / `FieldRatio(f)` / `Format(text)` | 配方数值字段表、单字段值、格式化文本、占本页最大值的比例、`{字段}` 模板替换 |
| **辅助查询** | `Editing` / `Ticks` / `EntryLore()` / `EntryHoverText()` / `PropItem(key)` / `HoverOf(item, lore=None)` | 是否处于编辑器排版状态、当前节拍、槽位说明/悬停文本、物品属性解析与标准悬停文本生成 |
| **控件写入** | `SetText(sub, text, color=None)` / `SetSprite(sub, texture)` / `SetColor(sub, rgb)` / `SetAlpha(sub, a)` / `SetVisible(sub, on)` | 写入文本、贴图、颜色、透明度（仅 image/label 生效）与显隐（`sub=""` 表示自身，仅在值变化时写入） |
| **布局与交互** | `SetSize(sub, (w, h))` / `SetClip(sub, ratio)` / `Replay(sub)` / `SetItem(sub, stack)` / `SetHoverText(sub, text)` | 尺寸、进度裁剪（JSON 需写 `clip_direction` 且不写 `clip_ratio`）、重播 JSON 动画、渲染物品（`None` 隐藏）、设置 `common.hover_text` 文本 |

> **渲染与层级约定**：
> - `view` 的所有写入方法均不立即刷新屏幕（MEI 在整轮绘制结束后统一刷新）。**请勿在 `Paint` 中直接调用会强制刷新整屏的原生控件接口**（如 `SetVisible(on, True)`、`CreateChildControl(..., True)`）。
> - 背景装饰类积木请设置较低的 JSON `layer`（参考 MEI 内置层级：底框 `0`、图片与数值条 `1`、物品格 `2`），避免在编辑器中遮挡槽位点击。
> - 承载槽位的可点击积木请在 JSON 中参照 `MeiBlocks.slot` 添加按钮并映射 `button.mei.block.primary` / `button.mei.block.secondary`（不要填写 `sound_volume`）。

---

<a id="utils"></a>
## 7. `ctx.Utils`

| 工具 | 说明 |
|---|---|
| `localize(key)` | 将 `.lang` 键转为本地化 `unicode` 文本，无匹配时返回键本身 |
| `native_str(text)` / `to_native(value)` | 将 `unicode`（或嵌套容器中的 `unicode`）转为 UTF-8 `str`；**传给 ModSDK 引擎前务必转换** |
| `error_text(e)` | 安全格式化异常信息供日志使用，永不抛异常 |
| `stable_text` / `stable_digest` / `recipe_id` | 跨运行环境一致的稳定文本规范化、摘要与配方 ID 生成工具 |
| `dedupe` / `Page` / `TagParser` | 列表保序去重、分页计算、Tag 语法解析 |
| `LRUHistory` / `LRUCache` / `BudgetQueue` | LRU 历史记录、LRU 缓存、分帧预算任务队列 |
| `logger` | MEI 日志器（适用于脱离 `ctx.Log` 的模块级代码） |

---

<a id="const"></a>
## 8. `ctx.Const`

| 常量组 | 说明 |
|---|---|
| `NameConst` | 命名空间与模块名常量 |
| `QueryConst` | 配方查询方向：`Output = "output"`、`Input = "input"` |
| `ModeConst` | 交互模式：`Normal` / `Tool` / `Cheat` |
| `CollectionConst` / `BindingConst` / `PanelProtoConst` | 网格集合名、绑定名与面板原型常量 |
| `RecipeDetailsPath` / `ItemsSidebarPath` / `ItemsBrowserPath` / `UiPathConst` | MEI 内置 UI 常用路径常量 |

---

<a id="ctx-misc"></a>
## 9. 其他 `ctx` 属性

- **`ctx.Log`**：提供 `info` / `warn` / `error` 方法，自动附加 `[MEI/ext:<你的 ID>]` 前缀。
- **`ctx.Extension`**：当前扩展实例自身。
- **`ctx.ApiVersion`**：当前 MEI 的 `API_VERSION` 整数值。
- **`ctx.Scripts`**：**非正式 API（逃生舱）**，指向 `MEIScripts` 内部包。不承诺任何向后兼容性，MEI 内部重构随时可能导致依赖失效。如确实缺少公共能力，请提交 Issue（[01 §7](01-getting-started.md#ask)）。

---

<a id="limits"></a>
## 10. 版本策略与已知限制

- **区分三个版本号**：`Api.GetApiVersion()` 用于能力判断（仅破坏性变更时递增）；`Api.GetModVersion()` 仅用于界面展示；`MeiExtension.VERSION` 为你自身扩展的版本。`MIN_API_VERSION` 填写你实际依赖的最低 API 版本。
- **仅客户端扩展**：MEI 的扩展体系全部运行在客户端，不提供服务端扩展接口（自定义机器的物品搬运请通过你自己的网络包交由你自己的服务端执行）。
- **禁止覆盖已有配方类型**：重复注册已存在的 `category_id` 或重复为同一类型注册 `RecipeUIScript` 均会被拒绝。如需向原版或其他模组类型补充配方或工作站，请在 `OnReady` 中通过 `RegisterSource` / `AddStation` 追加。
