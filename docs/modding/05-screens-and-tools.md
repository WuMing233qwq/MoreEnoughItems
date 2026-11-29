# 05 · 界面集成与交互工具

> 上一篇：[04 · 物品与物品栏](04-items.md) · 接口速查：[API 参考](api.md)

<a id="screens"></a>
## 1. 将 MEI 挂载到自定义界面：`ctx.UI.Screens`（[API §6.4](api.md#ui-screens)）

原版工作台、熔炉、箱子等界面旁的 MEI 物品栏与收藏栏均通过 `ctx.UI.Screens` 注册。第三方界面（无论是 `netease:block_container` 容器界面，还是通过 `RegisterUI` + `PushScreen` 打开的自定义界面）使用完全相同的接口接入：

```python
def OnRegister(self, ctx):
    screens = getattr(ctx.UI, "Screens", None)  # 建议探测
    if screens is None:
        return
    if screens.Register("YourMachineUI.main", {"ContentPaths": ["/root_panel"]}):
        self.RegisteredScreens.append("YourMachineUI.main")


def OnUnload(self, ctx):
    for screen_def in self.RegisteredScreens:
        ctx.UI.Screens.Unregister(screen_def)
    self.RegisteredScreens = []
```

> **注意**：ModSDK 在退出存档时会清空界面代理注册表，因此每次进入世界都必须重新调用 `Register`（放在 `OnRegister` 中即可自动满足）。

### 挂载参数说明（均可选）

- **`ContentPaths`**：需要 MEI 避让的控件路径列表（相对于 `RootPath`，默认指向界面的 `$screen_content` 层），首项视为「主内容区」。传入 `[]` 表示无需避让，物品栏铺满屏幕。
- **`Conditions`**：`{path: condition(get) -> bool}`。用于补充判断某个区域是否真的处于可见占位状态（常见于隐藏时仅移出屏幕但 `GetVisible()` 仍为 `True` 的控件，例如原版配方书页签）：
  ```python
  def BookShown(get):
      # get(path) 基于 RootPath 获取同一界面内的控件，不存在时返回 None
      book = get("/content_stack_panel/recipe_book")
      return book is not None and book.GetVisible()

  params = {
      "ContentPaths": ["/main_panel", "/content_stack_panel/recipe_book/tab_navigation_panel"],
      "Conditions": {
          "/content_stack_panel/recipe_book/tab_navigation_panel": BookShown,
      },
  }
  ```
  条件函数抛出异常时视为「不避让」；同一条件函数在同一轮布局计算中只执行一次。
- **`VisibleControlPath` / `AllowChangeVisible`**：打开内嵌配方页时需要隐藏的控件路径（默认为主内容区）以及是否允许隐藏。
- **`RootPath`**：MEI 覆盖层的挂载根节点（原版界面默认为 `.../root_screen_panel`），上述路径均以此为基准。
- **`MountMode`**（兼容蛇形命名 `mount_mode`，默认 `"full"`）：指定挂载形态：
  - `"full"`：完整挂载两侧物品栏与收藏栏（支持自适应避让与窄屏收起）；
  - `"float"`：默认以悬浮窗形态启动（展开时带半透明底罩、不避让原界面，适合布局紧凑的界面）；
  - `"headless"`：静默挂载（不创建侧边栏或悬浮窗，仅保留焦点探针与快捷键查询，触发查询时跳转到 MEI 独立界面）；
  - `"none"`：禁止挂载（黑名单，即使用户在设置中开启「未支持界面挂载方式」也不会注入）。
- **`RecipeTarget`**（兼容蛇形命名 `recipe_target`）：打开配方页的方式：
  - `"inline"`：在当前界面内嵌打开（除 `headless` 外的默认值）；
  - `"screen"`：跳转到 MEI 独立空界面打开（`MountMode="headless"` 下强制为此项）。

> **物品格识别约定**：若希望 MEI 的触屏查找模式和 `ctx.UI.Actions.ItemAt` 能自动识别你界面中的物品槽位，请确保物品渲染器控件名包含 `item` 或直接命名为 `renderer`。

<a id="drops"></a>
## 2. 工具模式放置目标：`ctx.UI.Drops`（[API §6.5](api.md#ui-drops)）

收藏栏左上角提供三种交互模式：普通模式 / 工具模式（黄色）/ 作弊模式（红色）。在**工具模式**下，玩家点击 MEI 中的任意物品即可将其「拿起」，随后点击你注册的界面控件时，MEI 会触发对应回调。该机制非常适合实现机器过滤槽配置、样板编辑器填格等跨模组交互。

