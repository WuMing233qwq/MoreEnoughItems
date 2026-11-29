# 02 · 注册配方

> 上一篇：[01 · 快速开始](01-getting-started.md) · 接口速查：[API 参考](api.md)

## 1. 核心概念与最小示例

向 MEI 注册一种新配方需要配合使用三个核心对象：

| 概念 | 对应类 | 职责 |
|---|---|---|
| **配方类型** | `ctx.Types.RecipeCategory` | 定义配方类型的唯一标识、显示名称、图标、界面控件和工作站 |
| **配方来源** | `ctx.Types.RecipeSource`（或内置的 `StaticRecipeSource`） | 提供配方数据，支持按产物、原料查询以及枚举全部配方 |
| **配方页脚本** | `ctx.UI.Binding.RecipeUIScript` 子类 | 将单条配方数据绑定到配方页 JSON 控件上（详见 [03 篇](03-recipe-page.md)） |

最小注册与注销示例如下：

```python
def OnRegister(self, ctx):
    category = ctx.Types.RecipeCategory(
        category_id="yourmod:grinder",
        name_key="yourmod.mei.category.grinder",
        icon=("yourmod:grinder", 0),
        control_def="YourModMei.RECIPES_GRID",
        stations=ctx.Registry.ItemFactory.GetStacksFromIds(["yourmod:grinder"]),
    )
    source = ctx.Types.StaticRecipeSource(category.Id)
    source.AddAll(BuildMyRecipes(ctx))  # 返回 list[Recipe]

    # 必须先注册类型，再挂载来源与配方页脚本
    ctx.Registry.SourceRegistry.RegisterCategory(category)
    ctx.Registry.SourceRegistry.RegisterSource(source)
    ctx.Registry.RecipeUIManager.RegisterScript(category.Id, GrinderUIScript)
    self.Registered.append(category.Id)


def OnUnload(self, ctx):
    for category_id in self.Registered:
        ctx.Registry.RecipeUIManager.UnRegisterScript(category_id)
        ctx.Registry.SourceRegistry.UnRegisterCategory(category_id)
    self.Registered = []
```

<a id="category"></a>
## 2. 配方类型 `RecipeCategory`（[API §4.1](api.md#source-registry)）

构造签名：

```python
RecipeCategory(
    category_id,
    name_key="",
    icon=None,
    control_def="",
    stations=None,
    sort_index=0,
    preview_def=PREVIEW_AUTO,
    page_host=None,
    tree=True,
)
```

各参数说明：

- **`category_id`**：全局唯一的类型 ID，必须带命名空间前缀（如 `"yourmod:grinder"`）。不允许覆盖已注册的类型（含内置原版类型）；重复注册会返回 `False` 并输出警告。
- **`name_key`**：显示名称的本地化键（避免硬编码中文）。
- **`icon`**：配方页签上显示的图标，支持两种形式：
  - 物品元组 `(item_id, aux_value)`，例如 `("yourmod:grinder", 0)`；
  - 贴图路径字符串（不含扩展名），例如 `"textures/ui/yourmod/grinder_icon"`。该贴图会显示在类型页签以及配方树中无工作站时的工作方块格上。注意：贴图不会被视为工作站，需要关联工作站请单独填写 `stations`。兼容旧版 MEI 可通过 `hasattr(ctx.Types.RecipeCategory, "IconTexture")` 探测。
