# 01 · 快速开始

> 返回目录：[README](README.md) · 接口速查：[API 参考](api.md)

## 1. 接入前的四条约定

1. **只通过组件和 `ctx` 访问 MEI，不要 `import MEIScripts`。**  
   第三方模组无法直接依赖 MEI 的内部包结构。扩展基类通过 `CreateComponent` 获取，其余注册表、类型、UI 工具均通过生命周期方法的参数 `ctx` 获取。
2. **扩展类必须在函数内动态定义。**  
   基类 `MeiExtension` 是在运行时从组件拿到的，直接写在模块顶层会导致 `NameError`，需要包在工厂函数里创建并缓存。
3. **默认按软依赖处理，务必判空。**  
   玩家未安装 MEI 时，获取组件会失败或返回 `None`。接入代码应当静默跳过，不能影响模组自身运行。
4. **无需关心 MEI 的初始化顺序。**  
   随时可以调用 `RegisterExtension`。如果 MEI 尚未完成装配，扩展会自动进入等待队列；如果已经装配完毕，则会立即执行加载。

<a id="component"></a>
## 2. 获取 MEI 组件（[API §1](api.md#component)）

`CreateComponent` 需要传入本地玩家 ID，因此不能在客户端系统的 `__init__` 中调用，建议放在 `UiInitFinished` 事件回调中执行：

```python
# YourModScripts/client/mei_bridge.py
import mod.client.extraClientApi as clientApi

Api = None


def Connect():  # type: () -> bool
    """尝试获取 MEI API 组件；玩家未安装 MEI 时返回 False。"""
    global Api
    if Api is not None:
        return True
    try:
        player_id = clientApi.GetLocalPlayerId()
        component = clientApi.CreateComponent(player_id, "MoreEnoughItems", "MeiApi") if player_id else None
    except Exception:
        # MEI 未加载时引擎行为可能因版本而异，统一视为未安装
        return False
    if not component:
        return False
    Api = component
    return True
```

拿到组件后，请使用 `Api.GetApiVersion()` 判断接口兼容性，不要使用 `Api.GetModVersion()`（后者仅用于展示）。

## 3. 编写并注册扩展类

```python
# YourModScripts/client/mei_extension.py
from . import mei_bridge

_BUILT = None


def Build():  # type: () -> type or None
    """构建扩展类。同一游戏进程中只应创建一次并缓存。"""
    global _BUILT
    if _BUILT is not None or not mei_bridge.Connect():
        return _BUILT

    MeiExtension = mei_bridge.Api.GetExtensionCls()

    class MachinesExtension(MeiExtension):
        ID = "yourmod:machines"           # 必须包含命名空间前缀
        NAME = "yourmod.mei.ext.machines" # 本地化键
        AUTHOR = "You"
        VERSION = "1.0.0"
        MIN_API_VERSION = 2

        def __init__(self):
            # 构造阶段不要访问引擎接口或 MEI 注册表
            self.Registered = []

        def OnRegister(self, ctx):
            # 在此注册配方类型、配方来源、配方页脚本等（见 02、03 篇）
            pass

        def OnUnload(self, ctx):
            # 注销在 OnRegister 中注册的内容
            pass

    _BUILT = MachinesExtension
    return _BUILT


def Setup():
    """在 UiInitFinished 之后调用；每次进入世界都会注册同一个类。"""
    cls = Build()
    if cls is not None:
        mei_bridge.Api.RegisterExtension(cls)
```

这里有两点需要注意：

- **传入类而非实例**：由 MEI 控制实例化时机，避免在 `__init__` 中过早调用引擎接口引发时序问题。
- **缓存构建出的类**：每次重进世界都会触发 `UiInitFinished`。MEI 对**同一个类对象**的重复注册是幂等的；如果每次都动态生成新类，会被判定为不同扩展抢占同一个 `ID` 而被拒绝。
- 同理，继承 `RecipeSource`、`RecipeUIScript` 等运行时类的代码也应封装在工厂函数中。

<a id="lifecycle"></a>
## 4. 生命周期与注销规范（[API §2](api.md#extension)）

MEI 按以下四个阶段调度扩展，每个阶段传入同一个 `ctx` 实例：

| 阶段 | 执行时机 | 适用场景 |
|---|---|---|
| `OnInit(ctx)` | 最先执行 | 注册其他扩展在 `OnRegister` 阶段需要依赖的基础数据（如自定义比较器等） |
| `OnRegister(ctx)` | 核心注册阶段 | 注册配方类型、配方来源、配方页脚本、物品变体、自定义界面与交互（**大多数扩展只需实现此阶段与 `OnUnload`**） |
| `OnReady(ctx)` | 所有扩展完成 `OnRegister` 之后 | 跨扩展操作，例如向原版或其他模组的配方类型追加工作站、来源，或向共享物品分组追加物品 |
| `OnUnload(ctx)` | 退出世界或热重载前 | 清理本扩展注册的资源，确保重进世界时不产生重复或残留 |

### 注册与注销对照表

凡是在 `OnRegister` / `OnReady` 中主动注册的资源，均应在 `OnUnload` 中对应注销，否则重进世界时可能触发重复注册或数据残留：

