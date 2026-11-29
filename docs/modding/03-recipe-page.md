# 03 · 配方页面与布局

> 上一篇：[02 · 注册配方](02-recipes.md) · 接口速查：[API 参考](api.md)

<a id="json"></a>
## 1. 配方页 JSON UI 规范

每个自定义配方类型需要在资源包中定义对应的 JSON UI 结构，最小模板如下：

```jsonc
{
    "namespace": "YourModMei",

    "RECIPES_GRID@mei_recipe_common.recipes_grid": {
        "$recipe_ui_template": "YourModMei.recipe"
    },
    "PREVIEW@mei_recipe_common.preview": {
        "$recipe_content_template": "YourModMei.content_panel"
    },

    "recipe@mei_recipe_common.recipe_panel": {
        "size": [188, 74],
        "controls": [
            {
                "wrapper": {
                    "type": "panel",
                    "size": [134, 70],
                    "controls": [
                        { "content@YourModMei.content_panel": {} },
                        { "buttons@mei_recipe_common.buttons_panel_vertical": {} }
                    ]
                }
            }
        ]
    },

    "content_panel": {
        "type": "panel",
        "size": [134, 70],
        "controls": [
            /* 在此处放置槽位、箭头、进度条与背景 */
        ]
    }
}
```

编写配方页 JSON 时请遵循以下约定：

1. **命名与层级**：配方行控件命名为 `recipe` 并使用绝对尺寸，内部固定包含 `wrapper/content` 层级。
2. **显式绝对尺寸**：`wrapper` 与 `content` 都需要写明绝对尺寸，并让 `content` 恰好填满 `wrapper`（例如行高宽 `[188, 74]`，对应 `wrapper` 与 `content` 均为 `[134, 70]`）。
3. **`content_panel` 保持自包含**：Tooltip 配方预览只会实例化 `content_panel` 而不会创建外层 `recipe`。因此内容区用到的变量应直接写在 `content_panel` 自身，不要依赖外层 `recipe` 向下传递。如果多个配方类型共用一套模板，应各自派生独立的 `content_panel`。
4. **Tooltip 配方预览**：在 `RECIPES_GRID` 同命名空间下声明 `PREVIEW` 即可自动生效，无需额外尺寸或 Python 代码。若某类配方不适合放进 Tooltip（如尺寸过大或含自定义交互），可在构造 `RecipeCategory` 时显式传入 `preview_def=None`。如需兼容旧版 MEI，可改写为：
   ```python
   if "PreviewDef" in getattr(type(category), "__slots__", ()):
       category.PreviewDef = ""
   ```