```python
def OnRegister(self, ctx):
    drops = getattr(ctx.UI, "Drops", None)  # 建议探测
    if drops is None:
        return
    base = "/variables_button_mappings_and_controls/safezone_screen_matrix/inner_matrix/safezone_screen_panel/root_screen_panel"
    drops.Register("YourMachineUI.main", base + "/main/filter_slot", self.OnDropFilter, alias="filter")
    drops.Register("YourMachineUI.main", base + "/main/grid", self.OnDropGrid, alias="grid", point=True)
    drops.Register(
        "YourMachineUI.main",
        base + "/main/blocks",
        self.OnDropBlock,
        alias="blocks",
        accepts=lambda stack: IsBlock(stack),
    )


def OnDropFilter(self, name, stack):
    # name 为注册时传入的 alias（未指定则为控件路径）；stack 为数量 1 的 ItemStack
    SetFilter(stack.Item.ItemId, stack.Item.AuxValue)


def OnDropGrid(self, name, stack, pos):
    # point=True 时额外传入点击的全局坐标 pos=(x, y)
    cell = CellAt(pos)  # 建议按各格子的全局矩形判断，不要按网格尺寸均分（避免忽略格子间隙）
    if cell is None:
        return False    # 返回 False 表示拒收，玩家手中物品不会放下
    ...


def OnDropBlock(self, name, stack):
    if stack.Item.ItemId in self.Blocks:
        return "该方块已在列表中"  # 返回字符串表示拒收并通过引擎 tip 提示原因
    ...
```

要点说明：

