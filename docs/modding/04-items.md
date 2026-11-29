# 04 · 物品与物品栏

> 上一篇：[03 · 配方页面与布局](03-recipe-page.md) · 接口速查：[API 参考](api.md)

<a id="immutable"></a>
## 1. 只读物品模型与物品管理（[API §4.4](api.md#item-manager)）

物品表中的 `Item` 实例被配方、收藏、搜索索引和各级缓存共享。为避免局部修改引发数据错乱，**所有获取到的 `Item` 对象均为只读**。调整物品栏展示内容应通过以下两类接口完成：

### 隐藏与分组（旁表操作）

旁表操作不修改 `Item` 本体，可在运行时任意阶段调用：

```python
# 在物品栏中隐藏调试方块
ctx.Registry.ItemManager.SetHidden("yourmod:debug_block", 0, True)

# 将物品加入指定分组
ctx.Registry.ItemOrganizer.AddGroupItem("yourmod:machines", "yourmod:crusher")
```

### 追加物品或变体

适用于补充带不同 `AuxValue` 的变体、带 `userData` 的特殊变体，或引擎尚未收录的自定义物品：

```python
ItemSpec = ctx.Types.ItemSpec

# 补充 16 种颜色的羊毛变体
ctx.Registry.ItemManager.AddItems([
    ItemSpec("minecraft:wool", aux_value=i) for i in range(16)
])

# 引擎无法识别的自定义物品需显式提供 ItemInfo
ctx.Registry.ItemManager.AddItems([
    ItemSpec("yourmod:ore", info=ctx.Types.ItemInfo(item_name="你的矿石"))
])
```

使用时的几个关键约束：

- **自动去重**：重复添加完全相同的 `ItemSpec` 会被跳过，重进世界或热重载时无需担心产生重复条目。
- **不支持直接修改已有物品的 `AuxValue`**：`ItemId` 与 `AuxValue` 共同决定物品相等性、哈希与 `Recipe.Id`。如果需要用特定 `aux` 替换原版默认条目，请先 `AddItems` 添加目标变体，再调用 `SetHidden` 隐藏 `aux=0` 的原件。
- **不支持删除物品**：配方堆栈可能仍持有该 `Item` 引用；如需从物品栏移除展示，请使用 `SetHidden`。
- **带 `userData` 的变体与 `SetPlainHidden`**：附魔书、烟花火箭等通过 `userData` 区分的变体与不带 `userData` 的原件共用同一个 `(item_id, aux_value)` 键。调用 `SetHidden` 会把它们一并隐藏；如果只想隐藏不带 `userData` 的原件、保留自定义变体，请使用 `SetPlainHidden`（建议探测）：
  ```python
  # userData 需采用带 NBT 类型标记的字典结构，普通键值字典引擎通常无法解析
  user_data = {"MyLevel": {"__type__": 3, "__value__": 5}}
  ctx.Registry.ItemManager.AddItems([
      ItemSpec("yourmod:core", attr=ctx.Types.ItemAttr(user_data=user_data))
  ])

  hide_plain = getattr(ctx.Registry.ItemManager, "SetPlainHidden", None)
  if hide_plain is not None:
      hide_plain("yourmod:core", 0, True)
  ```
- **常用查询方式**：按 ID 查询物品使用 `ItemManager.GetItemsById(item_id)` / `GetItemById(item_id)`；批量构造 `aux=0` 的堆栈使用 `ItemFactory.GetStacksFromIds([...])`；获取特定 `aux` 的物品使用 `ItemFactory.GetItem(ItemId=..., AuxValue=...)`。

<a id="organizer"></a>
## 2. 物品分组、类别与标签（[API §4.6](api.md#item-organizer)）

### 创建独立分组

物品分组可将一组同类物品在物品栏中折叠为单个格位，点击后展开。未开启排序时，组内物品按加入顺序排列（可通过 `GetGroupOrder` 读取）。如果将原版物品放入你的分组，该物品会归属到后登记的分组中。

```python
def OnRegister(self, ctx):
    organizer = ctx.Registry.ItemOrganizer
    organizer.AddGroup("yourmod:machines", name="yourmod.group.machines")
    organizer.AddGroupItemFromList("yourmod:machines", ["yourmod:crusher", "yourmod:grinder"])


def OnUnload(self, ctx):
    remove = getattr(ctx.Registry.ItemOrganizer, "RemoveGroup", None)  # 建议探测
    if remove is not None:
        remove("yourmod:machines")
```

### 并入原版或跨模组共享分组

