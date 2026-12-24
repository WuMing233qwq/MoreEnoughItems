# -*- coding: utf-8 -*-

# ----------------------------------------------------------------------
#  script.py is part of MoreEnoughItems.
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

import time

import mod.client.extraClientApi as clientApi

from MEIScripts.constants.texts import BookmarkText
from MEIScripts.constants.ui import CollectionConst, ItemsSidebarPath, PanelProtoConst, UiPathConst
from MEIScripts.common.classes.types import Item
from MEIScripts.mei_mod.state import BookmarkManager, BookmarkResolver, CacheManager
from MEIScripts.mei_mod.state.settings import IsHistoryVisible
from MEIScripts.mei_mod.ui_script.layout import GroupBorderCalculator
from MEIScripts.mei_mod.ui_script.mei_ui.blocks.writer import flush, show_later
from MEIScripts.mei_mod.ui_script.mei_ui.common import base as _base_mod
from MEIScripts.mei_mod.ui_script.mei_ui.common.base import BaseItemsGridScript
from MEIScripts.mei_mod.ui_script.mei_ui.items_sidebar.controls import (
    BookmarkItemPanel, BookmarkItemsGrid, BroderItemPanel, HistoryItemsGrid,
)
from MEIScripts.mei_mod.ui_script.mei_ui.items_sidebar.modules import BookmarkPager, build_pages, frame_key, highlight_key
from MEIScripts.mei_mod.ui_script.mei_ui.modes.manager import ModeManager
from MEIScripts.utils import utilities
from MEIScripts.utils.text import error_text, native_str

ViewBinder = clientApi.GetViewBinderCls()

HISTORY_ROWS = 3
""" 最近浏览几行（设置「启用浏览记录显示」关着时 0：那一块藏起来，收藏占满整列）"""


def _merge_stacks(ingredients):  # type: (any) -> list
    """ 每个格位取第一个候选，同一物品的数量加在一起，按首次出现排 """
    order, items, totals = [], {}, {}
    for ingredient in ingredients or ():
        getter = getattr(ingredient, "get_stacks", None)
        stacks = getter() if callable(getter) else getattr(ingredient, "Stacks", None)
        item = getattr(stacks[0], "Item", None) if stacks else None
        key = BookmarkManager.ItemKey(item) if item is not None else ""
        if not key:
            continue
        getter = getattr(ingredient, "get_amount", None)
        amount = getter() if callable(getter) else 1
        if key not in totals:
            order.append(key)
            items[key] = item
            totals[key] = 0
        totals[key] += max(1, amount or 1)
    return [items[key].stack(count=totals[key]) for key in order]


def _tool_stacks(ingredients):  # type: (any) -> list
    """ 工具（不消耗的物品）：每样取第一个候选、同一物品只留一个，数量一律 1 —— 做几份都只要一把 """
    order, items = [], {}
    for ingredient in ingredients or ():
        getter = getattr(ingredient, "get_stacks", None)
        stacks = getter() if callable(getter) else getattr(ingredient, "Stacks", None)
        item = getattr(stacks[0], "Item", None) if stacks else None
        key = BookmarkManager.ItemKey(item) if item is not None else ""
        if key and key not in items:
            order.append(key)
            items[key] = item
    return [items[key].stack(count=1) for key in order]


def ResolveRecipeRow(entry):  # type: (dict) -> tuple or None
    """
    展开的配方那一行：(产物, 原料, 工具) 三列物品堆；找不回返回 None。现查配方。
    工具是配方给收藏栏看的不消耗物品（GetShownCatalysts，熔炉的燃料不在里面），排在行尾、不乘倍数
    """
    recipe = BookmarkResolver.ResolveRecipe(entry)
    if recipe is None:
        return None
    shown = getattr(recipe, "GetShownCatalysts", None)
    return (_merge_stacks(getattr(recipe, "Outputs", None)), _merge_stacks(getattr(recipe, "Inputs", None)),
            _tool_stacks(shown() if callable(shown) else None))


