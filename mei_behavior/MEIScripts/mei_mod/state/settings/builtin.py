# coding=utf-8
# ----------------------------------------------------------------------
#  builtin.py is part of MoreEnoughItems.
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
from .kinds import Action, Choice, Slider, Toggle
from .manager import SettingsManager

MOUNT_OFF = "off"
MOUNT_HEADLESS = "headless"
MOUNT_FLOAT = "float"

MOUNT_OPTIONS = (
    (MOUNT_OFF, "options.mei.mount.off"),
    (MOUNT_HEADLESS, "options.mei.mount.headless"),
    (MOUNT_FLOAT, "options.mei.mount.float"),
)


class _MountChoice(Choice):
    """ 挂载方式三档（关闭 / 仅快速查询 / 悬浮窗）：兼容旧存档里的布尔开关（True 迁为悬浮窗，False 迁为关闭）"""

    def Coerce(self, value):  # type: (any) -> str
        if isinstance(value, bool):
            return MOUNT_FLOAT if value else MOUNT_OFF
        return Choice.Coerce(self, value)

ROW_ITEMS = "row_items"
""" 物品栏与侧栏每行最多几格 """

DEFAULT_ROW_ITEMS = 6

SIDE_UI_SCALE = "side_ui_scale"
""" 两侧UI缩放：1 是现在的大小（格子 20、上下栏 22），0 是小一档（格子 18、栏 20，mei_ui/common/scale.py）；开界面建两栏时读 """

ADAPTIVE_LAYOUT = "adaptive_layout"
""" 自适应：被原版界面盖住的格子留空、搜索栏与翻页栏缩窄避让；关掉两者都停 """

FIND_BUTTON = "find_button"
""" 搜索框旁的查询按钮（只在触屏出现：点一下进查找状态，再点要查的格子出二级菜单）；开界面时读 """

HISTORY_VISIBLE = "history_visible"
""" 收藏栏底下的最近浏览（左下角那一块）；关掉时那一块藏起来、收藏占满整列。开界面时读 """

SCREEN_BOUNDS = "screen_bounds"
"""
二级菜单真实尺寸自适应：开着时 tooltip、触屏菜单、配方树的节点菜单贴整个屏幕的边（界面最外层的控件）；
关着（缺省）贴 MEI 挂载的根面板（去掉安全区边距的可用区域）—— 有的机型安全区里的按钮点不到。每次摆位置时读
"""

ITEM_GROUPS = "item_groups"
""" 物品栏的物品分组（可收起 / 展开的组头）；关掉时物品一样一样平铺。建物品栏的分页时读 """

GROUP_STACK = "group_stack"
""" 组头叠着画组里前两样（两个小图标错开）；关掉时组头只画第一样（普通的一个图标）。组头建出来时读 """

GROUP_BADGE = "group_badge"
""" 组头右下角的 +/- 角标（收着 / 展开）；关掉时不画。组头建出来时读 """

SEARCH_FULL_GROUP = "search_full_group"
""" 搜索时组里没搜到的也跟着出来（整组）；关掉时组里只有搜到的那几样（照样按组折成组头）。排物品栏的分页时读 """

BOOKMARKS_VISIBLE = "bookmarks_visible"
""" 显示左侧栏（收藏与最近浏览）；开界面时读 """

BOOKMARKS_WORLD = "bookmarks_world"
""" 收藏按存档分开保存；关着是全局一份 """

ADVANCED_TOOLTIP = "advanced_tooltip"
""" 高级 Tooltip（配方预览、接受物品这类 MEI 自己的悬浮面板）；关掉时一律不出，格子照常出原版悬停文字。开界面时读 """

TOUCH_OPPOSITE = "touch_opposite"
""" 触屏菜单摆到点的那一格的另一侧屏幕边上（方便两只手操作：右手点、左手按菜单）；关着照常按区域摆。开界面时读 """

SHOW_NAMESPACE = "show_namespace"
""" 物品的悬停文字最底下写命名空间（蓝色斜体，照 Java 版显示模组名的样子）；格子建出来时读 """

SHOW_ITEM_ID = "show_item_id"
""" 物品的悬停文字里写英文 ID（深灰，照 Java 版的高级提示框），在命名空间那一行上面；格子建出来时读 """

FLOAT_MODE = "float_mode"
""" 悬浮窗模式：支持 MEI 的界面也不展开 MEI，只显示悬浮窗（点 MEI 再展开）；开界面时读 """