- **前提与路径**：目标界面需先通过 `ctx.UI.Screens` 挂载 MEI（[§1](#screens)）。控件路径从界面最顶层算起（与 `ScreenNode.GetBaseUIControl` 一致）。多个可见目标重叠命中时，面积最小的目标优先响应。
- **回调返回值**：
  - `None` 或 `True`：接收成功，放下玩家手中物品；
  - `False`：拒收，保持玩家手中物品以便继续点选其他目标；
  - 非空字符串：拒收并通过引擎 tip 消息向玩家提示原因；
  - 抛出异常：视为拒收并记录日志。
- **`accepts(ItemStack) -> bool`**：用于前置过滤。返回 `False` 时相当于该目标不存在，外层嵌套的其他目标仍可接管此次点击。如果需要向玩家说明拒收原因，建议放在回调中返回字符串提示。
- **仅支持 `ItemStack`**：收藏的配方或配方树会传递其展示图标对应的物品；流体等非物品 `KIND` 条目无法在工具模式下拿起。
- **高亮放置区与滚动列表**：可通过 `drops.Held()` 获取当前拿起的物品堆栈，在界面帧更新中据此高亮可放置区域。对于覆盖滚动列表的放置目标，请在回调中逐行比对各行控件的全局矩形，不要用固定行高推算。
- **卸载**：支持 `Unregister(token)` / `UnregisterAll()`；扩展卸载时 MEI 也会自动兜底清理本扩展名下的全部放置目标。

<a id="transfers"></a>
## 3. 配方转移处理器（`+` 按钮）：`ctx.UI.Transfers`（[API §6.7](api.md#ui-transfers)）

当你的自定义界面处于打开状态、且玩家在配方页点击某条配方的 `+` 按钮时，MEI 会将转移请求交给你注册的**转移处理器**：

1. MEI 根据配方与玩家当前背包，计算好详细的材料清单（`TransferRequest`），包括每格需求、背包已有量、优先命中的候选项以及多格争抢同一物品时的配额分配；
2. MEI 调用处理器的 `Check(request)` 判断 `+` 按钮是否可点击以及悬停提示内容；
3. 玩家点击后，MEI 调用 `Transfer(request)`。需要搬运物品的机器应在此向自己的服务端发包并执行安全校验与物品移动；仅记录配方的样板/编码器/过滤器则直接更新界面即可。

### 样板 / 编码器示例（不消耗材料）

```python
class PatternHandler(object):
    # 也可以继承 ctx.Types.TransferHandler 以获得默认属性与默认 Check 实现
    GRID = (3, 3)               # 按 3×3 网格展开配方；省略则按配方输入顺序排列
    CONSUMES = False            # 仅记录配方、不消耗背包物品
    HINT = "§7将此配方写入样板"   # 可点击时的悬停提示
    SCREEN_HINT = "§7打开样板界面后可用"  # 玩家未打开本界面时置灰显示的提示

    def Check(self, request):
        if request.Recipe.GetShape() == (4, 4):
            return "§7样板仅支持 3×3 配方"
        return None

    def Transfer(self, request):
        cells = [request.Cell(i) for i in range(9)]
        WriteCells([(c.Stack.Item.ItemId, c.Stack.Item.AuxValue) if c else None for c in cells])
        return True  # 返回 True 后 MEI 会自动关闭配方页回到你的界面


def OnRegister(self, ctx):
    transfers = getattr(ctx.UI, "Transfers", None)  # 建议探测
    if transfers is None:
        return
    self.TransferToken = transfers.Register(
        "YourPatternUI.main",
        PatternHandler(),
        categories=["crafting_table"],
    )
```

### 实体机器示例（消耗材料，允许部分填充）

对于允许「材料不全时先把已有材料放进去」的机器，可返回 `blocking=False` 的 `TransferError`（按钮保持可点击，悬停时列出缺失材料）：

```python
class MachineTransferHandler(object):
    CONSUMES = True

    def Check(self, request):
        if not request.Complete():
            return ctx.Types.TransferError(
                message="§7缺少部分材料，对应槽位将留空",
                missing=request.Missing(),
                blocking=False,
            )
        return None

    def Transfer(self, request):
        x, y, z = self.OpenMachinePos()  # 你自行记录的当前打开机器坐标
        times = request.MaxTimes() if request.Max else 1
        YourTransferPacket(x, y, z, RecipeKeyOf(request.Recipe), times).send()
        return True
```

### 关键细节

- **`TransferRequest` 与 `TransferSlot`**：
  - `request` 提供 `Recipe`、`CategoryId`、`ScreenDef`、`Slots`（声明 `GRID` 时为网格下标，跳过空槽；否则为输入序号）、`Catalysts`、`Cell(i)`、`Missing()`、`Complete()`、`Times`、`Max`、`MaxTimes()` 与 `Fits`（配方是否能放进 `GRID`；放不下时 MEI 直接置灰并提示「放不进当前的合成格」，不会调用 `Check`）。
  - 每个 `TransferSlot` 提供 `Index`、`Ingredient`、`Need`、`Have`、`Missing`、`Stack`（选中的候选，数量等于 `Need`）、`Catalyst`。
  - **单格仅使用同一种候选**：多个不同候选的数量不会合并凑数，`Have` 与 `MaxTimes()` 均按单个槽位中剩余量最多的那一种候选计算。
- **`Check` 返回值与缓存**：返回 `None` / `True` 表示允许转移；返回 `False`、字符串或 `TransferError(blocking=True)` 表示置灰禁用；`TransferError(blocking=False)` 表示允许点击并展示警告与缺料列表。未实现 `Check` 时，若 `CONSUMES=True` 则材料不足自动置灰，若 `CONSUMES=False` 则默认允许。MEI 会按 `Recipe.Id` 缓存检查结果，在翻页、切换类型或转移完成后自动刷新。
- **跨界面提示**：玩家未打开目标界面时，已注册类型的 `+` 按钮仍会显示为置灰态，悬停提示优先显示 `SCREEN_HINT`（未定义时显示「当前界面不能转移这一类配方」）。
- **独立计算清单**：调用 `ctx.UI.Transfers.Request(recipe, grid=None)` 可在不点击 `+` 的场景下直接基于当前背包生成 `TransferRequest`（例如在工具模式下将物品拖放到样板产物槽时自动反查并填入配方）。
- **优先级与兼容**：目标界面需先通过 `ctx.UI.Screens` 挂载 MEI；`categories=None` 表示接收所有类型；同一界面与类型下后注册的处理器优先级更高，且优先于类型自身的 `SetTransferPolicy`。旧版函数回调 `callback(Recipe)` 与可选的 `accepts(Recipe) -> bool` 同样受支持（若需兼容旧版 MEI，可为处理器类补充 `__call__(self, recipe)` 方法）。
- **异常与清理**：`Check` / `accepts` 抛异常视为不接收，`Transfer` 抛异常视为转移失败，均仅记录日志。扩展卸载时 MEI 会自动兜底清理本扩展名下的全部处理器。

<a id="actions"></a>
## 4. 主动调用 MEI 操作：`ctx.UI.Actions`（[API §6.6](api.md#ui-actions)）

如果你想在自己的界面中放置「查配方」按钮、读取当前光标下的物品，或让自绘槽位复用 MEI 的交互行为，可使用 `ctx.UI.Actions`：

```python
actions = getattr(ctx.UI, "Actions", None)  # 建议探测
if actions is not None:
    actions.ShowRecipes(item, category="yourmod:grinder")  # 打开合成配方页并定位到指定类型
    actions.ShowUses(item)                                 # 打开用途页
    actions.OpenTree(item, 4)                              # 打开目标数量为 4 的配方树
    hovered = actions.ItemUnderCursor()                    # 获取 PC 光标下的物品（兼容原版与模组槽位）
    if actions.Mode() == ctx.Const.ModeConst.Cheat:
        ...
```

- 上述接口作用于当前挂载了 MEI 的界面；若当前无挂载界面则返回 `False` / `None`（`ShowRecipes` / `ShowUses` 可传入 `open_screen=True` 在无挂载界面时打开 MEI 独立界面）。
- **请勿在 UI 绑定回调内直接调用会引发界面重排的操作**，应记录请求并延迟到下一帧执行。
- 收藏状态读写：`IsBookmarked(item)` / `SetBookmarked(item, on=True)`。
- 搜索框与配方页控制：`GetSearchText()`、`SetSearchText(text)`、`RefreshRecipes(category=None)`（修改 `ControlDef` 后保留当前页码重建配方页）。

### 自绘物品格复用 MEI 交互

如果你在自定义控件中绘制了物品格，希望保持与 MEI 原生槽位一致的点击响应与悬停文本，可组合使用 `ClickItem` 与 `HoverText`（建议探测）：

```python
def on_slot_clicked(args):
    # 在按钮回调中只做记录，延迟到下一帧交由 MEI 处理
    pending.append((item, renderer_path, args.get("secondary", False)))

# 下一帧执行：
# 自动按工具/作弊模式优先接管；触屏弹出二级菜单；PC 左键查来源、右键查用途
actions.ClickItem(item, renderer_path, secondary)

# 生成与 MEI 原生槽位风格一致的悬停文字（自动附带设置中的 ID 与命名空间信息）
hover_text = actions.HoverText(item, [u"需要 扳手"])
```

<a id="focus"></a>
### 4.1 焦点提供器：`ctx.UI.Focus`（[API §6.8](api.md#ui-focus)）

MEI 的默认焦点探针会自动识别原版与第三方独立界面中的物品格，但会跳过绘制在 **MEI 覆盖层内部** 的自定义控件（例如嵌入托管配方页的自绘槽位）。为这类控件注册焦点提供器后，快捷键（查来源/用途/收藏/配方树）、查找模式以及 `Actions.ItemAt` / `ItemUnderCursor` 均可正常识别它们：

```python
focus = getattr(ctx.UI, "Focus", None)  # 建议探测
if focus is not None:
    # 返回控件路径（单个或列表）交由 MEI 沿用内置规则探测，
    # 或直接返回 (Item / (id, aux), renderer_path)，不归本扩展管辖则返回 None
    focus.Register(lambda x, y: my_page_paths())
```

> 不位于 MEI 覆盖层内的普通模组界面无需注册焦点提供器。

<a id="modes"></a>
## 5. 交互模式与作弊权限

- MEI 的交互模式（普通 / 工具 / 作弊）全局生效，关闭界面后不会重置，可通过 `ctx.UI.Actions.Mode()` 查询。
- 作弊模式需要操作员权限：每次打开挂载界面时向服务端查询权限，实际发放物品时由服务端再次基于引擎发起者校验权限。作弊发物完全由 MEI 内部处理，第三方模组无需额外适配。

<a id="example"></a>
## 6. 第三方接入实例：蔚蓝科技（SkyblueTech）

蔚蓝科技的多个机器与配置界面均在不修改原模组核心代码的前提下，仅通过 MEI 扩展模块完成了完整适配（代码位于蔚蓝科技仓库的 `skybluetech_scripts/skybluetech/external/mei/`）：

- **机件加工台（`workstation.py`，配方转移）**：为 `MachineryWorkstationUI.main` 注册转移处理器（`CONSUMES = True`）。点击 `+` 后发送加工台原有的网络包，由服务端搬运材料及耐久足够的扳手与钳；产物被禁用或背包全无材料时置灰，部分缺料时允许点击填充已有材料并在悬停中提示缺失项。
- **合成样板（`crafting_template.py`，界面挂载 + 配方转移 + 放置目标）**：
  1. 通过 `ctx.UI.Screens.Register` 挂载 `CraftingTemplateSettingsUI.main`；
  2. 注册 `GRID = (3, 3)`、`CONSUMES = False` 的转移处理器，点击工作台配方的 `+` 直接将 9 格内容写入样板；
  3. 注册两个放置目标：3×3 网格（`point=True`，逐格比对全局矩形，点在缝隙上返回 `False` 拒收）与产物格（仅有一条工作台配方时自动填满，多条配方时打开配方页供玩家挑选，无配方时返回提示拒收）。
- **四处快捷点选适配（`selectors.py`，工具模式放置目标）**：

  | 界面 | 放置区域 | 响应动作 |
  |---|---|---|
  | 电动机件加工台 | 机器面板任意位置 | 选中产物为该物品的加工台配方 |
  | 冷冻机 | 机器面板任意位置 | 切换至产物为该物品的配方档位 |
  | 物品分流器 | 过滤列表的某一行 | 将该行的过滤目标替换为当前物品 |
  | 连锁挖矿设置 | 方块列表（同时通过 `Screens` 挂载 MEI） | 校验为方块后加入白名单列表 |

<a id="blocks"></a>
## 7. 扩展 MEI 编辑器积木：`ctx.UI.Blocks`（[API §6.9](api.md#ui-blocks)）

玩家可以在 MEI 内置配方编辑器（设置 → MEI → 编辑器 → 打开 MEI 编辑器）中，使用控件池内的「积木」自由编排自定义机器配方页。如果你的模组有特色部件（如压力表、能量槽等），可以将其注册为自定义积木供玩家使用：

1. **编写 JSON 控件**：控件需设置**左上角锚点**（MEI 通过 `SetPosition` 定位）；支持变尺寸的积木使用绝对尺寸；需要悬停提示时内嵌 `common.hover_text`（将 `bindings` 置空，并在 `property_bag` 中声明 `#hover_text`）。承载原料/产物的可点击积木应包含按钮，并将左右键映射到 `button.mei.block.primary` 与 `button.mei.block.secondary`（可参考 MEI 内置的 `MeiBlocks.slot`）。
2. **声明 `BlockType` 子类**：构造时指定带命名空间的 `block_id`、名称本地化键、`control_def`、默认尺寸、单页数量上限及 `BlockProp` 属性列表，并覆写 `Paint(view)` 绘制内容。可选声明类属性 `TEMPLATE` 描述 JSON 初始默认值以减少首次渲染时的引擎调用（详见 [API §6.9](api.md#ui-blocks)）。
3. **注册与注销**：在 `OnRegister` 中调用 `ctx.UI.Blocks.Register(block_instance)`；在 `OnUnload` 中调用 `ctx.UI.Blocks.UnregisterAll()`（卸载时 MEI 也会自动兜底清理）。

```python
def make_gauge(ctx):
    BlockType = ctx.Types.BlockType
    BlockProp = ctx.Types.BlockProp

    class Gauge(BlockType):
        def __init__(self):
            BlockType.__init__(
                self,
                "yourmod:gauge",
                name_key="yourmod.block.gauge",
                control_def="yourmod_mei.gauge",
                size=(16, 16),
                limit=2,
                icon="textures/ui/yourmod/gauge_icon",
                props=[
                    BlockProp("field", BlockProp.FIELD, "yourmod.block.gauge.field"),
                ],
            )

        def Paint(self, view):
            field = view.Data.get("field")
            # 按当前配方字段值占本页最大值的比例选择指针贴图
            step = int(view.FieldRatio(field) * 8)
            view.SetSprite("/needle", "textures/ui/yourmod/needle_{}".format(step))
            view.SetHoverText("/hover/hover_text", view.FieldText(field) if field else "")

    return Gauge()


class MyExtension(MeiExtension):
    def OnRegister(self, ctx):
        blocks = getattr(ctx.UI, "Blocks", None)  # 建议探测
        if blocks is not None:
            blocks.Register(make_gauge(ctx))
```

注意事项：

- **保持积木 ID 稳定**：玩家的自定义排版持久化存储积木 ID 与属性值。已发布的积木 ID 请勿更改；新增属性对旧排版自动应用默认值，废弃的属性键 MEI 会原样保留不丢弃。
- **模组缺席保护**：玩家卸下你的模组后，排版中的自定义积木会被跳过不渲染，但原始数据完整保留；如果它是承载槽位的积木（`holds=True`），其槽位编号仍会占位，避免后续槽位数据错位。
- **差异化渲染**：`Paint(view)` 中所有控件写入方法均内置脏检查且不立即触发整屏刷新（完整方法表见 [API §6.9](api.md#ui-blocks)）。
- **物品属性支持**：若希望允许玩家在编辑器中为积木挑选一件展示物品，可使用 `BlockProp.ITEM` 并在 `Paint` 中通过 `view.PropItem(key)` 读取；如需让该物品响应 MEI 标准悬停与点击交互，请覆写 `ShownItem(view)` 返回该物品，并在 JSON 中参照 `MeiBlocks.item` 放置点击按钮。
