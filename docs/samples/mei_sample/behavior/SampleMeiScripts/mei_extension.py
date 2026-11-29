# coding=utf-8

# ----------------------------------------------------------------------
#  mei_extension.py is part of MoreEnoughItems.
#  Copyright (C) 2026 WuMing233qwq <2691068930@qq.com>
#
#  This program is free software: you can redistribute it and/or modify
#  it under the terms of the GNU Lesser General Public License as
#  published by the Free Software Foundation, version 3 only.
#
#  This program is distributed in the hope that it will be useful, but
#  WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
#  See the GNU Lesser General Public License for more details.
#
#  You should have received a copy of the GNU Lesser General Public
#  License along with this program.
#  If not, see <https://www.gnu.org/licenses/>.
# ----------------------------------------------------------------------
"""
MEI 最小扩展示例：注册一个「研磨」配方类型（包含类型定义、静态配方来源、配方页脚本及卸载逻辑）。

本模块不直接 import MEI 的任何内部模块：扩展基类在运行时从 MeiApi 组件获取，
其余注册表、数据类型与 UI 工具均通过生命周期方法的 ctx 参数访问。
"""

CATEGORY_ID = "sample:grinding"
"""配方类型 ID，需带命名空间且全局唯一（不能与已有类型或原版类型重名）。"""

RECIPES = (
    # (原料 ID, 产物 ID, 产物数量)
    ("minecraft:cobblestone", "minecraft:gravel", 1),
    ("minecraft:gravel", "minecraft:sand", 1),
    ("minecraft:bone", "minecraft:bone_meal", 4),
)

_BUILT = {}
"""缓存构建出的扩展类，确保每次重进世界时注册的是同一个类对象。"""


def build(MeiExtension):
    """基于运行时获取的 MeiExtension 基类构建扩展类并缓存。"""
    cls = _BUILT.get(MeiExtension)
    if cls is None:
        cls = _BUILT[MeiExtension] = _make_extension(MeiExtension)
    return cls


def _make_extension(MeiExtension):

    class SampleExtension(MeiExtension):
        ID = "sample:grinding"
        NAME = "sample.mei.ext.name"  # 本地化键，定义于 resource/texts/zh_CN.lang
        DESCRIPTION = "sample.mei.ext.desc"
        AUTHOR = "MEI Sample"
        VERSION = "1.0.0"
        MIN_API_VERSION = 2

        def OnRegister(self, ctx):
            category = ctx.Types.RecipeCategory(
                category_id=CATEGORY_ID,
                name_key="sample.mei.category.grinding",
                icon=("minecraft:grindstone", 0),
                control_def="SampleMei.RECIPES_GRID",  # 定义于 resource/ui/sample_mei.json
                stations=ctx.Registry.ItemFactory.GetStacksFromIds(["minecraft:grindstone"]),
                sort_index=50,
            )
            registry = ctx.Registry.SourceRegistry
            if not registry.RegisterCategory(category):
                ctx.Log.warn("配方类型 {} 注册失败（ID 可能已被占用），跳过后续注册".format(CATEGORY_ID))
                return
            source = ctx.Types.StaticRecipeSource(CATEGORY_ID)
            source.AddAll(_recipes(ctx))
            registry.RegisterSource(source)  # 必须先注册类型，再挂载来源
            ctx.Registry.RecipeUIManager.RegisterScript(CATEGORY_ID, _make_ui_script(ctx))

        def OnUnload(self, ctx):
            # 对称注销 OnRegister 中注册的内容，避免重进世界或热重载时重复注册
            ctx.Registry.RecipeUIManager.UnRegisterScript(CATEGORY_ID)
            ctx.Registry.SourceRegistry.UnRegisterCategory(CATEGORY_ID)  # 会一并注销其名下来源

    return SampleExtension


def _recipes(ctx):  # type: (any) -> list
    """将静态配方表转换为 Recipe 列表，自动跳过当前物品表中不存在的物品。"""
    stacks_of = ctx.Registry.ItemFactory.GetStacksFromIds
    Ingredient = ctx.Types.Ingredient
    recipes = []
    for source_id, result_id, count in RECIPES:
        inputs, outputs = stacks_of([source_id]), stacks_of([result_id], count)
        if not inputs or not outputs:
            continue
        recipes.append(ctx.Types.Recipe(CATEGORY_ID, [Ingredient(inputs, 1)], [Ingredient(outputs, count)]))
    return recipes


def _make_ui_script(ctx):
    """构建配方页脚本：对应 sample_mei.json 中的单个输入格与单个输出格。"""
    binding = ctx.UI.Binding
    render_slot = ctx.UI.Slots.render_slot

    class GrindingUIScript(binding.RecipeUIScript):
        def __init__(self, recipe):
            binding.RecipeUIScript.__init__(self, recipe=recipe)
            self.InputControl = None
            self.OutputControl = None

        def OnCreate(self):
            self.InputControl = self.RecipeControl.GetChildByPath("/wrapper/content/input/0")
            self.OutputControl = self.RecipeControl.GetChildByPath("/wrapper/content/output/0")

        @binding.RecipeBinder.Group(["sample_mei.recipe.input"])
        def InputPanel(self, _):
            inputs = self.Recipe.GetInputs()
            return render_slot(self.InputControl, inputs[0] if inputs else None)

        @binding.RecipeBinder.Group(["sample_mei.recipe.output"])
        def OutputPanel(self, _):
            return render_slot(self.OutputControl, self.Recipe.GetPrimaryOutput())

        def OnDestroy(self):
            self.DestroyBindings()

    return GrindingUIScript