| 注册方式 | 对应注销方式 | 说明 |
|---|---|---|
| `SourceRegistry.RegisterCategory` / `RegisterSource` | `UnRegisterCategory` / `UnRegisterSource` | `UnRegisterCategory` 会一并移除该类型下挂载的来源 |
| `RecipeUIManager.RegisterScript` | `UnRegisterScript` | 注销配方页脚本 |
| `category.AddStation(stack, owner=self.ID)` | `category.RemoveStationsByOwner(self.ID)` | 仅移除本扩展追加的工作站 |
| `ctx.UI.Screens.Register` | `ctx.UI.Screens.Unregister` | 注销界面挂载配置 |
| `ctx.UI.Slots.Register` | `ctx.UI.Slots.Unregister` | 建议探测后调用 |
| `ctx.UI.Drops.Register` | `ctx.UI.Drops.Unregister` / `UnregisterAll` | 卸载时 MEI 也会兜底清理 |
| `ctx.UI.Transfers.Register` | `ctx.UI.Transfers.Unregister` / `UnregisterAll` | 卸载时 MEI 也会兜底清理 |
| `ctx.UI.Focus.Register` | `ctx.UI.Focus.Unregister` / `UnregisterAll` | 卸载时 MEI 也会兜底清理 |
| `ctx.UI.Blocks.Register` | `ctx.UI.Blocks.Unregister` / `UnregisterAll` | 卸载时 MEI 也会兜底清理 |
| `ItemFilters.AddFilter` / `AddSort` | `UnregisterFilter` / `UnregisterSort` | 卸载时 MEI 会重置回内置项 |
| `ItemOrganizer.AddGroup` / `AddCategory` | `RemoveGroup` / `RemoveCategory` | 建议探测后调用 |
| 向共享分组 `AddGroupItem` | `RemoveGroupItem` | 仅移除自己添加的物品，详见 [04 §2](04-items.md#organizer) |
| `ItemManager.AddItems` / `SetHidden` | 无需注销 | 每次进入世界物品表都会重建，下次 `OnRegister` 会重新执行 |

### 准入校验与异常隔离

- **准入校验**：扩展必须满足 `ID` 包含冒号 `:`、`ID` 未被占用、`MIN_API_VERSION` 不高于当前 MEI 的 `API_VERSION`、传入的是 `MeiExtension` 子类本身。任一条件不满足时，MEI 会拒绝加载并输出日志。
- **异常隔离**：任一生命周期方法抛出异常时，MEI 会捕获异常并以 `[MEI/ext:<你的 ID>]` 前缀记录日志，仅跳过当前阶段，不会影响其他扩展正常运行。

## 5. 兼容旧版 MEI（能力探测）

MEI 遵循**纯新增接口不递增 `API_VERSION`** 的原则。这意味着在相同 `API_VERSION` 下，较旧版本的 MEI 可能不包含近期新增的子接口或参数。

使用这类可选能力时，应通过 `getattr` / `hasattr` 探测是否存在，缺失时优雅降级，避免整个扩展加载失败：

```python
screens = getattr(ctx.UI, "Screens", None)
if screens is None:
    ctx.Log.warn("当前 MEI 版本不支持 ctx.UI.Screens，跳过界面挂载")
else:
    screens.Register("yourmod.machine_screen", {"ContentPaths": ["/root_panel"]})
```

[API 参考手册](api.md) 中标注了「建议探测」的接口都应按此方式调用。`MIN_API_VERSION` 填写你实际依赖的最低版本即可：填得过高会导致旧版 MEI 拒绝加载，填得过低则可能在旧版上遇到接口缺失。

## 6. 资源包组织建议

自定义配方页的 JSON UI 放在**你自己的资源包**中，推荐单独归类到一个子目录便于维护：

```text
resource_pack/ui/
  mei_recipes/          # 存放所有 MEI 相关配方页布局
    common.json
    grinder_ui.json
  _ui_defs.json         # 记得在此登记新增的 JSON 文件
```

- **跨资源包控件引用**：JSON UI 的命名空间在加载时全局共享，你可以直接通过 `@` 引用 MEI 提供的公共控件（例如 `"0@mei_common.item_panel"`、`"buttons@mei_recipe_common.buttons_panel_vertical"`）。当玩家未安装 MEI 时，你的扩展不会注册、配方页不会被打开，这些引用不会导致你模组自己的其他界面失效。
- **贴图路径**：贴图同样全局共享，但若某个控件在**未安装 MEI 时也会显示**，请不要引用 `textures/ui/mei/...`，应自带贴图以避免缺图。

<a id="ask"></a>
## 7. 接口缺失与参考实现

- 如果 `ctx` 上没有提供你需要的能力，**请勿依赖 `ctx.Scripts` 访问内部模块**（内部结构随时可能重构），欢迎直接提交 Issue 说明需求。
- 需要参考多配方类型的目录拆分与规范写法，可以直接查看 MEI 内置的原版扩展 `mei_behavior/MEIScripts/mei_mod/extensions/vanilla/`（采用「一个配方类型一个子包」的结构，全程通过公共门面调用）。

下一篇：[02 · 注册配方](02-recipes.md)
