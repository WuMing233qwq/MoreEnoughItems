# coding=utf-8
# ----------------------------------------------------------------------
#  layout.py is part of MoreEnoughItems.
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
独立设置中心各分栏的声明式行表（纯逻辑，零引擎依赖）：
把原先挤在「通用」里的全部设置拆分为清晰的 6 大类：
  layout（布局设置 / 分组 / 收藏）、display（信息显示 / 配方树）、float（悬浮窗与挂载）、
  editor（自定义配方 / 多人共享）、keys（按键绑定）、about（关于 / 重置 / 许可证），
由 SettingsScreen 排布在原生 common.scrolling_panel 的定高内容面板里（零 100%c 嵌套）。
"""
from MEIScripts.mei_mod.state.settings import SettingsManager
from MEIScripts.mei_mod.state.settings import builtin as B
from MEIScripts.mei_mod.ui_script.mei_ui.editor import settings as E
from MEIScripts.mei_mod.ui_script.mei_ui.hotkeys import binds as HB
from MEIScripts.mei_mod.ui_script.mei_ui.hotkeys import table as HT
from MEIScripts.mei_mod.ui_script.mei_ui.menu.layout import text_width

from . import license_text

GROUP, TEXT, TOGGLE, SLIDER, ACTION, KEYBIND, LICENSE = (
    "group", "text", "toggle", "slider", "action", "keybind", "license"
)

LAYOUT_GROUPS = (
    ("options.mei.general.group.layout", (
        (B.ROW_ITEMS, "options.mei.general.row_items.hint"),
        (B.SIDE_UI_SCALE, "options.mei.general.side_ui_scale.hint"),
        (B.ADAPTIVE_LAYOUT, "options.mei.general.adaptive.hint"),
        (B.SCREEN_BOUNDS, "options.mei.general.screen_bounds.hint"),
        (B.FIND_BUTTON, "options.mei.general.find_button.hint"),
        (B.HISTORY_VISIBLE, "options.mei.general.history_visible.hint"),
    )),
    ("options.mei.general.group.groups", (
        (B.ITEM_GROUPS, "options.mei.general.item_groups.hint"),
        (B.GROUP_STACK, "options.mei.general.group_stack.hint"),
        (B.GROUP_BADGE, "options.mei.general.group_badge.hint"),
        (B.SEARCH_FULL_GROUP, "options.mei.general.search_full_group.hint"),
    )),
    ("options.mei.general.group.bookmarks", (
        (B.BOOKMARKS_VISIBLE, "options.mei.general.bookmarks_visible.hint"),
        (B.BOOKMARKS_WORLD, "options.mei.general.bookmarks_world.hint"),
    )),
)

DISPLAY_GROUPS = (
    ("options.mei.general.group.display", (
        (B.ADVANCED_TOOLTIP, "options.mei.general.advanced_tooltip.hint"),
        (B.TOUCH_OPPOSITE, "options.mei.general.touch_opposite.hint"),
        (B.SHOW_NAMESPACE, "options.mei.general.show_namespace.hint"),
        (B.SHOW_ITEM_ID, "options.mei.general.show_item_id.hint"),
    )),
    ("options.mei.general.group.tree", (
        (B.TREE_PREVIEW, "options.mei.general.tree_preview.hint"),
    )),
)

FLOAT_GROUPS = (
    ("options.mei.general.group.float", (
        (B.FLOAT_MODE, "options.mei.general.float_mode.hint"),
        (B.FLOAT_THRESHOLD, "options.mei.general.float_threshold.hint"),
        (B.FLOAT_QUICK_COLLAPSE, "options.mei.general.float_quick_collapse.hint"),
        (B.FLOAT_HUD, "options.mei.general.float_hud.hint"),
        (B.FLOAT_COMPAT, "options.mei.general.float_compat.hint"),
    )),
)

RESET_GROUP = (
    ("options.mei.general.group.reset", (
        (B.RESET_ALL, None),
    )),
)

# 兼容全量分组索引（探针对账）
GENERAL_GROUPS = LAYOUT_GROUPS + DISPLAY_GROUPS + FLOAT_GROUPS + RESET_GROUP

TAB_GROUPS = {
    "layout": LAYOUT_GROUPS,
    "display": DISPLAY_GROUPS,
    "float": FLOAT_GROUPS,
}

COLOR_TITLE = (0.92, 0.93, 0.96)
COLOR_GROUP = (0.71, 0.73, 0.82)
COLOR_MUTE = (0.60, 0.62, 0.68)
COLOR_DANGER = (0.95, 0.55, 0.51)
COLOR_ACCENT = (0.56, 0.85, 0.58)
COLOR_WARN = (0.95, 0.72, 0.40)

ROW_GAP = 3
LINE_H = 10


class SettingRow(object):
    """ 右栏单行描述：种类、设置键、标题、说明、是否启用、是否危险红字、行高 """

    __slots__ = ("Kind", "Key", "Title", "Hint", "Enabled", "Danger", "Color", "Height")

    def __init__(self, kind, key="", title=u"", hint=u"", enabled=True, danger=False, color=None, height=20):
        self.Kind = kind
        self.Key = key
        self.Title = title
        self.Hint = hint
        self.Enabled = bool(enabled)
        self.Danger = bool(danger)
        self.Color = color
        self.Height = int(height)


def _to_unicode(value):  # type: (any) -> unicode
    if isinstance(value, unicode):
        return value
    return str(value or "").decode("utf-8", "replace")


def _wrap_lines(text, max_width):  # type: (any, int) -> list
    """ 按估算像素宽把长段落切成若干行 """
    text = _to_unicode(text)
    max_width = max(80, int(max_width))
    lines = []
    for raw in text.split(u"\n"):
        if not raw:
            lines.append(u"")
            continue
        buf = u""
        for ch in raw:
            if buf and text_width(buf + ch) > max_width:
                lines.append(buf)
                buf = ch
            else:
                buf += ch
        if buf:
            lines.append(buf)
    return lines or [u""]


def _spec_row(key, hint_key, text_fn, enabled=True, danger=False, content_w=280):
    # type: (str, str, callable, bool, bool, int) -> SettingRow or None
    spec = SettingsManager.GetSpec(key)
    if spec is None:
        return None
    title = _to_unicode(text_fn(spec.Label))
    hint_lines = _wrap_lines(text_fn(hint_key), max(120, int(content_w) - 14))[:2] if hint_key else []
    hint = u"\n".join(hint_lines)
    extra_h = 10 if len(hint_lines) >= 2 else 0
    if spec.KIND == "toggle":
        return SettingRow(TOGGLE, key, title=title, hint=hint, enabled=enabled, height=(30 + extra_h) if hint else 20)
    if spec.KIND in ("slider", "choice"):
        return SettingRow(SLIDER, key, title=title, hint=hint, enabled=enabled, height=(38 + extra_h) if hint else 28)
    if spec.KIND == "action":
        return SettingRow(ACTION, key, title=title, hint=hint, enabled=enabled, danger=danger, height=22)
    if spec.KIND == "keybind":
        return SettingRow(KEYBIND, key, title=title, enabled=enabled, height=20)
    return None


def _append_groups(rows, groups, text_fn, content_w):
    for group_key, entries in groups:
        rows.append(SettingRow(GROUP, title=_to_unicode(text_fn(group_key)), color=COLOR_GROUP, height=16))
        for key, hint_key in entries:
            row = _spec_row(key, hint_key, text_fn, enabled=True, danger=(key == B.RESET_ALL), content_w=content_w)
            if row is not None:
                rows.append(row)


def build_tab_rows(tab, text_fn, about_text, editor_info, editor_enabled, degraded, content_w=280):
    # type: (str, callable, any, any, bool, bool, int) -> list
    """ 按当前页签生成有序行表（供原生 scrolling_panel 直接全量排布）"""
    if tab == "general":
        tab = "layout"
    rows = []
    if degraded and tab in ("layout", "display", "float", "keys"):
        rows.append(SettingRow(TEXT, title=_to_unicode(text_fn("options.mei.settings.degraded")),
                               color=COLOR_DANGER, height=14))

    if tab in TAB_GROUPS:
        _append_groups(rows, TAB_GROUPS[tab], text_fn, content_w)
        return rows

    if tab == "editor":
        rows.append(SettingRow(GROUP, title=_to_unicode(text_fn("options.mei.editor.group")), color=COLOR_GROUP, height=16))
        r_en = _spec_row(E.USER_RECIPES, None, text_fn, enabled=True, content_w=content_w)
        if r_en is not None:
            rows.append(r_en)
        rows.append(SettingRow(TEXT, title=_to_unicode(editor_info),
                               color=COLOR_ACCENT if editor_enabled else COLOR_WARN, height=14))
        r_open = _spec_row(E.OPEN_EDITOR, None, text_fn, enabled=True, content_w=content_w)
        if r_open is not None:
            rows.append(r_open)
        r_menu = _spec_row(E.MENU_ENTRY, None, text_fn, enabled=editor_enabled, content_w=content_w)
        if r_menu is not None:
            rows.append(r_menu)
        rows.append(SettingRow(GROUP, title=_to_unicode(text_fn("options.mei.editor.group.share")), color=COLOR_GROUP, height=16))
        r_over = _spec_row(E.FORCE_OVERRIDE, "options.mei.editor.override.hint", text_fn, enabled=True, content_w=content_w)
        if r_over is not None:
            rows.append(r_over)
        for line in _wrap_lines(text_fn("options.mei.editor.hint"), content_w - 10):
            rows.append(SettingRow(TEXT, title=line, color=COLOR_MUTE, height=12))
        return rows

    if tab == "keys":
        for line in _wrap_lines(text_fn("options.mei.keys.hint"), content_w - 10):
            rows.append(SettingRow(TEXT, title=line, color=COLOR_MUTE, height=12))
        for group_id, group_label in HT.GROUPS:
            rows.append(SettingRow(GROUP, title=_to_unicode(text_fn(group_label)), color=COLOR_GROUP, height=16))
            for hk in HT.HOTKEYS:
                if hk.Group != group_id:
                    continue
                row = _spec_row(hk.SettingKey, None, text_fn, enabled=True, content_w=content_w)
                if row is not None:
                    rows.append(row)
        rows.append(SettingRow(GROUP, title=_to_unicode(text_fn("options.mei.general.group.reset")), color=COLOR_GROUP, height=16))
        r_reset = _spec_row(HB.RESET_KEY, None, text_fn, enabled=True, danger=True, content_w=content_w)
        if r_reset is not None:
            rows.append(r_reset)
        return rows

    # about（模组信息 + 恢复全部默认设置 + LGPL-3.0 许可证全文）
    rows.append(SettingRow(GROUP, title=_to_unicode(text_fn("options.mei.about.group")), color=COLOR_GROUP, height=16))
    for line in _wrap_lines(about_text, content_w - 10):
        rows.append(SettingRow(TEXT, title=line, color=COLOR_TITLE, height=13))
    _append_groups(rows, RESET_GROUP, text_fn, content_w)
    rows.append(SettingRow(GROUP, title=_to_unicode(text_fn("options.mei.about.group.license")), color=COLOR_GROUP, height=16))
    wrapped = []
    for para in license_text.PARAGRAPHS:
        wrapped.extend(_wrap_lines(para, content_w - 14))
        wrapped.append(u"")
    body = u"\n".join(wrapped).rstrip(u"\n")
    body_h = max(40, len(wrapped) * LINE_H + 8)
    rows.append(SettingRow(LICENSE, title=body, color=COLOR_MUTE, height=body_h))
    return rows


def place_rows(rows):  # type: (list) -> tuple
    """ 计算所有行在原生 scrolling_content 里的 Y 坐标与总高度 -> (placed, total_h) """
    placed = []
    y = 4
    for row in rows:
        placed.append((y, row))
        y += row.Height + ROW_GAP
    return placed, max(20, y + 4)
