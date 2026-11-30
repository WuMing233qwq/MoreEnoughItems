# coding=utf-8
# ----------------------------------------------------------------------
#  settings.py is part of MoreEnoughItems.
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
设置 MEI 独立设置中心的「自定义配方」页（docs/architecture/settings.md §6）：
- 「启用自定义配方」（Toggle，缺省开）
- 一行字写现在有几个页面、几条配方（绑定 names.EDITOR）
- 统一入口「打开自定义配方」（Action，进入合并后的自定义配方管理与编辑中心；自定义配方关着时也能进入管理分组/导入导出）
- 「启用在二级菜单显示添加配方」（Toggle，缺省关；自定义配方关着时灰着）
- 「启用强制覆盖」（Toggle，缺省开）
设置项在界面层登记（照 hotkeys/binds.py），client/main_sys 构造期调
"""
from MEIScripts.mei_mod.state.settings import Action, SettingsManager, Toggle

USER_RECIPES = "user_recipes"
OPEN_EDITOR = "open_editor"
OPEN_MANAGER = "open_manager"
MENU_ENTRY = "editor_menu"
FORCE_OVERRIDE = "share_override"


def RegisterSettings():  # type: () -> None
    """ 登记「自定义配方」页的几行（不碰引擎；重复调用无副作用）"""
    if SettingsManager.GetSpec(OPEN_EDITOR) is not None:
        return
    SettingsManager.Register(Toggle(USER_RECIPES, "options.mei.editor.enabled", default=True))
    SettingsManager.Register(Action(OPEN_EDITOR, "options.mei.editor.open", OpenFromSettings))
    SettingsManager.Register(Toggle(MENU_ENTRY, "options.mei.editor.menu", default=False))
    SettingsManager.Register(Toggle(FORCE_OVERRIDE, "options.mei.editor.override", default=True))


def IsUserRecipesEnabled():  # type: () -> bool
    """ 自定义配方开着没有（缺省开；设置项没登记时也按开）"""
    value = SettingsManager.Get(USER_RECIPES)
    return True if value is None else bool(value)


def IsForceOverride():  # type: () -> bool
    """ 多人游戏里操作员统一的配方：自动下载、同 Id 替换本地的（缺省开；设置项没登记时也按开）"""
    value = SettingsManager.Get(FORCE_OVERRIDE)
    return True if value is None else bool(value)


def IsMenuEntryShown():  # type: () -> bool
    """ 物品的触屏菜单「更多」里出不出「添加配方」：自定义配方开着、这一项也开着（缺省关）"""
    return IsUserRecipesEnabled() and bool(SettingsManager.Get(MENU_ENTRY))


def OpenFromSettings():
    """ 统一入口：压栈打开合并后的自定义配方界面（默认进入管理视图，关着自定义配方也能整理分组与导入导出）"""
    from . import OpenMeiEditor
    OpenMeiEditor(mode="manage", allow_disabled=True)


def OpenManagerFromSettings():
    """ 兼容入口：转调统一入口 """
    OpenFromSettings()