如果你的模组新增了与原版同类的物品（如金属锭、粗矿、矿石、镐、桶等），推荐直接并入对应的共享分组，让物品栏中同类物品自然归并在一起（原版分组键见 [API §4.6](api.md#item-organizer)）。

由于原版分组在 `mei:vanilla` 的 `OnRegister` 阶段创建，**并入共享分组的操作应放在 `OnReady` 阶段**，并在 `OnUnload` 中仅移除自己添加的物品：

```python
SHARED_GROUPS = (
    ("mei:group.ingot", "mei.group.ingot", ["yourmod:tin_ingot", "yourmod:lead_ingot"]),
    ("minecraft:itemGroup.name.pickaxe", "itemGroup.name.pickaxe", ["yourmod:bronze_pickaxe"]),
    ("mei:group.dust", "mei.group.dust", ["yourmod:tin_dust", "yourmod:lead_dust", "yourmod:iron_dust"]),
)


def OnReady(self, ctx):
    organizer = ctx.Registry.ItemOrganizer
    self.JoinedGroups = []
    for key, name_key, ids in SHARED_GROUPS:
        created = organizer.AddGroup(key, name=name_key)  # 分组已存在时返回 False
        existing = organizer.GetGroupItems(key)
        added = [item_id for item_id in ids if item_id not in existing]
        organizer.AddGroupItemFromList(key, added)
        self.JoinedGroups.append((key, created, added))


def OnUnload(self, ctx):
    organizer = ctx.Registry.ItemOrganizer
    remove_item = getattr(organizer, "RemoveGroupItem", None)  # 建议探测
    for key, created, added in self.JoinedGroups:
        if remove_item is None:
            # 兼容不支持单条移除的旧版 MEI：仅移除自己新建的分组
            if created:
                organizer.RemoveGroup(key)
            continue
        for item_id in added:
            remove_item(key, item_id)
        # 仅当分组由本扩展创建且已无其他成员时，才移除分组本身
        if created and not organizer.GetGroupItems(key):
            organizer.RemoveGroup(key)
    self.JoinedGroups = []
```

分组最佳实践：

- 遵循「同类、至少 3 种物品」原则（只有 2 种物品时折叠反而不便），且同一物品只应归入一个分组；
- 工具与护甲建议按品类分组（如青铜镐并入「镐」），不要按材质单独建组；
- 原版不存在但多模组常见的品类（如金属粉）约定使用共享键 `mei:group.dust`（本地化键 `mei.group.dust`），由首个用到的模组创建；
- 玩家可以在设置中关闭「启用物品分组」以平铺显示所有物品，扩展照常注册即可，无需额外判断。

### 类别与物品标签

- **类别（Category）**：`ItemOrganizer` 提供 `AddCategory` / `AddCategoryItem` / `RemoveCategory` 接口，但目前仅作数据记录，物品栏尚未启用类别视图。
- **物品标签（Tag）**：MEI 不再维护独立的标签注册表。请直接通过网易 ModSDK 的 `netease_tags` 或物品 JSON 的 `minecraft:tags` 组件注册标签；查询时调用 `ItemManager.ResolveTag(tag)` 或 `ctx.Registry.TagLookup`（详见 [API §4.9](api.md#tag-lookup)）。例如，将你的自定义原木加入 `minecraft:logs_that_burn` 标签后，它会自动出现在原版熔炉的燃料列表中。

<a id="search"></a>
## 3. 物品搜索（[API §4.7](api.md#search)）

`ctx.Registry.ItemSearchIndex.Search(query)` 复用与物品栏搜索框完全一致的查询语法：

| 语法 | 匹配目标 | 示例 |
|---|---|---|
| 无前缀 | 物品名称模糊匹配（支持原文、全拼、拼音首字母及多音字） | `lvbaos`、`lv bao shi` |
| `@xxx` | 命名空间模糊匹配 | `@skyblue_tech` |
| `#xxx` | 完整悬停文本（支持原文与拼音） | `#攻击伤害` |
| `&xxx` | 物品名称精确匹配（含拼音全拼） | `&铁锭` |
| `$xxx` | 英文物品 ID 模糊匹配 | `$emerald` |
| 空格 / `\|` / `-` | 逻辑与（全部满足）/ 逻辑或（任一满足）/ 逻辑非（排除） | `@minecraft -铁` |

<a id="filters"></a>
## 4. 物品栏筛选与排序（[API §4.8](api.md#item-filters)）

玩家点击搜索框右侧的筛选按钮可打开筛选与排序面板：上方为多选筛选标签（多项同时生效，在搜索结果基础上二次过滤），下方为排序维度与升降序切换。扩展可以向该面板注册自定义筛选项与排序规则：

```python
def OnRegister(self, ctx):
    filters = getattr(ctx.Registry, "ItemFilters", None)  # 建议探测
    if filters is None:
        return
    # 显示名支持本地化键，查不到对应词条时会原样显示
    filters.AddFilter("yourmod:machine", "yourmod.filter.machine", self.IsMachine, order=90)
    filters.AddSort("yourmod:tier", "yourmod.sort.tier", self.TierOf, order=90)


def IsMachine(self, item):
    """返回该物品是否命中筛选；抛出异常时视作未命中。"""
    return item.ItemId.startswith("yourmod:") and "machine" in item.ItemId


def TierOf(self, item):
    """返回可比较的排序键；返回 None 时该物品排在末尾。"""
    return MY_TIERS.get(item.ItemId)
```

注意事项：

- **ID 与顺序**：自定义项的 ID 需带命名空间前缀，重复 ID 会被拒绝（不能覆盖内置项或其他模组的注册项）。`order` 决定菜单中的排列先后：内置项范围为 `10 ~ 80`，原版扩展的「燃料」为 `35`，内置加法项「隐藏物品」为 `1000`。
- **减法筛选与加法筛选**：普通筛选为减法筛选（选中多项取交集）；`AddFilter(..., additive=True)` 为加法筛选，选中后会将平时隐藏的物品中符合条件的条目补充回列表，再交由其他筛选器过滤（如内置的「隐藏物品」）。如需兼容不支持 `additive` 参数的旧版 MEI，请使用 `try ... except TypeError` 回退。
- **数量上限**：筛选面板最多容纳 24 个标签块，超过 8 行后自动支持上下滚动。
- **卸载**：可在 `OnUnload` 中调用 `UnregisterFilter` / `UnregisterSort`；即使不手动注销，全部扩展卸载时 MEI 也会自动恢复为仅含内置项的状态。
- **属性零值注意**：部分原版物品在 `item.Info` 中返回 `0` 而非 `None`（例如方块类燃料的燃烧时长、弓的攻击力），按「大于 0」编写筛选条件时请注意兼容这类边界情况。

下一篇：[05 · 界面集成与交互工具](05-screens-and-tools.md)
