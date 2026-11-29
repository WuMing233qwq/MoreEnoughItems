# MEI 扩展最小示例工程

本目录提供了一个最小可运行的第三方 MEI 扩展示例，演示如何在不强依赖 MEI 的前提下新增一个「研磨」配方类型（圆石 → 沙砾 → 沙子、骨头 → 骨粉），包含配方详情页、Tooltip 配方预览、收藏与置顶支持。

完整文档请参阅 [docs/modding/](../../modding/README.md)。

## 目录结构

| 文件 | 放置位置 | 说明 |
|---|---|---|
| `behavior/SampleMeiScripts/modMain.py` | 行为包脚本根目录 | Mod 入口，注册客户端系统 |
| `behavior/SampleMeiScripts/client_system.py` | 行为包脚本根目录 | 唯一接入点：在 `UiInitFinished` 中获取 `MoreEnoughItems:MeiApi` 组件、检查版本并注册扩展 |
| `behavior/SampleMeiScripts/mei_extension.py` | 行为包脚本根目录 | 扩展主体：定义配方类型、静态来源、配方页脚本与卸载逻辑（全程通过 `ctx` 访问，不直接 `import` MEI 模块） |
| `resource/ui/sample_mei.json` | 资源包 `ui/` | 配方页与 Tooltip 预览的 JSON UI 定义 |
| `resource/ui/_ui_defs.json` | 资源包 `ui/_ui_defs.json` | 将 `ui/sample_mei.json` 合并进你的 UI 定义列表 |
| `resource/texts/zh_CN.lang` | 资源包 `texts/` | 扩展名称与配方类型名称的本地化词条 |

## 快速改造为自己的扩展

1. 将脚本、JSON 与本地化文件中的 `sample` / `SampleMei` / `sample_mei` 替换为你的模组命名空间（扩展 `ID` 与配方类型 `category_id` 均需带命名空间前缀）。
2. 将 `mei_extension.py` 中的 `RECIPES` 替换为你的实际配方数据。
3. 根据你的机器槽位布局调整 `sample_mei.json` 与 `GrindingUIScript`。

## 接入要点

- **动态构建并缓存扩展类**：基类需在运行时通过 `mei.GetExtensionCls()` 获取，因此扩展类写在 `build()` 函数内并缓存。每次进入世界注册同一个类对象是幂等的；若每次重新定义新类会被视为 ID 冲突而拒绝加载。
- **对称注销**：在 `OnUnload` 中依次调用 `UnRegisterScript` 与 `UnRegisterCategory`（会一并注销该类型下的来源），避免退档重进或热重载后产生重复条目。如果还注册了工作站、自定义槽位类型或物品分组，也需对应注销；通过 `ItemManager.AddItems` / `SetHidden` 修改的物品表会在每次进世界时自动重建，无需手动撤销。
- **不覆盖已有类型**：同一个 `category_id` 不允许重复注册（包括原版 `crafting_table` / `furnace` / `fuel` 等）。
- **版本与兼容**：`MIN_API_VERSION` 填写所需最低 API 版本；对于同 API 版本下新增的可选接口，建议使用 `getattr` / `hasattr` 探测后再调用。
- **燃料与能量不进配方**：每条配方通用的驱动资源（燃料、RF/EU 等）不要放入配方 `inputs` 或 `catalysts`，以免导致 `Recipe.Id` 不稳定，在配方页脚本中动态渲染即可（详见 [02 §4.1](../../modding/02-recipes.md#recipe)）。

## 许可协议

本示例工程与 MEI 一致，遵循 **LGPL-3.0** 许可协议（见各源文件头部声明）。参考本示例自行编写模组不受影响；若直接拷贝示例文件使用，请保留文件头部的许可声明。