FLOAT_THRESHOLD = "float_threshold"
""" 自动收起阈值：物品栏或收藏栏任一侧每行排得下的格数小于它就收成悬浮窗、都够了再展开；0 是不自动收。悬浮窗模式开着时不管 """

FLOAT_QUICK_COLLAPSE = "float_quick_collapse"
""" 从悬浮窗点开（带黑底）时点空白处（黑底）就收起，MEI 自己的界面里是关掉它；默认关 —— 太容易误触。开界面时读 """

FLOAT_HUD = "float_hud"
""" 游戏界面（HUD）上也显示悬浮窗；回到 HUD 时读 """

FLOAT_COMPAT = "float_compat"
""" 未支持 MEI 的界面也显示悬浮窗（兼容性不做保证）；打开界面时读 """

TREE_PREVIEW = "tree_preview"
""" 配方树节点菜单里渲染这条配方的预览（各类型的 PREVIEW）；关掉就直接用配方条（工作方块 + 原料 → 产物）。每次开菜单时读 """

RESET_ALL = "reset_all"


def RegisterBuiltinSettings():  # type: () -> None
    """ 登记 MEI 自带的设置项，重复调用无副作用 """
    if SettingsManager.GetSpec(RESET_ALL) is not None:
        return
    for spec in (
        Slider(ROW_ITEMS, "options.mei.general.row_items", 1, 12, step=1, default=DEFAULT_ROW_ITEMS),
        Slider(SIDE_UI_SCALE, "options.mei.general.side_ui_scale", 0, 1, step=1, default=1),
        Toggle(ADAPTIVE_LAYOUT, "options.mei.general.adaptive", default=True),
        Toggle(SCREEN_BOUNDS, "options.mei.general.screen_bounds", default=False),
        Toggle(FIND_BUTTON, "options.mei.general.find_button", default=True),
        Toggle(HISTORY_VISIBLE, "options.mei.general.history_visible", default=True),
        Toggle(ITEM_GROUPS, "options.mei.general.item_groups", default=True),
        Toggle(GROUP_STACK, "options.mei.general.group_stack", default=True),
        Toggle(GROUP_BADGE, "options.mei.general.group_badge", default=True),
        Toggle(SEARCH_FULL_GROUP, "options.mei.general.search_full_group", default=True),
        Toggle(BOOKMARKS_VISIBLE, "options.mei.general.bookmarks_visible", default=True),
        Toggle(BOOKMARKS_WORLD, "options.mei.general.bookmarks_world", default=False),
        Toggle(ADVANCED_TOOLTIP, "options.mei.general.advanced_tooltip", default=True),
        Toggle(TOUCH_OPPOSITE, "options.mei.general.touch_opposite", default=False),
        Toggle(SHOW_NAMESPACE, "options.mei.general.show_namespace", default=True),
        Toggle(SHOW_ITEM_ID, "options.mei.general.show_item_id", default=False),
        Toggle(FLOAT_MODE, "options.mei.general.float_mode", default=False),
        Slider(FLOAT_THRESHOLD, "options.mei.general.float_threshold", 0, 11, step=1, default=0),
        Toggle(FLOAT_QUICK_COLLAPSE, "options.mei.general.float_quick_collapse", default=False),
        _MountChoice(FLOAT_HUD, "options.mei.general.float_hud", MOUNT_OPTIONS, default=MOUNT_OFF),
        _MountChoice(FLOAT_COMPAT, "options.mei.general.float_compat", MOUNT_OPTIONS, default=MOUNT_OFF),
        Toggle(TREE_PREVIEW, "options.mei.general.tree_preview", default=True),
        Action(RESET_ALL, "options.mei.general.reset_all", SettingsManager.ResetAll),
    ):
        SettingsManager.Register(spec)


def GetRowItems():  # type: () -> int
    """ 每行最多几格；设置项没登记时给默认值 """
    return SettingsManager.Get(ROW_ITEMS) or DEFAULT_ROW_ITEMS


def GetSideUiScale():  # type: () -> int
    """ 两侧UI缩放：1 是现在的大小、0 是小一档；设置项没登记时是 1 """
    value = SettingsManager.Get(SIDE_UI_SCALE)
    return 1 if value is None else int(value)


def IsAdaptiveEnabled():  # type: () -> bool
    """ 自适应开关；设置项没登记时按开 """
    return SettingsManager.Get(ADAPTIVE_LAYOUT) is not False


def IsBookmarksVisible():  # type: () -> bool
    """ 左侧栏显不显示；设置项没登记时按显示 """
    return SettingsManager.Get(BOOKMARKS_VISIBLE) is not False


