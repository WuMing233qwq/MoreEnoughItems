# coding=utf-8
# ----------------------------------------------------------------------
#  picker.py is part of MoreEnoughItems.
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
结构化图标流页面选择 / 新建预设浮层（editor.json 的 picker，零缩略图）：
- switch：展示所有已有页面（工作站图标 + 名称 + 槽位规格 + 示例配方物品流），点击直达对应页面
- new：展示全部 6 套内置预设（2×3 一页直览：图标 + 名称 + 槽位规格 + 特性与尺寸），点击即基于该预设创建页面
全部控件静态预置（pk0..pk5），复用 summary.py 差量绘制。
"""
from mod_log import logger

from MEIScripts.constants.texts import EditorText
from MEIScripts.constants.ui import EditorConst, EditorPath
from MEIScripts.mei_mod.state import BookmarkResolver, UserRecipeManager
from MEIScripts.mei_mod.state.user_recipes import page_icon
from MEIScripts.mei_mod.ui_script.mei_ui.blocks.writer import ControlWriter
from MEIScripts.utils.text import error_text, to_unicode

from . import summary
from .form import fit
from .modules import draft

PRESET_ICONS = {
    "craft": "minecraft:crafting_table",
    "furnace": "minecraft:furnace",
    "one": "minecraft:stonecutter_block",
    "two": "minecraft:smithing_table",
    "crush": "minecraft:hopper",
    "alloy": "minecraft:blast_furnace",
}
""" 各预设模板在浮层卡上的展示物品（找不到时回退铅笔图标）"""

NAME_W = 94


class TemplatePicker(object):

    SWITCH = "switch"
    NEW = "new"

    def __init__(self, screen, on_pick_page, on_pick_preset, holds):
        self.Screen = screen
        self.OnPickPage = on_pick_page
        self.OnPickPreset = on_pick_preset
        self.Holds = holds
        self.Mode = None  # type: str or None  # None / "switch" / "new"
        self.Page = 0
        self.CurrentPageId = None
        self.Items = []  # 当前页 6 张卡对应的数据键
        self.Root = self.__Writer(EditorPath.Picker)
        self.Title = self.__Writer(EditorPath.PickerTitle)
        self.Pager = self.__Writer(EditorPath.PickerPager)
        self.Empty = self.__Writer(EditorPath.PickerEmpty)
        self.Prev = self.__Writer(EditorPath.PickerPrev)
        self.Next = self.__Writer(EditorPath.PickerNext)
        self.Cards = []
        self.__BindButton(EditorPath.PickerClose, "close", None)
        self.__BindButton(EditorPath.PickerPrev, "prev", None)
        self.__BindButton(EditorPath.PickerNext, "next", None)
        for idx in range(EditorConst.PickerCards):
            base = EditorPath.PickerCard.format(idx)
            self.Cards.append(self.__Writer(base))
            self.__BindButton(base + "/btn", "pick", idx)

    def __Writer(self, path):  # type: (str) -> ControlWriter or None
        ctrl = self.Screen.GetBaseUIControl(path)
        return ControlWriter(self.Screen, ctrl) if ctrl is not None else None

    def __BindButton(self, path, op, index):
        ctrl = self.Screen.GetBaseUIControl(path)
        if ctrl is None:
            return
        try:
            btn = ctrl.asButton()
            btn.AddTouchEventParams({"isSwallow": True, "pk_op": op, "pk_idx": index})
            btn.SetButtonTouchUpCallback(self.__OnUp)
        except Exception as e:  # noqa
            logger.warn("[MEI/editor] 模板浮层按钮 {} 绑定失败: {}".format(path, error_text(e)))

    def __OnUp(self, args):
        params = args.get("AddTouchEventParams") or {}
        op = params.get("pk_op")
        idx = params.get("pk_idx")
        if op == "close":
            self.Close()
        elif op == "prev":
            if self.Page > 0:
                self.Page -= 1
                self.Refresh(self.CurrentPageId)
        elif op == "next":
            self.Page += 1
            self.Refresh(self.CurrentPageId)
        elif op == "pick" and isinstance(idx, int) and 0 <= idx < len(self.Items):
            key = self.Items[idx]
            mode = self.Mode
            self.Close()
            if mode == self.SWITCH:
                self.OnPickPage(key)
            elif mode == self.NEW:
                self.OnPickPreset(key)

    def IsOpen(self):  # type: () -> bool
        return self.Mode is not None

    def Toggle(self, mode, current_page_id=None):
        if self.Mode == mode:
            self.Close()
            return
        self.Mode = mode
        self.Page = 0
        self.CurrentPageId = current_page_id
        self.Refresh(current_page_id)

    def Close(self):
        self.Mode = None
        self.Items = []
        if self.Root is not None:
            self.Root.SetVisible("", False)

    def Refresh(self, current_page_id=None):
        self.CurrentPageId = current_page_id
        if self.Root is None:
            return
        if self.Mode is None:
            self.Root.SetVisible("", False)
            return
        self.Root.SetVisible("", True)
        if self.Mode == self.NEW:
            entries = self.__PresetEntries()
            title = EditorText.PickerNewTitle
        else:
            entries = self.__PageEntries()
            title = EditorText.PickerSwitchTitle
        if self.Title is not None:
            self.Title.SetText("", title)

        per = EditorConst.PickerCards
        pages = max(1, (len(entries) + per - 1) // per)
        self.Page = max(0, min(self.Page, pages - 1))
        chunk = entries[self.Page * per:(self.Page + 1) * per]
        self.Items = [item["key"] for item in chunk]

        has_pager = pages > 1
        if self.Pager is not None:
            self.Pager.SetVisible("", has_pager)
            if has_pager:
                self.Pager.SetText("", u"{}/{}".format(self.Page + 1, pages))
        if self.Prev is not None:
            self.Prev.SetVisible("", has_pager)
            self.Prev.SetVisible(EditorPath.ButtonMask, self.Page <= 0)
        if self.Next is not None:
            self.Next.SetVisible("", has_pager)
            self.Next.SetVisible(EditorPath.ButtonMask, self.Page >= pages - 1)
        if self.Empty is not None:
            self.Empty.SetText("", EditorText.PickerEmpty)
            self.Empty.SetVisible("", not entries)

        for idx, card in enumerate(self.Cards):
            if card is None:
                continue
            if idx >= len(chunk):
                card.SetVisible("", False)
                continue
            item = chunk[idx]
            card.SetVisible("", True)
            card.SetVisible("/on", bool(item.get("active")))
            card.SetText("/name", fit(item["name"], NAME_W))
            card.SetText("/spec", fit(item["spec"], NAME_W))
            shown_item = card.SetItem("/item", item.get("item"))
            card.SetVisible("/item", shown_item)
            card.SetVisible("/fallback", not shown_item)
            has_flow = summary.paint_flow(card, item.get("flow_in") or (), item.get("flow_out") or (), show_label=False)
            card.SetVisible("/sub", not has_flow)
            if not has_flow:
                card.SetText("/sub", fit(item.get("sub") or u"", NAME_W))

    def __PageEntries(self):  # type: () -> list
        by_page = {}
        for recipe in UserRecipeManager.Recipes():
            by_page.setdefault(recipe["page"], []).append(recipe)
        entries = []
        for page in UserRecipeManager.Pages():
            pid = page["id"]
            rlist = by_page.get(pid) or []
            icon_data = page_icon(page)
            icon_item = BookmarkResolver.ResolveItem(icon_data) if icon_data else None
            name = to_unicode(page.get("name") or EditorText.Unnamed)
            spec = summary.spec_text(page.get("blocks"), len(rlist), len(page.get("vars") or ()), holds=self.Holds)
            ins, outs = summary.sample_flow(rlist, BookmarkResolver.ResolveItem)
            entries.append({
                "key": pid,
                "name": name,
                "spec": spec,
                "sub": EditorText.SummaryNoSample,
                "item": icon_item,
                "flow_in": ins,
                "flow_out": outs,
                "active": pid == self.CurrentPageId,
            })
        return entries

    def __PresetEntries(self):  # type: () -> list
        entries = []
        for pname, (pw, ph, blocks) in draft.PRESETS.items():
            item_id = PRESET_ICONS.get(pname)
            icon_item = BookmarkResolver.ResolveItem({"id": item_id, "aux": 0}) if item_id else None
            entries.append({
                "key": pname,
                "name": EditorText.Presets.get(pname, to_unicode(pname)),
                "spec": summary.spec_text(blocks, holds=self.Holds),
                "sub": summary.preset_sub_text(blocks, pw, ph, holds=self.Holds),
                "item": icon_item,
                "flow_in": (),
                "flow_out": (),
                "active": False,
            })
        return entries
