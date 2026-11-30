# coding=utf-8
# ----------------------------------------------------------------------
#  manage.py is part of MoreEnoughItems.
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
统一自定义配方中心的「管理」视图控制器（合并原管理器，复用 manager/panels.py、editor/form.py 与 editor/summary.py）：
- 左栏复用编辑器的 Form 池：展示本地分组与服务器共享分组（新建分组 / 导入 / 刷新 / 移动页面目标选择）
- 右栏在本地分组下提供两个子视图：
  1. 「页面与配方」（默认）：上方全宽结构化页面摘要卡（工作站大图标 + 槽位规格 + 示例配方物品流），下方展示选中页面的可视化配方卡（原料 → 产物 + 解析后的变量说明 + 隐藏格角标）
  2. 「分组设置」：复用 Form + manager/panels.py 编辑分组自身属性（名称、介绍、启用/共享、导出、解散、删除），不再重复列纯文字页面表
- 选中服务器共享分组时自动展示复用 Form 的服务器共享详情（订阅、启用、统一、复制到本地、删除）
"""
from mod_log import logger

from MEIScripts.constants.texts import EditorText, ManagerText
from MEIScripts.constants.ui import EditorConst, EditorPath
from MEIScripts.mei_mod.client.share import ShareClient
from MEIScripts.mei_mod.state import BookmarkResolver, UserRecipeManager, UserShareManager
from MEIScripts.mei_mod.state.user_pack import decode_pack, encode_pack
from MEIScripts.mei_mod.state.user_recipes import DEFAULT_GROUP, interpolate_text, page_icon
from MEIScripts.mei_mod.ui_script.mei_ui.blocks.writer import ControlWriter
from MEIScripts.mei_mod.ui_script.mei_ui.manager import panels as mgr_panels
from MEIScripts.mei_mod.ui_script.mei_ui.manager.script import get_clipboard, set_clipboard
from MEIScripts.utils.text import error_text, to_unicode

from . import summary
from .form import Form, fit

PAGE_CARD_H = 40
RECIPE_SLOTS = 3
""" 每条配方卡上最多各画几个原料图标 / 产物图标 """


class ManageController(object):

    TAB_CARDS = "cards"
    TAB_GROUP = "group"

    def __init__(self, editor):
        self.Editor = editor
        self.Screen = editor.Screen
        self.Selected = DEFAULT_GROUP  # type: str  # 选中的本地分组
        self.Server = None  # type: str or None  # 选中的服务器共享分组
        self.Moving = None  # type: str or None  # 正在跨分组移动的页面 Id
        self.Typed = {}  # type: dict  # (分组 Id, "name" / "desc") -> 输入框原文
        self.SubTab = self.TAB_CARDS
        self.SelectedPage = None  # type: str or None  # 卡片视图中当前展开看配方的页面 Id
        self.PageCardPage = 0  # 页面模板卡分页
        self.RecCardPage = 0  # 配方卡分页
        self.ShownPageIds = []
        self.ShownRecipeIds = []
        self.Seen = None
        self.Alive = True

        self.Root = self.__Writer(EditorPath.Manage)
        self.Title = self.__Writer(EditorPath.ManageTitle)
        self.TabCards = self.__Writer(EditorPath.ManageTabCards)
        self.TabGroup = self.__Writer(EditorPath.ManageTabGroup)
        self.NewTpl = self.__Writer(EditorPath.ManageNewTpl)
        self.CardsRoot = self.__Writer(EditorPath.ManageCards)
        self.GroupFormRoot = self.__Writer(EditorPath.ManageGroupForm)

        self.PagePrev = self.__Writer(EditorPath.ManagePagePrev)
        self.PageNext = self.__Writer(EditorPath.ManagePageNext)
        self.PagePager = self.__Writer(EditorPath.ManagePagePager)
        self.PageEmpty = self.__Writer(EditorPath.ManagePageEmpty)
        self.RecHead = self.__Writer(EditorPath.ManageRecHead)
        self.RecPrev = self.__Writer(EditorPath.ManageRecPrev)
        self.RecNext = self.__Writer(EditorPath.ManageRecNext)
        self.RecPager = self.__Writer(EditorPath.ManageRecPager)
        self.RecEmpty = self.__Writer(EditorPath.ManageRecEmpty)

        self.GroupForm = Form(self.Screen, self.OnGroupForm, root=EditorPath.ManageGroupForm,
                              counts=EditorConst.ManageFormPool, width=220)

        self.CardsW = 240
        self.CardsH = 180
        self.PageCards = []
        self.RecipeCards = []
        self.__BindControls()

    def __Writer(self, path):  # type: (str) -> ControlWriter or None
        ctrl = self.Screen.GetBaseUIControl(path)
        return ControlWriter(self.Screen, ctrl) if ctrl is not None else None

    def __BindTouch(self, path, op, idx=None):
        ctrl = self.Screen.GetBaseUIControl(path)
        if ctrl is None:
            return
        try:
            btn = ctrl.asButton()
            btn.AddTouchEventParams({"isSwallow": True, "mg_op": op, "mg_idx": idx})
            btn.SetButtonTouchUpCallback(self.__OnTouch)
        except Exception as e:  # noqa
            logger.warn("[MEI/manage] 按钮 {} 绑定失败: {}".format(path, error_text(e)))

    def __BindControls(self):
        self.__BindTouch(EditorPath.ManageTabCards, "sub_cards")
        self.__BindTouch(EditorPath.ManageTabGroup, "sub_group")
        self.__BindTouch(EditorPath.ManageNewTpl, "new_tpl")
        self.__BindTouch(EditorPath.ManagePagePrev, "p_prev")
        self.__BindTouch(EditorPath.ManagePageNext, "p_next")
        self.__BindTouch(EditorPath.ManageRecPrev, "r_prev")
        self.__BindTouch(EditorPath.ManageRecNext, "r_next")
        for idx in range(EditorConst.ManagePageCards):
            base = EditorPath.ManagePageCard.format(idx)
            self.PageCards.append(self.__Writer(base))
            self.__BindTouch(base + "/select", "p_sel", idx)
            self.__BindTouch(base + "/b_ui", "p_ui", idx)
            self.__BindTouch(base + "/b_rec", "p_rec", idx)
            self.__BindTouch(base + "/b_mov", "p_mov", idx)
        for idx in range(EditorConst.ManageRecipeCards):
            base = EditorPath.ManageRecipeCard.format(idx)
            self.RecipeCards.append(self.__Writer(base))
            self.__BindTouch(base + "/select", "r_edit", idx)
            self.__BindTouch(base + "/b_edit", "r_edit", idx)

    def InitGroup(self, group_id):
        if group_id and UserRecipeManager.Group(group_id) is not None:
            self.Selected = group_id
        ShareClient.RequestList()

    def Destroy(self):
        self.Alive = False
        UserRecipeManager.Flush()
        UserShareManager.Flush()

    # 兼容 manager/panels.py 所需的只读属性 / 方法
# ======================================================================================================================
    @staticmethod
    def UserRecipesEnabled():  # type: () -> bool
        from .settings import IsUserRecipesEnabled
        return IsUserRecipesEnabled()

    def Confirming(self, key):  # type: (str) -> bool
        return self.Editor.Confirming("mg:" + key)

    def Confirm(self, key):  # type: (str) -> bool
        return self.Editor.Confirm("mg:" + key)

    def Toast(self, content):
        self.Editor.Toast(content)

    @staticmethod
    def Revision():
        return UserRecipeManager.Revision(), UserShareManager.Revision(), ShareClient.Revision()

    # 布局与显示
# ======================================================================================================================
    def Show(self, visible):
        if self.Root is not None:
            self.Root.SetVisible("", bool(visible))

    def Place(self, pos, size):  # type: (tuple, tuple) -> None
        width, height = int(size[0]), int(size[1])
        if self.Root is not None:
            self.Root.SetPos(pos)
            self.Root.SetSize("", (width, height))
        body_h = max(60, height - 22)
        if self.CardsRoot is not None:
            self.CardsRoot.SetSize("", (width - 4, body_h))
        if self.GroupFormRoot is not None:
            self.GroupFormRoot.SetSize("", (width - 4, body_h))
        self.GroupForm.Height = body_h
        self.GroupForm.Width = max(120, width - 8)
        self.__LayoutCardGrid(width - 4, body_h)

    def __LayoutCardGrid(self, width, height, shown_pages=None):
        """ 按右栏可用宽排布全宽结构化页面摘要卡，并把配方区紧接在已显示卡下方 """
        self.CardsW = max(120, int(width))
        self.CardsH = max(60, int(height))
        gap = 4
        row_w = max(120, self.CardsW - gap * 2)
        for idx, card in enumerate(self.PageCards):
            if card is None:
                continue
            card.SetPos((gap, 14 + idx * (PAGE_CARD_H + 3)))
            card.SetSize("", (row_w, PAGE_CARD_H))
        slots = max(1, int(shown_pages)) if shown_pages is not None else max(1, len(self.ShownPageIds) or 1)
        rec_top = 14 + slots * (PAGE_CARD_H + 3) + 4
        if self.RecHead is not None:
            self.RecHead.SetPos((gap, rec_top))
        if self.RecPrev is not None:
            self.RecPrev.SetPos((-42, rec_top - 1))
        if self.RecPager is not None:
            self.RecPager.SetPos((-20, rec_top + 1))
        if self.RecNext is not None:
            self.RecNext.SetPos((-4, rec_top - 1))
        if self.RecEmpty is not None:
            self.RecEmpty.SetPos((gap + 2, rec_top + 16))
        for idx, card in enumerate(self.RecipeCards):
            if card is None:
                continue
            y = rec_top + 15 + idx * 27
            card.SetPos((gap, y))
            card.SetSize("", (row_w, 25))
            card.SetVisible("", y + 25 <= self.CardsH)

    def Poll(self):
        if self.Server is not None or self.SubTab == self.TAB_GROUP:
            self.GroupForm.Poll()
        if self.Revision() != self.Seen:
            self.Editor.Refresh()

    def TextSnapshot(self):  # type: () -> tuple
        if self.Server is not None or self.SubTab == self.TAB_GROUP:
            return self.GroupForm.TextSnapshot()
        return ()

    def LeftRows(self):  # type: () -> list
        return mgr_panels.left_rows(self)

    def Refresh(self):
        self.Seen = self.Revision()
        if UserRecipeManager.Group(self.Selected) is None:
            self.Selected = DEFAULT_GROUP
        if self.Server is not None and ShareClient.Server(self.Server) is None and UserShareManager.Sub(self.Server) is None:
            self.Server = None
        if self.Moving and UserRecipeManager.Page(self.Moving) is None:
            self.Moving = None

        is_server = self.Server is not None
        show_cards = (not is_server) and (self.SubTab == self.TAB_CARDS)
        if self.TabCards is not None:
            self.TabCards.SetVisible("", not is_server)
            self.TabCards.SetText(EditorPath.ButtonLabel, EditorText.ManageCardsTab)
            self.TabCards.SetVisible("/on", show_cards)
        if self.TabGroup is not None:
            self.TabGroup.SetVisible("", not is_server)
            self.TabGroup.SetText(EditorPath.ButtonLabel, EditorText.ManageGroupTab)
            self.TabGroup.SetVisible("/on", not show_cards)
        if self.NewTpl is not None:
            self.NewTpl.SetVisible("", not is_server)
            self.NewTpl.SetText(EditorPath.ButtonLabel, EditorText.ManageNewTpl)
            self.NewTpl.SetVisible("/on", False)
            self.NewTpl.SetVisible(EditorPath.ButtonMask, not self.UserRecipesEnabled())

        if is_server:
            info = ShareClient.Server(self.Server) or UserShareManager.Sub(self.Server) or {}
            title = mgr_panels.text(info.get("name")) or ManagerText.Unnamed
        else:
            group = UserRecipeManager.Group(self.Selected)
            pages, recipes = UserRecipeManager.GroupCounts(self.Selected)
            title = u"{} · {}".format(mgr_panels.group_name(group) if group else u"", ManagerText.Counts.format(pages, recipes))
        if self.Title is not None:
            self.Title.SetText("", fit(title, 136))

        if self.CardsRoot is not None:
            self.CardsRoot.SetVisible("", show_cards)
        if self.GroupFormRoot is not None:
            self.GroupFormRoot.SetVisible("", not show_cards)

        if show_cards:
            self.__RefreshCards()
        else:
            self.GroupForm.Show(mgr_panels.right_rows(self, include_pages=is_server))

    def __RefreshCards(self):
        pages = UserRecipeManager.GroupPages(self.Selected)
        page_ids = [p["id"] for p in pages]
        if self.SelectedPage not in page_ids:
            self.SelectedPage = page_ids[0] if page_ids else None
            self.RecCardPage = 0

        counts = {}
        for rec in UserRecipeManager.Recipes():
            counts[rec["page"]] = counts.get(rec["page"], 0) + 1

        per = EditorConst.ManagePageCards
        total_p = max(1, (len(pages) + per - 1) // per)
        self.PageCardPage = max(0, min(self.PageCardPage, total_p - 1))
        chunk = pages[self.PageCardPage * per:(self.PageCardPage + 1) * per]
        self.ShownPageIds = [p["id"] for p in chunk]

        has_p_pager = total_p > 1
        if self.PagePager is not None:
            self.PagePager.SetVisible("", has_p_pager)
            if has_p_pager:
                self.PagePager.SetText("", u"{}/{}".format(self.PageCardPage + 1, total_p))
        if self.PagePrev is not None:
            self.PagePrev.SetVisible("", has_p_pager)
            self.PagePrev.SetVisible(EditorPath.ButtonMask, self.PageCardPage <= 0)
        if self.PageNext is not None:
            self.PageNext.SetVisible("", has_p_pager)
            self.PageNext.SetVisible(EditorPath.ButtonMask, self.PageCardPage >= total_p - 1)
        if self.PageEmpty is not None:
            self.PageEmpty.SetText("", ManagerText.Empty if self.UserRecipesEnabled() else ManagerText.Off)
            self.PageEmpty.SetVisible("", not pages)

        can_edit = self.UserRecipesEnabled()
        self.__LayoutCardGrid(self.CardsW, self.CardsH, shown_pages=len(chunk) if chunk else 1)
        text_w = max(60, self.CardsW - 160)
        for idx, card in enumerate(self.PageCards):
            if card is None:
                continue
            if idx >= len(chunk):
                card.SetVisible("", False)
                continue
            pg = chunk[idx]
            pid = pg["id"]
            card.SetVisible("", True)
            card.SetVisible("/on", pid == self.SelectedPage)
            icon_data = page_icon(pg)
            icon_item = BookmarkResolver.ResolveItem(icon_data) if icon_data else None
            shown_item = card.SetItem("/item", icon_item)
            card.SetVisible("/item", shown_item)
            card.SetVisible("/fallback", not shown_item)
            card.SetText("/name", fit(mgr_panels.page_name(pg), text_w))
            spec = summary.spec_text(pg.get("blocks"), counts.get(pid, 0), len(pg.get("vars") or ()), holds=self.Editor.Holds)
            card.SetText("/spec", fit(spec, text_w))
            card.SetText("/b_ui" + EditorPath.ButtonLabel, EditorText.ManageEditUi)
            card.SetVisible("/b_ui" + EditorPath.ButtonMask, not can_edit)
            card.SetText("/b_rec" + EditorPath.ButtonLabel, EditorText.ManageAddRecipe)
            card.SetVisible("/b_rec" + EditorPath.ButtonMask, not can_edit)
            card.SetVisible("/b_rec/on", False)
            card.SetText("/b_mov" + EditorPath.ButtonLabel, EditorText.ManageMove)
            card.SetVisible("/b_mov/on", self.Moving == pid)
            rlist = UserRecipeManager.Recipes(pid)
            ins, outs = summary.sample_flow(rlist, BookmarkResolver.ResolveItem)
            has_flow = summary.paint_flow(card, ins, outs, show_label=True)
            card.SetVisible("/ex_empty", not has_flow)
            if not has_flow:
                card.SetText("/ex_empty", EditorText.SummaryNoSample)

        cur_page = UserRecipeManager.Page(self.SelectedPage) if self.SelectedPage else None
        self.__RefreshRecipeCards(cur_page, can_edit)

    def __RefreshRecipeCards(self, page, can_edit):
        if page is None:
            self.ShownRecipeIds = []
            if self.RecHead is not None:
                self.RecHead.SetVisible("", False)
            if self.RecPager is not None:
                self.RecPager.SetVisible("", False)
            if self.RecPrev is not None:
                self.RecPrev.SetVisible("", False)
            if self.RecNext is not None:
                self.RecNext.SetVisible("", False)
            if self.RecEmpty is not None:
                self.RecEmpty.SetVisible("", False)
            for card in self.RecipeCards:
                if card is not None:
                    card.SetVisible("", False)
            return

        rlist = UserRecipeManager.Recipes(page["id"])
        per = EditorConst.ManageRecipeCards
        total_p = max(1, (len(rlist) + per - 1) // per)
        self.RecCardPage = max(0, min(self.RecCardPage, total_p - 1))
        chunk = rlist[self.RecCardPage * per:(self.RecCardPage + 1) * per]
        self.ShownRecipeIds = [r["id"] for r in chunk]

        has_r_pager = total_p > 1
        if self.RecHead is not None:
            self.RecHead.SetVisible("", True)
            self.RecHead.SetText("", fit(EditorText.ManageRecipesTitle.format(mgr_panels.page_name(page), len(rlist)), 180))
        if self.RecPager is not None:
            self.RecPager.SetVisible("", has_r_pager)
            if has_r_pager:
                self.RecPager.SetText("", u"{}/{}".format(self.RecCardPage + 1, total_p))
        if self.RecPrev is not None:
            self.RecPrev.SetVisible("", has_r_pager)
            self.RecPrev.SetVisible(EditorPath.ButtonMask, self.RecCardPage <= 0)
        if self.RecNext is not None:
            self.RecNext.SetVisible("", has_r_pager)
            self.RecNext.SetVisible(EditorPath.ButtonMask, self.RecCardPage >= total_p - 1)
        if self.RecEmpty is not None:
            self.RecEmpty.SetText("", EditorText.ManageNoRecipes)
            self.RecEmpty.SetVisible("", not rlist)

        first_text = None
        for blk in page.get("blocks") or ():
            if isinstance(blk, dict) and blk.get("t") == "mei:text" and blk.get("v"):
                first_text = blk.get("v")
                break

        row_w = max(120, self.CardsW - 8)
        for idx, card in enumerate(self.RecipeCards):
            if card is None:
                continue
            if idx >= len(chunk):
                card.SetVisible("", False)
                continue
            rec = chunk[idx]
            global_idx = self.RecCardPage * per + idx + 1
            card.SetVisible("", True)
            card.SetText("/idx", u"#{}".format(global_idx))
            ins = [BookmarkResolver.ResolveItem(c) for c in (rec.get("in") or ()) if c]
            ins = [it for it in ins if it is not None][:RECIPE_SLOTS]
            outs = [BookmarkResolver.ResolveItem(c) for c in (rec.get("out") or ()) if c]
            outs = [it for it in outs if it is not None][:RECIPE_SLOTS]
            cx = 20
            for s in range(RECIPE_SLOTS):
                it = ins[s] if s < len(ins) else None
                shown = card.SetItem("/in{}".format(s), it)
                card.SetVisible("/in{}".format(s), shown)
                if shown:
                    card.SetPos((cx, 5), "/in{}".format(s))
                    cx += 15
            card.SetVisible("/arrow", bool(ins or outs))
            if ins or outs:
                card.SetPos((cx + 2, 8), "/arrow")
                cx += 12
            for s in range(RECIPE_SLOTS):
                it = outs[s] if s < len(outs) else None
                shown = card.SetItem("/out{}".format(s), it)
                card.SetVisible("/out{}".format(s), shown)
                if shown:
                    card.SetPos((cx, 5), "/out{}".format(s))
                    cx += 15
            desc = u""
            if first_text:
                desc = interpolate_text(first_text, page.get("vars"), rec.get("vars"), raw=False)
            if not desc:
                desc = to_unicode(rec.get("note") or u"")
            hidden_cnt = len(rec.get("hidden") or ())
            if hidden_cnt:
                badge = EditorText.ManageHiddenBadge.format(hidden_cnt)
                desc = u"{} · {}".format(badge, desc) if desc else badge
            desc_x = cx + 6
            desc_w = max(24, row_w - desc_x - 42)
            card.SetPos((desc_x, 7), "/desc")
            card.SetText("/desc", fit(desc, desc_w))
            card.SetText("/b_edit" + EditorPath.ButtonLabel, EditorText.ManageEditBtn)
            card.SetVisible("/b_edit" + EditorPath.ButtonMask, not can_edit)

    # 交互处理
# ======================================================================================================================
    def __OnTouch(self, args):
        params = args.get("AddTouchEventParams") or {}
        op = params.get("mg_op")
        idx = params.get("mg_idx")
        try:
            self.__HandleTouch(op, idx)
        except Exception as e:  # noqa
            logger.error("[MEI/manage] 操作 {} 出错: {}".format(op, error_text(e)))

    def __HandleTouch(self, op, idx):
        if op == "sub_cards":
            self.SubTab = self.TAB_CARDS
            self.Editor.Refresh()
        elif op == "sub_group":
            self.SubTab = self.TAB_GROUP
            self.GroupForm.Page = 0
            self.Editor.Refresh()
        elif op == "new_tpl":
            if not self.UserRecipesEnabled():
                self.Toast(ManagerText.NeedEnable)
                return
            self.Editor.Group = self.Selected
            self.Editor.OpenPresetPicker()
        elif op == "p_prev":
            if self.PageCardPage > 0:
                self.PageCardPage -= 1
                self.Editor.Refresh()
        elif op == "p_next":
            self.PageCardPage += 1
            self.Editor.Refresh()
        elif op == "r_prev":
            if self.RecCardPage > 0:
                self.RecCardPage -= 1
                self.Editor.Refresh()
        elif op == "r_next":
            self.RecCardPage += 1
            self.Editor.Refresh()
        elif isinstance(idx, int) and op in ("p_sel", "p_ui", "p_rec", "p_mov") and 0 <= idx < len(self.ShownPageIds):
            pid = self.ShownPageIds[idx]
            if op == "p_sel":
                if self.SelectedPage != pid:
                    self.SelectedPage = pid
                    self.RecCardPage = 0
                    self.Editor.Refresh()
            elif op == "p_mov":
                self.Moving = None if self.Moving == pid else pid
                if self.Moving:
                    pg = UserRecipeManager.Page(pid)
                    if pg is not None:
                        self.Toast(ManagerText.MoveHint.format(mgr_panels.page_name(pg)))
                self.Editor.Refresh()
            elif op == "p_ui":
                self.__OpenPageInEditor(pid)
            elif op == "p_rec":
                self.__OpenNewRecipeInEditor(pid)
        elif isinstance(idx, int) and op == "r_edit" and 0 <= idx < len(self.ShownRecipeIds):
            self.__OpenRecipeInEditor(self.ShownRecipeIds[idx])

    def __OpenPageInEditor(self, page_id):
        if not self.UserRecipesEnabled():
            self.Toast(ManagerText.NeedEnable)
            return
        self.Editor.Group = self.Selected
        self.Editor.JumpToPage(page_id)

    def __OpenNewRecipeInEditor(self, page_id):
        if not self.UserRecipesEnabled():
            self.Toast(ManagerText.NeedEnable)
            return
        self.Editor.Group = self.Selected
        self.Editor.JumpToNewRecipe(page_id)

    def __OpenRecipeInEditor(self, recipe_id):
        if not self.UserRecipesEnabled():
            self.Toast(ManagerText.NeedEnable)
            return
        self.Editor.Group = self.Selected
        self.Editor.JumpToRecipe(recipe_id)

    # 左栏与分组设置表单（复用 manager/panels.py 动作约定）
# ======================================================================================================================
    def OnLeft(self, key, op, _value):
        if key == "__pager":
            self.Editor.Refresh()
        elif key.startswith(mgr_panels.GROUP) and op == "pick":
            self.PickGroup(key[len(mgr_panels.GROUP):])
        elif key.startswith(mgr_panels.SERVER) and op == "pick":
            self.PickServer(key[len(mgr_panels.SERVER):])
        elif key == "servers" and op == "refresh":
            ShareClient.RequestList()
        elif key == "local" and op == "new":
            self.NewGroup()
        elif key == "local" and op == "import":
            self.ImportClipboard()

    def OnGroupForm(self, key, op, value):
        if key == "__pager":
            self.Editor.Refresh()
        elif key in ("name", "desc") and op == "text":
            self.Typed[(self.Selected, key)] = value
            UserRecipeManager.UpdateGroup(self.Selected, **{key: value})
        elif key == "flags" and op in ("enabled", "shared"):
            group = UserRecipeManager.Group(self.Selected)
            if group is not None:
                UserRecipeManager.UpdateGroup(self.Selected, **{op: not group[op]})
        elif key in ("sub", "op", "remote"):
            self.OnServerAction(op)
        elif key.startswith(mgr_panels.PAGE):
            pid = key[len(mgr_panels.PAGE):]
            if op == "move":
                self.Moving = None if self.Moving == pid else pid
                self.Editor.Refresh()
            elif op == "edit":
                self.__OpenPageInEditor(pid)
        elif key == "group":
            self.OnGroupAction(op)

    def PickGroup(self, group_id):
        if self.Moving:
            page = UserRecipeManager.Page(self.Moving)
            group = UserRecipeManager.Group(group_id)
            self.Moving = None
            if page is not None and group is not None and UserRecipeManager.MovePage(page["id"], group_id):
                self.Toast(ManagerText.Moved.format(mgr_panels.page_name(page), mgr_panels.group_name(group)))
            self.Editor.Refresh()
            return
        if group_id != self.Selected or self.Server is not None:
            self.Selected = group_id
            self.Server = None
            self.PageCardPage = 0
            self.RecCardPage = 0
            self.SelectedPage = None
            self.GroupForm.Page = 0
        self.Editor.Refresh()

    def PickServer(self, key):
        self.Moving = None
        if key != self.Server:
            self.Server = key
            self.GroupForm.Page = 0
        self.Editor.Refresh()

    def NewGroup(self):
        count = len(UserRecipeManager.Groups())
        group_id, error = UserRecipeManager.CreateGroup(ManagerText.NewName.format(count))
        if error:
            self.Toast(ManagerText.Errors.get(error, ManagerText.Errors["broken"]))
            return
        self.Selected = group_id
        self.Server = None
        self.PageCardPage = 0
        self.GroupForm.Page = 0
        self.Toast(ManagerText.Created)
        self.Editor.Refresh()

    def ImportClipboard(self):
        content = get_clipboard()
        if content is None:
            self.Toast(ManagerText.ClipboardFail)
            return
        pack, error = decode_pack(content)
        if error is None:
            group_id, error = UserRecipeManager.ImportGroup(pack)
        if error:
            self.Toast(ManagerText.Errors.get(error, ManagerText.Errors["broken"]))
            return
        pages, recipes = UserRecipeManager.GroupCounts(group_id)
        self.Selected = group_id
        self.Server = None
        self.PageCardPage = 0
        self.GroupForm.Page = 0
        self.Toast(ManagerText.Imported.format(mgr_panels.group_name(UserRecipeManager.Group(group_id)), pages, recipes))
        self.Editor.Refresh()

    def OnGroupAction(self, op):
        group = UserRecipeManager.Group(self.Selected)
        if group is None:
            return
        if op == "export":
            pack = UserRecipeManager.ExportGroup(group["id"])
            if pack is None:
                return
            pack["name"] = mgr_panels.group_name(group)
            content = encode_pack(pack)
            if set_clipboard(content):
                self.Toast(ManagerText.Exported.format(len(content)))
            else:
                self.Toast(ManagerText.ClipboardFail)
        elif op == "disband" and self.Confirm("disband"):
            moved = UserRecipeManager.DisbandGroup(group["id"])
            if moved >= 0:
                self.Selected = DEFAULT_GROUP
                self.Toast(ManagerText.Disbanded.format(moved))
            self.Editor.Refresh()
        elif op == "delete" and self.Confirm("delete"):
            result = UserRecipeManager.DeleteGroup(group["id"])
            if result is not None:
                self.Selected = DEFAULT_GROUP
                self.Toast(ManagerText.Deleted.format(*result))
            self.Editor.Refresh()

    def OnServerAction(self, op):
        key = self.Server
        if key is None:
            return
        name = mgr_panels.text((ShareClient.Server(key) or UserShareManager.Sub(key) or {}).get("name")) or ManagerText.Unnamed
        sub = UserShareManager.Sub(key)
        if op == "subscribe":
            if sub is not None and sub["subscribed"]:
                ShareClient.Unsubscribe(key)
                self.Toast(ManagerText.UnsubscribedToast)
            else:
                ShareClient.Subscribe(key, on_done=self.__Done(ManagerText.SubscribedToast.format(name)))
        elif op == "enabled" and sub is not None:
            ShareClient.SetSubEnabled(key, not sub["enabled"])
        elif op in ("unify", "ununify"):
            server = ShareClient.Server(key)
            if server is not None:
                on = op == "unify" and not server["unified"]
                ShareClient.SetUnified(key, on, on_done=self.__Done(ManagerText.UnifiedToast if on else ManagerText.UnunifiedToast))
        elif op == "copy":
            group_id, error = ShareClient.CopyToLocal(key)
            if error:
                self.Toast(ManagerText.Errors.get(error, ManagerText.ShareErrors.get(error, ManagerText.Errors["broken"])))
                return
            self.Server = None
            self.Selected = group_id
            self.GroupForm.Page = 0
            self.Toast(ManagerText.Copied.format(name))
        elif op == "delete" and self.Confirm("remote"):
            ShareClient.DeleteRemote(key, on_done=self.__Done(ManagerText.RemoteDeleted))
        self.Editor.Refresh()

    def __Done(self, success):
        def done(ok, error):
            if not self.Alive:
                return
            self.Toast(success if ok else ManagerText.ShareErrors.get(error, mgr_panels.text(error)))
        return done