5. **统一使用 MEI 20×20 槽位**：物品槽位应使用 `mei_common.item_panel`（或基于 `mei_common.slot_base` 扩展，见 [§6](#kinds)），不要沿用机器界面中 18×18 或 26×26 的槽位尺寸，以保持配方页视觉一致。
6. **调整尺寸方式**：需要增大内容区域时应调整 `wrapper` 的尺寸；若单行宽度超过配方页默认最小宽度（`188`），请在你的 `RECIPES_GRID` 中显式设置行宽。

<a id="script"></a>
## 2. 编写配方页脚本（[API §6.3](api.md#ui-binding)）

配方页脚本继承自 `ctx.UI.Binding.RecipeUIScript`，必须实现 `OnCreate` 与 `OnDestroy` 两个生命周期方法：

```python
def BuildUIScript(ctx):
    RecipeUIScript = ctx.UI.Binding.RecipeUIScript
    RecipeBinder = ctx.UI.Binding.RecipeBinder
    render_slot = ctx.UI.Slots.render_slot

    class GrinderUIScript(RecipeUIScript):
        def __init__(self, recipe):
            RecipeUIScript.__init__(self, recipe=recipe)
            self.InputControl = None
            self.OutputControl = None

        def OnCreate(self):
            self.InputControl = self.RecipeControl.GetChildByPath("/wrapper/content/input/0")
            self.OutputControl = self.RecipeControl.GetChildByPath("/wrapper/content/output/0")

        @RecipeBinder.Group(["yourmod_mei.recipe.input"])
        def InputPanelCallback(self, index):
            inputs = self.Recipe.GetInputs()
            return render_slot(self.InputControl, inputs[0] if inputs else None)

        @RecipeBinder.Group(["yourmod_mei.recipe.output"])
        def OutputPanelCallback(self, index):
            return render_slot(self.OutputControl, self.Recipe.GetPrimaryOutput())

        def OnDestroy(self):
            self.DestroyBindings()

    return GrinderUIScript
```

注意事项：

- JSON 中每个槽位通过 `"$binding_name_prefix"` 指定绑定前缀（如 `"0@mei_common.item_panel": { "$binding_name_prefix": "yourmod_mei.recipe.input" }`），脚本中的 `@RecipeBinder.Group([...])` 需列出对应的前缀列表。
- **`RecipeBinder.Group(prefix_list)` 不允许传入空列表**：空列表会在初始化绑定时抛出异常，并中断当前配方页后续的绑定。按配置动态生成脚本类时，若某组没有槽位，请跳过该绑定组声明。
- **只在 `/wrapper/content` 下查找控件**：Tooltip 配方预览模式下不存在外层行控件（例如 `/wrapper/buttons` 会返回 `None`），读取外部节点时务必判空。

<a id="slots"></a>
## 3. 槽位渲染与网格映射（[API §6.2](api.md#ui-slots)）

- **`render_slot(control, ingredient)`**：根据候选数量自动渲染对应面板（0 个候选渲染为空槽，1 个渲染普通物品格，多个渲染自动轮播格），返回的面板对象均支持 `SetLore` 等方法。**绑定回调不得返回 `None`**，空槽请返回 `render_slot(control, None)`。
- **`resolve_input_slot(recipe, index, columns)`**：将界面网格下标映射到配方输入槽位。有序配方会保留自身宽高布局（例如 2×2 配方在 3 列网格中落在下标 `0, 1, 3, 4`），无序配方则按顺序平铺。
- **镜像槽位**：多个槽位需要同步显示同一内容时（如原版酿造台底部的三个药水瓶），在 JSON 中共用同一绑定前缀，渲染首格后对其余槽位调用 `panel.AddMirror(other_control)`（建议探测）。

<a id="anim"></a>
## 4. 动画与统一节拍：`OnAnimTick`

需要进度条、燃烧火焰或箭头动画时，覆写 `OnAnimTick(self, ticks)` 即可：

```python
class GrinderUIScript(RecipeUIScript):
    def OnAnimTick(self, ticks):
        if ticks % 15 != 0:  # 每拍 0.2 秒，15 拍即 3 秒
            return
        self.ArrowControl.StopAnimation()
        self.ArrowControl.PlayAnimation()
```

- 整页共享同一个 0.2 秒节拍定时器；`ticks` 相对当前脚本实例计数。
- 第 `0` 拍会在 `OnCreate` 之后立即触发，因此可将 `ticks == 0` 直接作为初始外观渲染逻辑，无需在 `OnCreate` 中重复绘制。
- 未覆写 `OnAnimTick` 的脚本不会被遍历调用。**请勿在 `OnCreate` 中自行创建 `AddRepeatedTimer`**，否则每条配方行都会额外产生一个定时器。回调内抛出的异常会被捕获并记录到 `[MEI/ui]` 日志。
- **进度裁剪图说明**：如果由 Python 动态更新 `clip_ratio`，JSON 中只需声明 `clip_direction` 而**不要写 `clip_ratio`**；如果使用 JSON 动画，则写 `"clip_ratio": "@ns.anim"`。在 JSON 中写入数值字面量会导致裁剪比例被锁死。

<a id="lore"></a>
## 5. 为单个槽位追加说明：`SetLore`

配方对特定槽位的附加条件（如工具等级、概率说明等）推荐直接挂在槽位的悬停文本上，避免在有限的配方页里堆砌文字标签：

```python
@RecipeBinder.Group(["yourmod_mei.recipe.tool.wrench"])
def WrenchPanelCallback(self, index):
    return render_slot(self.WrenchControl, tool_ingredient).SetLore("§7需要 扳手等级: §f铁")
```

- `SetLore(None)` 清空说明，`AddLore(line)` 追加一行；多候选轮播切换物品时说明会保留。
- 该说明仅作用于当前配方槽位，不会修改只读的 `Item` 对象。

<a id="kinds"></a>
## 6. 自定义条目类型（如流体）：`ctx.UI.Slots.Register`

如果配方槽位需要展示非普通物品的条目（例如带液面渲染的流体），可以扩展自定义 `KIND`：

1. **定义 `ItemStack` 子类并声明 `KIND`**：
   ```python
   class FluidStack(ctx.Types.ItemStack):
       __slots__ = ()
       KIND = "fluid"  # 沿用基类的身份与序列化逻辑，不影响 Recipe.Id
   ```
2. **注册自定义面板类**：
   - 在 `OnRegister` 中调用 `ctx.UI.Slots.Register("fluid", FluidPanel)`（如需自定义多候选轮播面板，传入第三个参数 `multi_cls`）；
   - 在 `OnUnload` 中调用 `ctx.UI.Slots.Unregister("fluid")`（建议探测）；
   - 渲染空槽时无法从 `Stack` 推断类型，需显式传入 `render_slot(control, ingredient, kind="fluid")`。
3. **面板与 JSON 约定**：
   - Python 面板必须继承自 `ctx.UI.Controls.ItemPanel`；
   - JSON 控件必须基于 `mei_common.slot_base` 派生，并保持 `/item/renderer`、`/item/label`、`/overlay/btn_overlay` 子路径名称不变（不要基于 `mei_common.item_panel` 再覆写 `controls`，否则会替换掉底层绑定且无报错提示）：
     ```jsonc
     "fluid_slot@mei_common.slot_base": {
         "$binding_name_prefix|default": "yourmod_mei.recipe.input0",
         "controls": [
             { "background@mei_common.slot_background": {} },
             { "item": { "controls": [ { "fluid": {} }, { "renderer": {} }, { "label": {} } ] } },
             { "overlay@mei_common.slot_overlay": {} }
         ]
     }
     ```

> **提示**：能量、经验值这类没有物品实体身份的数值（无法被点击查询用途）不需要做成 `KIND`，直接在界面上放文字标签或进度条展示即可。

<a id="multi"></a>
## 7. 多候选槽位、Tooltip 与触屏菜单

- 多候选槽位（`MultiItemPanel`）会自动处理两端交互：PC 端悬停显示「接受物品」Tooltip（标题包含当前候选完整悬停文字与槽位说明），触屏端点击弹出二级操作菜单，无需额外编写代码。
- 可通过 `Select(i)` / `Next()` / `Prev()` 手动切换候选项（手动切换后会暂停自动轮播），通过 `ResumeRotate()` 恢复轮播，并通过 `AddListener(fn)` 监听切换事件（见 [API §6.1](api.md#ui-controls)）。子类覆写 `Rotate` 时请记得调用父类实现。
- 触屏端槽位不显示原版悬停名称：如果自定义面板覆写了 `HoverText`，请在开头加上：
  ```python
  if self.MeiTooltipHidesName():
      return ""
  ```
- 自定义面板介入 MEI Tooltip 与触屏菜单的内部钩子（`HasMeiTooltip` / `TooltipContent` / `MenuActions` / `ContentKey` / `MenuKind`）目前尚不稳定，未作为正式 API 承诺；如有需求建议提交 Issue。

<a id="buttons"></a>
## 8. 配方行动作按钮栏

配方行提供两种预设按钮栏布局：

- **竖排**：`mei_recipe_common.buttons_panel_vertical`（放在内容区右侧）
- **横排**：`mei_recipe_common.buttons_panel_horizontal`（放在内容区下方）

```json
{ "buttons@mei_recipe_common.buttons_panel_vertical": { "$tree_button_ignored": false } }
```

各按钮的显示开关如下：

| JSON 变量 | 对应功能 | 默认状态 |
|---|---|---|
| `$tree_button_ignored` | 配方树 | 默认隐藏（`true`） |
| `$top_button_ignored` | 置顶配方 | 默认显示（`false`） |
| `$star_button_ignored` | 收藏配方 | 默认显示（`false`） |
| `$plus_button_ignored` | 快捷转移（`+`） | 默认显示（`false`）；不支持转移、当前界面不接收或材料不足时置灰并在悬停时提示原因。不需要时设为 `true` 隐藏 |

### 竖排与横排的尺寸选择

竖排每颗按钮高 `14`，4 颗按钮共需 `56` 高度。如果 `wrapper` 高度不足，建议改用横排按钮栏（高 `13`，位于 `wrapper` 下方并与其右对齐，间距 `3`）。此时整行高度计算公式为：`2 + wrapper_height + 3 + 13 + 2`。

以下为 `wrapper` 高度 `44`、整行高度 `64` 的横排示例（原版营火、锻造台、切石机均采用此布局）：

```json
"recipe@mei_recipe_common.recipe_panel": {
    "size": [188, 64],
    "controls": [
        {
            "wrapper": {
                "type": "panel",
                "anchor_from": "top_middle",
                "anchor_to": "top_middle",
                "offset": [0, 2],
                "size": [134, 44],
                "controls": [
                    { "content@your_ns.content_panel": {} },
                    { "buttons@mei_recipe_common.buttons_panel_horizontal": { "$tree_button_ignored": false } }
                ]
            }
        }
    ]
}
```

> **提示**：如果你在配方行中额外定义了自定义动作按钮，停用时务必同时关闭 Python 注册并在 JSON 中设置 `"ignored": true`。只停用 Python 端会导致控件依然被创建、绑定持续每帧拉取，且在 `stack_panel` 中留下空白占位。

<a id="hosted"></a>
## 9. 托管配方页：`RecipePageHost`（[API §5](api.md#types)）

如果你的模组已有独立的配方控件与渲染逻辑（例如桥接其他配方查看器的页面），不便改写为标准配方行，可以将整个配方页内容区托管给自定义处理器：在构造 `RecipeCategory` 时传入 `page_host=host`（无需填写 `control_def` 或注册 `RecipeUIScript`）。

托管模式下，MEI 仍负责配方页外框（顶栏返回/标题/翻页/关闭、类型页签、左侧工作站栏、滚轮翻页与历史导航），内容区则交由你的 `host`（继承 `ctx.Types.RecipePageHost` 或实现同名方法）全权绘制。

### `RecipePageHost` 接口

| 成员 | 调用时机 | 说明 |
|---|---|---|
| `CONTAINER` | 切换到该配方类型时 | 容器控件的 JSON 定义名。默认 `"mei_recipe_common.hosted_page"`（竖排 `stack_panel`，位于顶栏下方并水平居中，宽高自适应内部控件） |
| `TREE` | 配方树计算时 | 是否允许配方树使用该类型的配方（默认 `False`）。若你的配方使用了标准 MEI `Ingredient`，可设为 `True` 接入配方树 |
| `PageSize(category, recipes, height)` | 每次分页（打开、切换类型、窗口尺寸变化） | 返回当前可用高度 `height` 下每页可展示的条数（小于 1 按 1 处理） |
| `Show(page)` | 渲染当前页 | 在 `page.Container` 下创建控件并绘制 `page.Recipes` |
| `Hide(page)` | 翻页、切换类型、刷新、关闭前 | 清理本页脚本。同类型翻页时容器复用（`page.Serial` 不变），可保留控件供下一页复用；切换类型、刷新或关闭时会销毁容器及全部子控件 |
| `Tick(page, ticks)` | 每 0.2 秒一拍（`ticks` 从本页显示起算） | 可选，用于动画与轮播 |
| `RecipeAt(page, x, y)` | 快捷键「收藏当前配方」查询光标命中时 | 可选，返回坐标对应的 `Recipe`，无命中返回 `None` |

### `HostedPage`（`page`）常用成员

- **只读属性**：`Container`、`ContainerPath`、`Recipes`（本页配方列表）、`Start`（起始下标）、`Total`、`Height`、`Serial`（容器序号）、`ScreenNode`、`ScreenName`（当前宿主界面名，如 `"crafting.crafting_screen"`）、`Live`（`Hide` 后变为 `False`）。
- **操作方法**（`Live` 为 `False` 后自动成为空操作）：
  - `CreateControl(control_def, name, parent=None, update=True)` / `RemoveControl(control)`：通过 MEI 主节点增删控件并维护控件缓存，**请勿直接调用引擎原生的 `CreateChildControl`**。
  - `UpdateScreen()`：手动触发一次界面刷新（建议探测 `hasattr(page, "UpdateScreen")`）。
  - `Notice(text)`：在配方页顶栏显示一条短暂提示。
  - `Close()`：计划在下一拍关闭配方页。
  - `PlusState(recipe) -> (enabled, hover_text)` / `Transfer(recipe)`：对接 MEI 的快捷转移逻辑（建议探测 `hasattr(page, "PlusState")`），让你自绘的 `+` 按钮在禁用态、悬停提示与触发行为上与标准配方行保持一致。

### 注意事项与性能建议

- **批量创建控件避免逐个刷新**：一次创建几十个控件时，请传入 `update=False`，全部创建完成后统一调用一次 `page.UpdateScreen()`（`SetVisible` 同理，第二个参数传 `False` 后统一刷新），避免每次创建都触发整屏重排导致卡顿。
- **新建子控件延迟访问**：刚通过 `CreateControl` 创建的控件在当前帧可能无法通过 `GetChildByPath` 立即取到子控件（返回 `None`），需延后一帧再读取。
- **禁止使用相对父容器的百分比宽高**：托管容器与配方页宽度均随内部子控件自适应，在子控件上使用父百分比尺寸会形成循环依赖并导致引擎断言崩溃，请使用绝对像素尺寸。
- **无需自行等待容器测量**：容器刚创建时无法直接测得高度，MEI 会自动等待下一帧排版完成后再调用 `PageSize` 与 `Show`。
- **交互与异常隔离**：托管类型默认不含标准配方行的收藏/置顶/`+`/配方树按钮，也不生成 Tooltip 预览。若自绘物品格希望复用 MEI 交互（左右键查询、工具/作弊模式、触屏菜单），点击后转交 `ctx.UI.Actions.ClickItem`，并通过 `ctx.UI.Focus` 注册焦点提供器以支持快捷键（见 [05 §4.1](05-screens-and-tools.md#focus)）。`Show` / `Hide` / `Tick` 抛出异常时 MEI 会捕获并记录日志，仅当前页留空。

<a id="single-row"></a>
## 10. 单页单行与行内物品网格：`params={"max_rows": 1}`

如果单条配方需要展示大量物品（例如某附魔适用的全部装备、战利品表掉落清单等），常规固定槽位难以排下，可以通过 `max_rows` 限制该类型每页只显示一行，并在行内直接嵌入 MEI 的 `ItemsGrid`：

```python
ctx.Registry.RecipeUIManager.RegisterScript(
    category.Id,
    ListUIScript,
    params={"max_rows": 1},
)
```

`max_rows` 为正整数，实际每页行数取 `max_rows` 与按行高算得行数的较小值（旧版 MEI 会安全忽略该参数）。由于每页只有一行，行内网格的集合绑定不会与同页其他行冲突：

```jsonc
"items": {
    "type": "grid",
    "size": [160, "default"],
    "grid_dimensions": [8, 1],
    "collection_name": "yourmod_list_items",
    "grid_item_template": "mei_common.item_panel",
    "$binding_name_prefix": "meiui.yourmod_list_items"
}
```

```python
ItemsGrid = ctx.UI.Controls.ItemsGrid
ItemPanel = ctx.UI.Controls.ItemPanel


class ListUIScript(RecipeUIScript):
    def OnCreate(self):
        self.Stacks = [...]  # 本条配方要展示的 list[ItemStack]
        grid = self.RecipeControl.GetChildByPath("/wrapper/content/items")
        self.Grid = ItemsGrid.from_collection_name(
            grid,
            "yourmod_list_items",
            item_panel_callback=self.Panel,
        )
        self.Grid.InitBindings()
        rows = max(1, (len(self.Stacks) + 7) // 8)
        self.Grid.SetGridDimension(8, rows, False)

    def Panel(self, index):
        control = self.Grid.GetControlByIndex(index)
        if index < len(self.Stacks):
            return ItemPanel.from_item_stack(control, self.Stacks[index])
        return ItemPanel.from_empty(control)

    def OnDestroy(self):
        self.DestroyBindings()
        self.Grid.UnbindAll()
```

注意事项：

- 网格控件的 `$binding_name_prefix` 必须遵循 `meiui.<collection_name>` 格式，否则 `ItemsGrid.from_collection_name` 无法匹配绑定。槽位的点击、悬停与触屏菜单均自动沿用 MEI 标准行为。
- 物品数量超出可见区域时，可将网格外包一层原版 `common.scrolling_panel` 支持滚动。
- 此类配方**务必禁用 Tooltip 预览**（`RecipeCategory(..., preview_def=None)`），防止预览中实例化同名集合的网格导致绑定冲突。

下一篇：[04 · 物品与物品栏](04-items.md)