def IsBookmarksWorldSpecific():  # type: () -> bool
    """ 收藏是否按存档分开保存；设置项没登记时按全局 """
    return SettingsManager.Get(BOOKMARKS_WORLD) is True


def IsAdvancedTooltipEnabled():  # type: () -> bool
    """ 高级 Tooltip 开不开；设置项没登记时按开 """
    return SettingsManager.Get(ADVANCED_TOOLTIP) is not False


def IsTouchOppositeSide():  # type: () -> bool
    """ 触屏菜单摆不摆到另一侧屏幕边上；设置项没登记时按不摆 """
    return SettingsManager.Get(TOUCH_OPPOSITE) is True


def IsNamespaceShown():  # type: () -> bool
    """ 悬停文字最底下写不写命名空间；设置项没登记时按写 """
    return SettingsManager.Get(SHOW_NAMESPACE) is not False


def IsItemIdShown():  # type: () -> bool
    """ 悬停文字里写不写英文 ID；设置项没登记时按不写 """
    return SettingsManager.Get(SHOW_ITEM_ID) is True


def IsFindButtonEnabled():  # type: () -> bool
    """ 搜索框旁的查询按钮；设置项没登记时按开 """
    return SettingsManager.Get(FIND_BUTTON) is not False


def IsHistoryVisible():  # type: () -> bool
    """ 收藏栏底下的最近浏览；设置项没登记时按显示 """
    return SettingsManager.Get(HISTORY_VISIBLE) is not False


def IsItemGroupsEnabled():  # type: () -> bool
    """ 物品栏分不分组；设置项没登记时按分 """
    return SettingsManager.Get(ITEM_GROUPS) is not False


def IsScreenBoundsEnabled():  # type: () -> bool
    """ 二级菜单按整个屏幕算边界；设置项没登记时按关（贴挂载的根面板）"""
    return SettingsManager.Get(SCREEN_BOUNDS) is True


def IsGroupStackEnabled():  # type: () -> bool
    """ 组头叠着画两样；设置项没登记时按开 """
    return SettingsManager.Get(GROUP_STACK) is not False


def IsGroupBadgeEnabled():  # type: () -> bool
    """ 组头的 +/- 角标；设置项没登记时按开 """
    return SettingsManager.Get(GROUP_BADGE) is not False


def IsSearchFullGroupEnabled():  # type: () -> bool
    """ 搜索时补全整组；设置项没登记时按开 """
    return SettingsManager.Get(SEARCH_FULL_GROUP) is not False


def IsFloatModeForced():  # type: () -> bool
    """ 悬浮窗模式；设置项没登记时按关 """
    return SettingsManager.Get(FLOAT_MODE) is True


def GetFloatThreshold():  # type: () -> int
    """ 自动收起阈值；设置项没登记时是 0（不自动收）"""
    value = SettingsManager.Get(FLOAT_THRESHOLD)
    return int(value) if value else 0


def IsFloatQuickCollapse():  # type: () -> bool
    """ 点空白处（黑底）快速收起悬浮窗；设置项没登记时按关 """
    return SettingsManager.Get(FLOAT_QUICK_COLLAPSE) is True


def GetHudMountMode():  # type: () -> str
    """ HUD 的挂载方式：off（关闭）/ headless（仅快速查询）/ float（悬浮窗）"""
    value = SettingsManager.Get(FLOAT_HUD)
    if value is True:
        return MOUNT_FLOAT
    return value if value in (MOUNT_OFF, MOUNT_HEADLESS, MOUNT_FLOAT) else MOUNT_OFF


def GetCompatMountMode():  # type: () -> str
    """ 未支持 MEI 界面的挂载方式：off（关闭）/ headless（仅快速查询）/ float（悬浮窗）"""
    value = SettingsManager.Get(FLOAT_COMPAT)
    if value is True:
        return MOUNT_FLOAT
    return value if value in (MOUNT_OFF, MOUNT_HEADLESS, MOUNT_FLOAT) else MOUNT_OFF


def IsFloatOnHud():  # type: () -> bool
    """ HUD 上是否以悬浮窗形态展示 MEI """
    return GetHudMountMode() == MOUNT_FLOAT


def IsFloatCompat():  # type: () -> bool
    """ 未支持 MEI 的界面是否以悬浮窗形态强制兼容 """
    return GetCompatMountMode() == MOUNT_FLOAT


def IsTreePreviewEnabled():  # type: () -> bool
    """ 配方树节点菜单里出不出配方预览；设置项没登记时按开 """
    return SettingsManager.Get(TREE_PREVIEW) is not False
