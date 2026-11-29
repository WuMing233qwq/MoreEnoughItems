# MEI 扩展开发文档

本目录面向希望适配 **MoreEnoughItems (MEI)** 的第三方模组开发者。通过 MEI 提供的客户端扩展 API，你可以在不强依赖 MEI 的前提下：

- 向 MEI 注册自定义配方类型、配方数据与配方详情页；
- 在物品栏中补充变体物品、隐藏调试物品、配置分组与自定义筛选排序；
- 让自定义容器或设置界面挂载 MEI 侧边栏，并接入工具模式拖拽放置、快捷合成（`+`）与配方查询；
- 为 MEI 内置配方编辑器扩展自定义积木控件。

> 当前扩展 API 版本：`API_VERSION = 2`（仅在发生破坏性变更时递增）。

## 文档导航

| 文档 | 内容概要 | 适用场景 |
|---|---|---|
| [01 · 快速开始](01-getting-started.md) | 软依赖接入、获取 `MeiApi` 组件、编写扩展类、生命周期与注销、资源包组织方式 | **首次接入必读** |
| [02 · 注册配方](02-recipes.md) | `RecipeCategory`、`RecipeSource`、`Recipe` / `Ingredient`、保持 `Recipe.Id` 稳定、催化剂、跨扩展追加与查询 | 让 MEI 展示你的模组配方 |
| [03 · 配方页面与布局](03-recipe-page.md) | 配方页 JSON UI 规范、配方页脚本、槽位渲染、动画节拍、自定义条目类型、动作按钮、托管配方页与单行网格 | 编写自定义配方展示界面 |
| [04 · 物品与物品栏](04-items.md) | 只读物品模型、追加变体与隐藏规则、物品分组、搜索语法、自定义筛选与排序 | 调整物品栏内容与交互 |
| [05 · 界面集成与交互工具](05-screens-and-tools.md) | 界面挂载（`Screens`）、工具模式放置目标（`Drops`）、配方转移（`Transfers`）、主动操作与焦点（`Actions` / `Focus`）、编辑器积木（`Blocks`） | 让你的 UI 与 MEI 联动 |
| [API 参考手册](api.md) | 全部对外组件、门面对象、方法签名、参数与返回值的完整速查表 | 开发过程中随时查阅 |

各篇指南与 [API 参考手册](api.md) 相互链接：指南侧重「怎么用」和最佳实践，参考手册侧重完整的签名与约束说明。

## 整体接入流程

```text
你的客户端系统
  │
  ├── CreateComponent(local_player_id, "MoreEnoughItems", "MeiApi")
  │     └─ 玩家未安装 MEI 时返回 None（软依赖，跳过即可）
  │
  └── mei.RegisterExtension(MyExtensionCls)
        └─ MEI 扩展加载器依次调度：
           OnInit(ctx) ─► OnRegister(ctx) ─► OnReady(ctx)  ...  [退档 / 重载] ─► OnUnload(ctx)
                                │
                                └─ 通过 ctx 访问全部能力：
                                   ctx.Registry · ctx.Types · ctx.UI · ctx.Utils · ctx.Const · ctx.Log
```

## 示例与参考实现

- **最小示例工程**：[docs/samples/mei_sample/](../samples/mei_sample/README.md)  
  完整演示了一个「研磨」配方类型的接入，包含客户端入口、扩展类、配方页 JSON UI 与本地化文件，可直接作为骨架拷贝修改。
- **内置原版扩展**：`mei_behavior/MEIScripts/mei_mod/extensions/vanilla/`  
  MEI 自带的全部原版配方（工作台、熔炉、酿造台等）均通过对外门面实现，适合参考多类型分包与复杂配方的写法。
- **第三方接入实例**：蔚蓝科技（SkyblueTech）的机器与工具适配案例见 [05 · 接入实例](05-screens-and-tools.md#example)。