- **`control_def`**：配方页使用的 JSON 控件定义（格式为 `"命名空间.RECIPES_GRID"`）。
- **`preview_def`**：Tooltip 配方预览控件定义。默认会根据 `control_def` 的命名空间自动推导为 `"命名空间.PREVIEW"`；不需要预览时显式传入 `preview_def=None`（详见 [03 §1](03-recipe-page.md#json)）。
- **`stations`**：关联的工作站列表，元素必须为 `ItemStack`。工作站会显示在配方页顶部；当玩家查询该工作站的**用途**时，此配方类型会置顶展示并列出其全部配方。
- **`sort_index`**：类型页签的排序权重，数值越小越靠前。
- **`page_host`**：托管配方页处理器（可选，探测 `hasattr(ctx.Types, "RecipePageHost")`）。当你希望完全接管配方页内容区的绘制时使用，此时无需设置 `control_def` 或注册 `RecipeUIScript`，详见 [03 §9](03-recipe-page.md#hosted)。
- **`tree`**：是否参与配方树计算（默认 `True`）。设为 `False` 后，配方树展开、切换配方与材料汇总都会忽略此类型，配方行上也不会显示配方树按钮，但不影响普通配方查询与收藏。适用于「物品说明」「附魔说明」等非生产型配方。兼容旧版 MEI 时请先探测 `hasattr(ctx.Types.RecipeCategory, "Tree")`，旧版传入该参数会抛出 `TypeError`。

<a id="source"></a>
## 3. 配方来源 `RecipeSource`（[API §5](api.md#types)）

根据数据规模与获取方式，有两种实现路径：

- **静态表模式（推荐）**：直接使用 `ctx.Types.StaticRecipeSource(category_id)`，通过 `Add(recipe)` / `AddAll(recipes)` / `Remove(recipe_id)` / `Clear()` 维护配方列表。按产物、原料与催化剂的查询索引均由 MEI 自动构建。
- **按需查询模式**：若配方来自外部引擎或数量极大，可继承 `ctx.Types.RecipeSource` 并实现 `QueryByOutput(item)` 与 `QueryByInput(item)`（返回 `list[Recipe]`）。
  - 如果能提供完整配方列表，将类属性 `CAN_ENUMERATE = True` 并实现 `GetAll()`；
  - 如果全量数据需要异步/分帧扫描，可覆写 `IsAllComplete()`，在扫描完成前返回 `False`（配方页页码旁会显示「扫描中」，完成后自动刷新）；
  - 未实现 `GetAll()` 的来源，在查询工作站用途时只会返回实际以该工作站为原料的配方。

> `RegisterSource` 要求对应的 `category_id` 已经注册，否则返回 `False`。

<a id="recipe"></a>
## 4. 配方对象 `Recipe` 与 `Ingredient`（[API §5](api.md#types)）

```python
Recipe(recipe_type, inputs, outputs, catalysts=None, data=None, recipe_id=None)
```

- **`inputs` / `outputs` / `catalysts`**：均为 `list[Ingredient]`。单个槽位的候选项使用 `Ingredient(stacks, amount=1, tag_id=None, chance=1.0)` 构造；单物品快捷写法为 `Ingredient.of(stack, amount)`。
- **`data`**：附加展示数据（如耗电、耗时等 dict）。**`data` 不参与 `Recipe.Id` 计算**。
- **有序配方 / 自定义子类**：如需表达网格排布，可继承 `Recipe`，覆写 `GetShape()`（返回 `(width, height)`）与 `_extra_to_canonical()`，并通过 `ctx.Types.register_recipe_class` 注册子类。
  - **注意**：`_extra_to_canonical()` 直接参与 `Recipe.Id` 哈希计算，请严格保持输出确定且稳定（可参考原版有序配方的写法）。
  - **注意**：`Recipe.ToDict()` / `FromDict()` 反序列化出的物品不包含 `ItemInfo` 与 `userData`，请勿将其作为业务数据的持久化方案。
- **关于 `userData`**：物品的 `userData` 不参与 `Recipe.Id` 计算，也不进入按物品查配方的索引（例如两条仅附魔书种类不同的配方会生成相同的 `Recipe.Id`）。

### 4.1 保持 `Recipe.Id` 稳定

玩家的配方收藏和置顶功能持久化存储的是 `Recipe.Id`（基于配方内容生成的稳定哈希）。如果 `Recipe.Id` 发生变化，玩家已保存的收藏与置顶会失效。编写配方时请遵循以下两条原则：

1. **不要将 Tag 原料展开为物品列表**：如果引擎或你的配置将 Tag 展开成了多个物品，请通过 `Ingredient(..., tag_id="minecraft:planks")` 保留 Tag 标识。这样其他模组向该 Tag 追加物品时，配方 ID 依然保持不变。
2. **不要把机器驱动资源放进配方**：燃料、能量（RF / EU）、通用流体动力这类「每条配方都相同、任选其一即可驱动机器」的资源，不应放入 `inputs` 或 `catalysts`。否则任意增删燃料模组都会导致所有配方 ID 变动。界面上如需展示燃料/能量槽，请在配方页脚本中动态读取（参考 MEI 原版熔炉扩展的燃料格实现）。

<a id="catalysts"></a>
## 5. 不消耗物品放进 `catalysts`

工具、模具、刻印模板这类参与合成但不被消耗的物品，请放入 `catalysts=[...]` 而不要放入 `inputs`：

- 在收藏栏或配方树计算多倍合成时，`inputs` 的数量会按倍数放大，放入 `catalysts` 的物品则不会被乘倍；
- `StaticRecipeSource` 会自动为催化剂建立用途索引，玩家查询该工具的用途时依然能找到这些配方；
- 配方页脚本通过 `recipe.GetCatalysts()` 读取并渲染；
- 收藏栏展开配方时，会通过 `recipe.GetShownCatalysts()` 获取需要展示在行尾的催化剂（固定显示数量 1）。默认返回全部催化剂；若不需要在展开行中显示，可在子类中覆写为返回 `[]`。

<a id="stations"></a>
## 6. 向已有配方类型追加工作站或配方

原版配方类型由 `mei:vanilla` 在 `OnRegister` 阶段注册，因此跨扩展修改已有类型应放在 **`OnReady`** 阶段：

```python
def OnReady(self, ctx):
    category = ctx.Registry.SourceRegistry.GetCategory("crafting_table")
    if category is not None:
        # 让你的自定义工作台也关联到原版工作台配方
        category.AddStation(my_machine_stack, owner=self.ID)


def OnUnload(self, ctx):
    category = ctx.Registry.SourceRegistry.GetCategory("crafting_table")
    if category is not None:
        category.RemoveStationsByOwner(self.ID)
```

- `owner` 应传入本扩展的 `self.ID`，卸载时调用 `RemoveStationsByOwner(self.ID)` 只会移除自己追加的工作站，不影响类型原有的工作站（空 `owner` 不可被外部移除）。
- 获取指定 `AuxValue` 的工作站堆栈可使用 `ctx.Registry.ItemFactory.GetItem(ItemId=..., AuxValue=...).stack()`。若该物品 ID 不在物品表中会抛出 `ValueError`，请注意捕获。
- 向已有类型追加新配方：直接在 `OnReady` 中对该 `category_id` 调用 `RegisterSource(your_source)` 即可。
- `category.Stations` 返回只读列表，修改返回列表不会生效；如需整体替换本扩展登记的工作站，请使用 `SetStations(stacks, owner=self.ID)`。

<a id="query"></a>
## 7. 查询配方（[API §4.3](api.md#recipe-manager)）

```python
manager = ctx.Registry.RecipeManager

# 查询合成来源（OrderedDict{category_id: [Recipe]}）
by_type = manager.QueryRecipe(item, "output")

# 查询用途（可限定仅查询指定类型）
uses = manager.QueryRecipe(item, "input", types=["crafting_table"])

# 获取某个类型的全部配方（建议探测）
recipes, complete = manager.QueryAll("crafting_table")

# 获取类型的本地化显示名称
display_name = manager.GetDisplayText("crafting_table")
```

- 查询工作站的用途会自动附带其关联类型的全部配方；如果需要区分「仍在后台扫描全量表」的类型，可使用 `QueryRecipeFull`（建议探测）。
- 原版引擎配方的全量表采用按需懒加载：首次请求时才开始分帧扫描，扫描完成前 `QueryAll` 的 `complete` 为 `False`，且 `IsCategoryBuilding(category_id)` 返回 `True`。
- 查询结果有内部缓存，但缓存未命中时会同步向引擎发起查询，请勿在每帧或 UI 绑定回调中频繁调用。

<a id="transfer"></a>
## 8. 快捷合成（配方转移 `+` 按钮）

MEI 内置的快捷合成仅负责原版工作台与玩家背包 2×2 合成格（受限于客户端只能操作玩家自身界面的格子）。

如果你的自定义机器或样板界面希望支持配方行右侧的 `+` 按钮，请使用 **`ctx.UI.Transfers`** 注册界面转移处理器（详见 [05 §3](05-screens-and-tools.md#transfers)）：

- 当你的界面打开时，MEI 会自动计算配方需求与背包材料匹配清单（`TransferRequest`）；
- 由你的处理器决定 `+` 按钮是否可点击以及悬停提示文案；
- 玩家点击 `+` 后，由你向自己的服务端发送网络请求并按机器逻辑完成物品搬运。

配方行默认显示 `+` 按钮（当前界面不支持、类型不可转移或材料不足时自动置灰并在悬停时提示原因）。如果你的配方类型确实不需要快捷合成，可在配方行 JSON 中设置 `"$plus_button_ignored": true` 将其隐藏（见 [03 §8](03-recipe-page.md#buttons)）。

下一篇：[03 · 配方页面与布局](03-recipe-page.md)