class ItemsSidebarScript(BaseItemsGridScript):

    def __init__(self):
        BaseItemsGridScript.__init__(self)
        self.MainNode = None  # type: any  # 主节点（mei_ui/core/node.py 的 UIMainNode）

        self.BookmarksGridIns = None
        self.HistoryGridIns = None

        self.PageUpBtnControl = None
        self.PageDownBtnControl = None
        self.PageIndexLabelControl = None
        self.PageIndexProgressBarControl = None
        self.TabPrevBtnControl = None
        self.TabNextBtnControl = None
        self.TabLabelControl = None
        self.TabIndexBarControl = None
        self.ModeBtnControl = None  # 顶栏最左边的模式按钮（普通 / 工具 / 作弊）

        self.__BookmarkCells = {}  # type: dict  # 当前页：格子下标 -> Cell
        self.__BookmarkEdges = {}  # type: dict  # 当前页：格子下标 -> 分组外轮廓的边
        self.__BookmarkRevision = None  # 上次排版时收藏的改动计数，变了就重排
        self.__HighlightKey = None  # type: str or None  # 修饰键高亮：高亮的是哪一条收藏（layout.highlight_key）
        self.__GridsControl = None  # 收藏与最近浏览共同的 stack_panel 容器：空收藏 Grid 隐藏时借它量遮挡起点
        self.__BookmarksVisible = True  # type: bool  # 收藏 Grid 当前是否非空可见（空时隐藏削减渲染开销）
        self.__HistoryGridVisible = True  # type: bool  # 最近浏览 Grid 当前是否非空可见（空时隐藏削减渲染开销）

        self.BookmarksRows = 1
        self.HistoryRows = HISTORY_ROWS
        self.HistoryShown = True  # 设置「启用浏览记录显示」：关着时最近浏览那一块藏起来、不建它的 grid，收藏占满整列

        self.HistoryItems = []
        self.__LastHistorySignature = None
        self.__LastHistoryItemsSignature = None
        self.__LastHistoryAdaptiveVersion = -1
        self.__LastHistoryGridShape = None
        self.__HistoryOccludedSlots = set()
        self.__HistoryVisibleSlotMap = {}
        self.__HistoryBorderEdges = {}

    def GetAvoidAnchorMode(self):
        return "left"

    def GetAvoidGapPx(self):
        return 5

    def InitControls(self):
        self.RootControl = self.MainNode.GetMEIRootControl()
        self.ContentControl = None

        self.WrapperControl = self.MainNode.GetUIControl(UiPathConst.LeftWrapper)
        self.TopControl = self.MainNode.GetUIControl(ItemsSidebarPath.Top)
        self.BottomControl = self.MainNode.GetUIControl(ItemsSidebarPath.Bottom)
        self.__GridsControl = self.MainNode.GetUIControl(ItemsSidebarPath.Root + "/items/grids")

        self.PageUpBtnControl = self.MainNode.GetUIControl(ItemsSidebarPath.PageUpBtn, "button")
        self.PageDownBtnControl = self.MainNode.GetUIControl(ItemsSidebarPath.PageDownBtn, "button")
        self.PageIndexLabelControl = self.MainNode.GetUIControl(ItemsSidebarPath.PageIndexLabel, "label")
        self.PageIndexProgressBarControl = self.MainNode.GetUIControl(ItemsSidebarPath.PageIndexBar, "progress_bar")
        self.TabPrevBtnControl = self.MainNode.GetUIControl(ItemsSidebarPath.TabPrevBtn, "button")
        self.TabNextBtnControl = self.MainNode.GetUIControl(ItemsSidebarPath.TabNextBtn, "button")
        self.TabLabelControl = self.MainNode.GetUIControl(ItemsSidebarPath.TabLabel, "label")
        self.TabIndexBarControl = self.MainNode.GetUIControl(ItemsSidebarPath.TabIndexBar, "progress_bar")

        bookmarks_grid_control = self.MainNode.GetUIControl(ItemsSidebarPath.BookmarksGrid, "grid")
        self.BookmarksGridIns = BookmarkItemsGrid.from_collection_name(bookmarks_grid_control, CollectionConst.SidebarBookmarks, PanelProtoConst.Bookmark, self.BookmarkItemPanelCallback)
        self.BookmarksGridIns.InitBindings()

        self.HistoryGridIns = None
        if self.ApplyHistoryShown():
            history_grid_control = self.MainNode.GetUIControl(ItemsSidebarPath.HistoryGrid, "grid")
            self.HistoryGridIns = HistoryItemsGrid.from_collection_name(history_grid_control, CollectionConst.SidebarHistory, PanelProtoConst.Bordered, self.HistoryItemPanelCallback)
            self.HistoryGridIns.InitBindings()

        self.ItemsGridIns = self.BookmarksGridIns

        self.PageUpBtnControl.AddTouchEventParams({"isSwallow": True})
        self.PageDownBtnControl.AddTouchEventParams({"isSwallow": True})
        self.PageUpBtnControl.SetButtonTouchDownCallback(self.PageUp)
        self.PageDownBtnControl.SetButtonTouchDownCallback(self.PageDown)
        for button, callback in ((self.TabPrevBtnControl, self.TabPrev), (self.TabNextBtnControl, self.TabNext)):
            if button:
                button.AddTouchEventParams({"isSwallow": True})
                button.SetButtonTouchDownCallback(callback)
        self.InitModeButton()

    def ApplyHistoryShown(self):  # type: () -> bool
        """
        设置「启用浏览记录显示」（开界面时读一次）：关着时最近浏览 0 行、那一块藏起来，收藏占满整列。
        那一块的显隐两个方向都写（栏跨开关存活，引擎结论 §22）；一样就不写（SetVisible 每调一次刷新整个界面，引擎结论 §57）
        """
        self.HistoryShown = IsHistoryVisible()
        self.HistoryRows = HISTORY_ROWS if self.HistoryShown else 0
        panel = self.MainNode.GetUIControl(ItemsSidebarPath.HistoryPanel)
        if panel is not None and panel.GetVisible() != self.HistoryShown:
            show_later(panel, self.HistoryShown, getattr(self.MainNode, "ScreenNode", None))
        return self.HistoryShown

    def __GridEffectiveShown(self, grid):  # type: (any) -> bool
        """ 这个 grid 实际是否处于可见状态：侧栏收起或自身因空隐藏时都算不可见（不自检、不问 GetGridItem）"""
        if not self.Shown:
            return False
        if grid is self.BookmarksGridIns:
            return bool(self.__BookmarksVisible)
        if grid is self.HistoryGridIns:
            return bool(self.__HistoryGridVisible)
        return True

    def __SetControlVisibleDeferred(self, control, on):  # type: (any, bool) -> bool
        """ 按需写控件显隐（forceUpdate=False + mark_dirty）；状态未变或无接口时返回 False """
        if control is None:
            return False
        set_visible = getattr(control, "SetVisible", None)
        if not callable(set_visible):
            return False
        get_visible = getattr(control, "GetVisible", None)
        if callable(get_visible) and bool(get_visible()) == bool(on):
            return False
        screen = getattr(self.MainNode, "ScreenNode", None) if self.MainNode else None
        show_later(control, bool(on), screen)
        return True

    def __SyncBookmarksVisible(self, visible, push_on_show=True, flush_now=False):  # type: (bool, bool, bool) -> None
        """ 空收藏页按需隐藏收藏 Grid；从空变非空时先刷新显回再补推行列数，避免藏着推被引擎丢弃（引擎结论 §22/§27/§38）"""
        visible = bool(visible)
        was_visible = self.__BookmarksVisible
        self.__BookmarksVisible = visible
        grid = self.BookmarksGridIns
        if grid is None:
            return
        grid.Shown = self.__GridEffectiveShown(grid)
        changed = self.__SetControlVisibleDeferred(getattr(grid, "Control", None), visible)
        if visible and self.Shown and (not was_visible or changed):
            if flush_now and changed:
                flush()
            if push_on_show and self.Layout is not None:
                grid.SetGridDimension(self.Layout.Cols, self.BookmarksRows, True)

    def __SyncHistoryGridVisible(self, visible, push_on_show=True, flush_now=False):  # type: (bool, bool, bool) -> None
        """ 浏览历史为空时按需隐藏历史 Grid（不干扰 IsHistoryVisible 开关对 HistoryPanel 的控制，引擎结论 §22/§27/§38）"""
        visible = bool(visible)
        was_visible = self.__HistoryGridVisible
        self.__HistoryGridVisible = visible
        grid = self.HistoryGridIns
        if grid is None:
            return
        grid.Shown = self.__GridEffectiveShown(grid)
        changed = self.__SetControlVisibleDeferred(getattr(grid, "Control", None), visible)
        if visible and self.Shown and (not was_visible or changed):
            if flush_now and changed:
                flush()
            if push_on_show and self.Layout is not None and self.HistoryRows > 0:
                grid.SetGridDimension(self.Layout.Cols, self.HistoryRows, True)

    def HasVisibleGrids(self):  # type: () -> bool
        """ 左侧栏是否有至少一个非空可见的 Grid（供 FocusAt 判断中间区域是否实心）"""
        return bool(self.__BookmarksVisible) or (self.HistoryGridIns is not None and bool(self.__HistoryGridVisible))

    def CheckGrids(self):
        """ 覆盖基类自检：隐藏的空 grid 保持 Shown=False，不触发 GetGridItem 报错日志（引擎结论 §38）"""
        now = time.time()
        for grid in self.GetItemGrids():
            grid.Shown = self.__GridEffectiveShown(grid)
            try:
                message = grid.SelfCheck(now)
            except Exception as e:  # noqa
                message = "自检失败: {}".format(error_text(e))
            if message:
                _base_mod.logger.warn("[MEI/grid] {}: {}".format(grid.CollectionName, message))

    def SetShown(self, on):  # type: (bool) -> None
        """ 同步侧栏整体显隐，同时保留空 grid 的隐藏态，避免对空 grid 补推行列数 """
        was, self.Shown = self.Shown, bool(on)
        for grid in self.GetItemGrids():
            grid.Shown = self.__GridEffectiveShown(grid)
        if self.Shown and not was:
            self.Revive()

    def Revive(self):
        if not self.Inited:
            return
        for grid in self.GetItemGrids():
            if self.__GridEffectiveShown(grid):
                grid.Revive()
        self.RefreshAvoidance()

    def _ComputeOccludedSlotsForGrid(self, grid_control, cols, rows, item_size, applied=True):
        """
        收藏 Grid 因空隐藏时，用其紧贴的父容器 grids 量起点；
        最近浏览 Grid 刚从空恢复且高度尚未重排到 rows * item_size 时，从 grids 底边反算起点（引擎结论 §60）
        """
        if not grid_control or not self.MainNode:
            return set()
        if (self.BookmarksGridIns is not None and grid_control is self.BookmarksGridIns.Control
                and not self.__BookmarksVisible and self.__GridsControl is not None):
            grid_control = self.__GridsControl
        elif (self.HistoryGridIns is not None and grid_control is self.HistoryGridIns.Control
                and self.__GridsControl is not None and rows > 0 and item_size > 0):
            expected_h = rows * item_size
            try:
                actual_h = utilities.GetControlSizeInt(grid_control)[1]
            except Exception:  # noqa
                actual_h = 0
            if not self.__HistoryGridVisible or actual_h != expected_h:
                grids_x, grids_y = utilities.GetControlPosInt(self.__GridsControl)
                grids_h = utilities.GetControlSizeInt(self.__GridsControl)[1]
                pos_y = grids_y + max(0, grids_h - expected_h)
                return self.MainNode.DetectAdaptiveOccludedSlots(
                    grids_x, pos_y, cols, rows, item_size, applied=applied)
        return BaseItemsGridScript._ComputeOccludedSlotsForGrid(
            self, grid_control, cols, rows, item_size, applied=applied)

    def InitModeButton(self):
        """
        顶栏最左边的模式按钮：点一下轮换普通 / 工具 / 作弊（docs/architecture/modes.md）。
        颜色由这个界面的 main.Tool 每帧对着 ModeManager.Revision 染 —— 这里只让它下一帧重染一次（栏刚建出来、界面重开）
        """
        self.ModeBtnControl = self.MainNode.GetUIControl(ItemsSidebarPath.ModeButton, "button")
        if self.ModeBtnControl:
            self.ModeBtnControl.AddTouchEventParams({"isSwallow": True})
            self.ModeBtnControl.SetButtonTouchUpCallback(ModeManager.Cycle)
        tool = getattr(self.MainNode, "Tool", None)
        if tool is not None:
            tool.Painted = -1

    def InitItemsList(self):
        self.ItemsPage = BookmarkPager()
        self.RefreshHistoryGrid(force=True)

    def GetItemGrids(self):
        """ 两个 grid：ItemsGridIns 只是收藏栏，最近浏览也要关界面时解绑、定时自检 """
        return [grid for grid in (self.BookmarksGridIns, self.HistoryGridIns) if grid is not None]

    def GetGridRows(self):
        return self.BookmarksRows

    def BuildSlots(self, occluded):
        """
        收藏按行排版（分组另起一行、竖排清单、折叠、展开的配方），见 modules/layout.py；
        外轮廓按当前页算：每个分组一个框，不在分组里的展开配方各自一个框（frame_key）
        """
        cols = self.Layout.Cols
        pages = build_pages(BookmarkManager.Entries(), BookmarkManager.Groups(), cols, self.BookmarksRows,
                            occluded, resolve=ResolveRecipeRow)
        self.ItemsPage.SetPages(pages, BookmarkManager.PageOfTab())
        BookmarkManager.SetPageOfTab(self.ItemsPage.Index)
        cells = self.ItemsPage.Current()
        members = {}
        for slot, cell in cells.items():
            key = frame_key(cell)
            if key is not None:
                members.setdefault(key, set()).add(slot)
        edges = {}
        for slots in members.values():
            edges.update(GroupBorderCalculator.CalculateFromIndices(slots, cols))
        self.__BookmarkCells = cells
        self.__BookmarkEdges = edges
        self.__BookmarkRevision = BookmarkManager.Revision()
        self.__SyncBookmarksVisible(bool(cells), push_on_show=True, flush_now=bool(cells) and self.Timer is not None)

    def RefreshBookmarks(self, force=False):  # type: (bool) -> bool
        """ 收藏有改动（增删改、切页签、换存储位置）才重排，没改动不碰控件 """
        if not force and BookmarkManager.Revision() == self.__BookmarkRevision:
            return False
        self.RefreshSlots(recompute_occlusion=False)
        return True

    def TabPrev(self, _=None):
        BookmarkManager.StepTab(-1)
        self.RefreshBookmarks()

    def TabNext(self, _=None):
        BookmarkManager.StepTab(1)
        self.RefreshBookmarks()

    def UpdateTabLabel(self):
        """ 顶栏的页签号与进度条，样子照底栏的页码；停在「新页签」上时进度条走满 """
        count = BookmarkManager.TabCount()
        if BookmarkManager.IsNewTab():
            text, progress = BookmarkText.TabNew, 1.0
        else:
            current = BookmarkManager.TabIndex() + 1
            text, progress = BookmarkText.TabLabel.format(current, count), float(current) / float(max(1, count))
        if self.TabLabelControl:
            self.TabLabelControl.SetText(native_str(text))
        if self.TabIndexBarControl:
            self.TabIndexBarControl.SetValue(progress)

    def UpdateControlsSize(self):
        if self.BookmarksGridIns and self.BookmarksGridIns.ItemPanels:
            self.BookmarksGridIns.ClearItemPanels()
        if self.HistoryGridIns and self.HistoryGridIns.ItemPanels:
            self.HistoryGridIns.ClearItemPanels()

        layout = self.Layout
        root_pos_x, _ = utilities.GetControlPosInt(self.RootControl)
        root_width, root_height = utilities.GetControlSizeInt(self.RootControl)
        self.AbsoluteRootWidth = root_pos_x + root_width

        layout.Recalculate(root_height)

        # 最近浏览的高：JSON 里写的 default（行数 × 格子），按这一档的格子现算（两侧UI缩放换了格子大小）
        history_height = self.HistoryRows * self.ItemSize
        bookmarks_height = max(self.ItemSize, layout.GridHeight - history_height)
        self.BookmarksRows = max(1, bookmarks_height // self.ItemSize)

        current_wrapper_size = utilities.GetControlSizeInt(self.WrapperControl)
        wrapper_size = (layout.WrapperWidth, root_height)
        if current_wrapper_size != wrapper_size:
            self.WrapperControl.SetSize(wrapper_size, True)

        # 两个 grid 的高在 JSON 里写的 default（行列数 × 格子），推了行列数尺寸就跟着变（引擎结论 §28）；
        # 内容为空时先隐藏并跳过推行列数，避免空侧栏在引擎里实例化整屏空格子
        has_bookmarks = bool(BookmarkManager.Entries())
        self.__SyncBookmarksVisible(has_bookmarks, push_on_show=False, flush_now=False)
        if has_bookmarks:
            self.BookmarksGridIns.SetGridDimension(layout.Cols, self.BookmarksRows, False)
        else:
            self.BookmarksGridIns.Cols = layout.Cols
            self.BookmarksGridIns.Rows = self.BookmarksRows
        if self.HistoryGridIns:
            has_history = bool(CacheManager.GetHistory())
            self.__SyncHistoryGridVisible(has_history, push_on_show=False, flush_now=False)
            if has_history:
                self.HistoryGridIns.SetGridDimension(layout.Cols, self.HistoryRows, False)
            else:
                self.HistoryGridIns.Cols = layout.Cols
                self.HistoryGridIns.Rows = self.HistoryRows

        if self.ItemsPage:
            self.ItemsPage.Rows = self.BookmarksRows
            self.ItemsPage.Cols = layout.Cols
            self.ItemsPage.UpdatePage()

        self.RefreshHistoryGrid(force=True)

    def OnTimerCall(self):
        BaseItemsGridScript.OnTimerCall(self)
        self.RefreshHistoryGrid(force=False)
        self.RefreshBookmarks()

    def UpdateIndexPanel(self):
        if not self.ItemsPage:
            return

        current = self.ItemsPage.current_page_number
        total = self.ItemsPage.total_page
        progress = float(current) / float(total)
        self.PageIndexProgressBarControl.SetValue(progress)
        self.PageIndexLabelControl.SetText("{}/{}".format(current, total))

        enable = total > 1
        utilities.SetButtonEnable(self.PageUpBtnControl, enable)
        utilities.SetButtonEnable(self.PageDownBtnControl, enable)
        self.UpdateTabLabel()

    def BookmarkItemPanelCallback(self, index):
        item_panel_control = self.BookmarksGridIns.GetControlByIndex(index)
        cell = self.__BookmarkCells.get(index)
        if cell is None:
            return BookmarkItemPanel.from_empty(item_panel_control)
        panel = BookmarkItemPanel.from_cell(item_panel_control, cell, self.__BookmarkEdges.get(index, ()))
        panel.HighlightVisible = self.__HighlightKey is not None and highlight_key(cell) == self.__HighlightKey
        return panel

    # 修饰键高亮同一配方（PC；hotkeys/hover.py 每帧问）
# ======================================================================================================================
    def HighlightKeyAt(self, x, y):  # type: (float, float) -> str or None
        """ 这一点上的收藏格属于哪一条配方 / 配方树收藏（只问收藏栏自己的 grid，不走焦点探针）；不是给 None """
        grid = self.BookmarksGridIns
        panel = grid.PanelAt(x, y) if grid is not None else None
        cell = getattr(panel, "Cell", None) if panel is not None else None
        return highlight_key(cell) if cell is not None else None

    def SetHighlight(self, key):  # type: (str or None) -> bool
        """ 高亮这一条收藏的全部格子（None 是都不高亮）；变了才写、才唤醒 grid 的绑定。返回变没变 """
        if key == self.__HighlightKey:
            return False
        self.__HighlightKey = key
        grid = self.BookmarksGridIns
        if grid is None:
            return True
        for panel in grid.ItemPanels.values():
            cell = getattr(panel, "Cell", None)
            panel.HighlightVisible = key is not None and cell is not None and highlight_key(cell) == key
        grid.Wake()
        return True

    def HistoryItemPanelCallback(self, index):
        item_panel_control = self.HistoryGridIns.GetControlByIndex(index)

        if index in self.__HistoryOccludedSlots:
            return BroderItemPanel.from_empty(item_panel_control)

        visible_index = self.__HistoryVisibleSlotMap.get(index)
        if visible_index is None:
            return BroderItemPanel.from_empty(item_panel_control)

        edges = self.__HistoryBorderEdges.get(index, [])

        if isinstance(visible_index, int) and visible_index < len(self.HistoryItems):
            item = self.HistoryItems[visible_index]
            if isinstance(item, Item):
                return BroderItemPanel.from_item_with_borders(item_panel_control, item, edges)
        return BroderItemPanel.from_borders(item_panel_control, edges)

    def OnMouseWheel(self, args):
        x, _ = utilities.GetMousePosInt()
        layout = self.Layout
        root_left = utilities.GetControlPosInt(self.RootControl)[0]

        if x < (root_left + layout.WrapperWidth + 50):
            if args.get("direction") == 1:
                self.PageDown()
            else:
                self.PageUp()

    def PageUp(self, _=None):
        if self.ItemsPage:
            self.ItemsPage.PageUp()
            BookmarkManager.SetPageOfTab(self.ItemsPage.Index)
            self.UpdateUI(update_size=False)

    def PageDown(self, _=None):
        if self.ItemsPage:
            self.ItemsPage.PageDown()
            BookmarkManager.SetPageOfTab(self.ItemsPage.Index)
            self.UpdateUI(update_size=False)

    @staticmethod
    def __BuildHistorySignature(items):
        """ 最近浏览的样子：物品按收藏的身份键（带区分变体的属性 —— 两本附魔书不是同一样），认不出的按实例 """
        result = []
        for item in items:
            key = BookmarkManager.ItemKey(item) if getattr(item, "ItemId", None) is not None else ""
            result.append(key or id(item))
        return tuple(result)

    @staticmethod
    def __BuildVisibleSlotMap(cols, rows, occluded_slots):
        mapping = {}
        visible_index = 0
        total = max(0, cols * rows)
        for slot_index in range(total):
            if slot_index in occluded_slots:
                continue
            mapping[slot_index] = visible_index
            visible_index += 1
        return mapping

    def __GetHistoryOccludedSlots(self):
        if not self.Layout or not self.HistoryGridIns:
            return set()

        return self._ComputeOccludedSlotsForGrid(
            self.HistoryGridIns.Control,
            self.Layout.Cols,
            self.HistoryRows,
            self.ItemSize,
        )

    @staticmethod
    def __BuildHistoryBorderEdges(cols, rows, occluded_slots):
        total = max(0, cols * rows)
        visible_slots = set()
        for slot_index in range(total):
            if slot_index in occluded_slots:
                continue
            visible_slots.add(slot_index)

        return GroupBorderCalculator.CalculateFromIndices(visible_slots, cols)

    def CalcHistoryVisibleCapacity(self):
        if not self.Layout or not self.HistoryGridIns:
            return 0

        base_capacity = max(0, self.Layout.Cols * self.HistoryRows)
        if base_capacity <= 0:
            return 0

        occluded_slots = self.__GetHistoryOccludedSlots()
        visible_capacity = max(0, base_capacity - len(occluded_slots))
        return visible_capacity

    def RefreshHistoryGrid(self, force=False):
        if not self.Layout or not self.HistoryGridIns:
            return False

        history_items = list(CacheManager.GetHistory())
        item_signature = self.__BuildHistorySignature(history_items)
        adaptive_version = self.MainNode.GetAdaptiveGeometryVersion() if self.MainNode else -1
        grid_shape = (self.Layout.Cols, self.HistoryRows)

        if (
            not force
            and self.__LastHistoryItemsSignature == item_signature
            and self.__LastHistoryAdaptiveVersion == adaptive_version
            and self.__LastHistoryGridShape == grid_shape
        ):
            return False

        if not history_items:
            self.__SyncHistoryGridVisible(False, push_on_show=False, flush_now=False)
            if not force and self.__LastHistoryItemsSignature == item_signature and self.__LastHistoryGridShape == grid_shape:
                self.__LastHistoryAdaptiveVersion = adaptive_version
                return False
            self.__LastHistorySignature = (grid_shape, (), item_signature)
            self.__LastHistoryItemsSignature = item_signature
            self.__LastHistoryAdaptiveVersion = adaptive_version
            self.__LastHistoryGridShape = grid_shape
            self.__HistoryOccludedSlots = set()
            self.__HistoryVisibleSlotMap = {}
            self.__HistoryBorderEdges = {}
            self.HistoryItems = []
            if self.HistoryGridIns and self.HistoryGridIns.ItemPanels:
                self.HistoryGridIns.ClearItemPanels()
            return True

        self.__SyncHistoryGridVisible(True, push_on_show=True, flush_now=self.Timer is not None)
        occluded_slots = self.__GetHistoryOccludedSlots()
        signature = (
            grid_shape,
            tuple(sorted(occluded_slots)),
            item_signature,
        )

        if not force and signature == self.__LastHistorySignature:
            self.__LastHistoryAdaptiveVersion = adaptive_version
            return False

        self.__LastHistorySignature = signature
        self.__LastHistoryItemsSignature = item_signature
        self.__LastHistoryAdaptiveVersion = adaptive_version
        self.__LastHistoryGridShape = grid_shape
        self.__HistoryOccludedSlots = set(occluded_slots)
        self.__HistoryVisibleSlotMap = self.__BuildVisibleSlotMap(self.Layout.Cols, self.HistoryRows,
                                                                  self.__HistoryOccludedSlots)
        self.__HistoryBorderEdges = self.__BuildHistoryBorderEdges(self.Layout.Cols, self.HistoryRows,
                                                                   self.__HistoryOccludedSlots)
        self.HistoryItems = history_items

        if self.HistoryGridIns:
            self.HistoryGridIns.ClearItemPanels()

        return True
