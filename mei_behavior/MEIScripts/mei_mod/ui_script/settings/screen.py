# coding=utf-8
# ----------------------------------------------------------------------
#  screen.py is part of MoreEnoughItems.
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
MEI 独立设置中心（PushScreen 开的，mei_settings.json 的 mei_settings.settings_screen）：
- 6 大类左栏页签（布局设置 / 信息显示 / 悬浮与挂载 / 自定义配方 / 按键绑定 / 关于），铺满可用屏幕且无全屏黑遮罩；
- 右栏复用原生 common.scrolling_panel（2px 扁平滑条 mei_common.flat_scroll_box/track）与定高内容面板（零 100%c 嵌套），
  内含轻量复用行池（r0..r15 通用行 + k0..k27 快捷键行 + about_body 许可证正文），零 common.toggle / 零 common.slider；
- MEI_NO_HOTKEYS = True：普通快捷键在设置页不触发，但按键绑定录键（hotkeys.CAPTURE.Active()）优先放行。
"""
import mod.client.extraClientApi as clientApi
from mod_log import logger

from MEIScripts.constants import mod_info
from MEIScripts.constants.ui import FilterConst, SettingsConst, SettingsPath
from MEIScripts.mei_mod.state import SettingsManager
from MEIScripts.mei_mod.ui_script.mei_ui.blocks.writer import ControlWriter, flush, forget_screen
from MEIScripts.mei_mod.ui_script.mei_ui.core.screen import PlainScreen
from MEIScripts.mei_mod.ui_script.mei_ui.menu.layout import text_width
from MEIScripts.utils.lang import localize
from MEIScripts.utils.text import error_text, native_str, to_unicode

from . import layout as settings_layout
from . import names

ViewBinder = clientApi.GetViewBinderCls()
ViewRequest = clientApi.GetViewViewRequestCls()

TOP = SettingsConst.TopHeight + SettingsConst.Pad * 2 - 2
KEY_POLL_FRAMES = 3

COLOR_BTN = (0.90, 0.91, 0.94)
COLOR_ON = (0.76, 0.96, 0.78)
COLOR_OFF = (0.58, 0.60, 0.66)
COLOR_DANGER = (0.95, 0.55, 0.51)
COLOR_CAPTURE = (1.0, 0.88, 0.42)


def _fit(text, max_w):  # type: (any, int) -> unicode
    text = to_unicode(text)
    max_w = max(16, int(max_w))
    if text_width(text) <= max_w:
        return text
    while text and text_width(text + u"…") > max_w:
        text = text[:-1]
    return text + u"…"


class SettingsScreen(PlainScreen):

    CLOSE_NAME = SettingsConst.CloseName
    LABEL = "MEI 设置中心"
    MEI_NO_HOTKEYS = True

    def __init__(self, namespace, name, param):
        PlainScreen.__init__(self, namespace, name, param)
        self.Request = dict(param or {})
        initial_tab = self.Request.get("tab")
        if initial_tab == "general":
            initial_tab = "layout"
        self.ActiveTab = initial_tab if initial_tab in SettingsConst.Tabs else SettingsConst.Tabs[0]
        self.ContentPath = None  # type: str or None
        self.ContentWriter = None  # type: ControlWriter or None
        self.ScrollWriter = None  # type: ControlWriter or None
        self.AboutBody = None  # type: ControlWriter or None
        self.Rows = []  # type: list  # r0..r15
        self.KeyRows = []  # type: list  # k0..k27
        self.BoundRows = {}  # type: dict  # pool idx -> SettingRow
        self.BoundKeyRows = {}  # type: dict  # key pool idx -> SettingRow
        self.TabOns = {}  # type: dict  # tab -> ControlWriter
        self.ViewportH = 200
        self.RowW = 280
        self.LayoutKey = None
        self.Frame = 0

    def OnBuilt(self):
        self.Bindings.Bind(self.__OnTopClose, ViewBinder.BF_ButtonClickUp, SettingsConst.TopClose)
        self.Bindings.Bind(self.__OnQuickRecipes, ViewBinder.BF_ButtonClickUp, SettingsConst.QuickRecipes)
        for tab in SettingsConst.Tabs:
            self.__BindTab(tab)
            on_ctrl = self.GetBaseUIControl(SettingsPath.TabButton.format(tab) + SettingsPath.TabOn)
            if on_ctrl is not None:
                self.TabOns[tab] = ControlWriter(self, on_ctrl)
        scroll_ctrl = self.GetBaseUIControl(SettingsPath.Scroll)
        if scroll_ctrl is not None:
            self.ScrollWriter = ControlWriter(self, scroll_ctrl)
        self.__EnsurePool()
        self.Layout(force=True)

    def OnFrame(self):
        self.Frame += 1
        if self.ContentPath is None:
            if self.__EnsurePool():
                self.Render()
            return
        if self.Frame % SettingsConst.LayoutFrames == 1:
            self.Layout()
        if self.ActiveTab == "keys" and self.Frame % KEY_POLL_FRAMES == 0:
            self.__RefreshKeyLabels()
            flush()

    def OnTearDown(self):
        from MEIScripts.mei_mod.ui_script.mei_ui.hotkeys import manager as hotkeys
        hotkeys.CancelCapture()
        SettingsManager.Flush()
        forget_screen(self)

    # 初始化与原生 scrolling_panel 内容层定位
# ======================================================================================================================
    def __BindTab(self, tab):
        def clicked(_args=None):
            self.SetTab(tab)
            return ViewRequest.Refresh

        self.Bindings.Bind(clicked, ViewBinder.BF_ButtonClickUp, names.tab_button(tab))

    def __FindContentPath(self):  # type: () -> str or None
        """ 按 FilterConst.ScrollContents 兼容 PC / 触屏四种结构找 scrolling_content """
        for sub in FilterConst.ScrollContents:
            path = SettingsPath.Scroll + sub
            if self.GetBaseUIControl(path) is not None:
                return path
        return None

    def __EnsurePool(self):  # type: () -> bool
        if self.ContentPath is not None:
            return True
        path = self.__FindContentPath()
        if path is None:
            return False
        self.ContentPath = path
        self.ContentWriter = self.__Writer(path)
        self.AboutBody = self.__Writer(path + SettingsPath.AboutBodySub)
        self.Rows = []
        for idx in range(SettingsConst.RowPool):
            writer = self.__Writer(path + SettingsPath.RowSub.format(idx))
            self.Rows.append(writer)
            if writer is not None:
                self.__BindRowButtons(writer, idx, is_key=False)
        self.KeyRows = []
        for idx in range(SettingsConst.KeyPool):
            writer = self.__Writer(path + SettingsPath.KeyRowSub.format(idx))
            self.KeyRows.append(writer)
            if writer is not None:
                self.__BindRowButtons(writer, idx, is_key=True)
        return True

    def __Writer(self, path):  # type: (str) -> ControlWriter or None
        ctrl = self.GetBaseUIControl(path)
        return ControlWriter(self, ctrl) if ctrl is not None else None

    def __BindRowButtons(self, writer, idx, is_key):
        pairs = (
            (("/key_btn", "key"), ("/key_reset", "key_reset"))
            if is_key else
            (("/toggle", "toggle"), ("/s_prev", "prev"), ("/s_bar/hit", "bar"),
             ("/s_next", "next"), ("/action", "action"))
        )
        for sub, part in pairs:
            ctrl = writer.Part(sub, None)
            if ctrl is None:
                continue
            try:
                btn = ctrl.asButton()
                btn.AddTouchEventParams({"isSwallow": True, "row": idx, "part": part, "is_key": is_key})
                btn.SetButtonTouchUpCallback(self.__OnRowClick)
            except Exception as e:  # noqa
                logger.warn("[MEI/settings] 行 {} 的 {} 绑定失败: {}".format(idx, part, error_text(e)))

    def __OnTopClose(self, _args=None):
        self.RequestClose()
        return ViewRequest.Refresh

    def __OnQuickRecipes(self, _args=None):
        from MEIScripts.mei_mod.ui_script.mei_ui.editor.settings import OpenFromSettings
        OpenFromSettings()
        return ViewRequest.Refresh

    # 状态切换与交互
# ======================================================================================================================
    def SetTab(self, tab):  # type: (str) -> None
        if tab == "general":
            tab = "layout"
        if tab not in SettingsConst.Tabs or tab == self.ActiveTab:
            return
        from MEIScripts.mei_mod.ui_script.mei_ui.hotkeys import manager as hotkeys
        hotkeys.CancelCapture()
        self.ActiveTab = tab
        self.__ResetScrollTop()
        self.Render()

    def __ResetScrollTop(self):
        ctrl = self.GetBaseUIControl(SettingsPath.Scroll)
        if ctrl is None:
            return
        try:
            scroll_view = ctrl.asScrollView()
            if scroll_view is not None and hasattr(scroll_view, "SetScrollViewPercentValue"):
                scroll_view.SetScrollViewPercentValue(0)
        except Exception:  # noqa
            pass

    def __OnRowClick(self, args):
        params = (args or {}).get("AddTouchEventParams") or {}
        idx = params.get("row")
        part = params.get("part")
        is_key = bool(params.get("is_key"))
        row = (self.BoundKeyRows if is_key else self.BoundRows).get(idx)
        if row is None or not row.Enabled:
            return
        spec = SettingsManager.GetSpec(row.Key) if row.Key else None
        if part == "toggle" and spec is not None:
            SettingsManager.Set(row.Key, not bool(SettingsManager.Get(row.Key)))
            self.Render()
            return
        if part in ("prev", "next") and spec is not None:
            pos = int(spec.ToPosition(SettingsManager.Get(row.Key)))
            nxt = max(0, min(int(spec.Steps), pos + (-1 if part == "prev" else 1)))
            if nxt != pos:
                SettingsManager.Set(row.Key, spec.FromPosition(nxt))
                self.Render()
            return
        if part == "bar" and spec is not None:
            self.__ClickBar(idx, spec, args or {})
            return
        if part == "action" and row.Key:
            SettingsManager.Run(row.Key)
            self.Render()
            return
        if part == "key" and row.Key:
            from MEIScripts.mei_mod.ui_script.mei_ui.hotkeys import manager as hotkeys
            hotkeys.ToggleCapture(row.Key)
            self.Render()
            return
        if part == "key_reset" and row.Key:
            from MEIScripts.mei_mod.ui_script.mei_ui.hotkeys import manager as hotkeys
            hotkeys.CancelCapture()
            SettingsManager.Reset(row.Key)
            self.Render()

    def __ClickBar(self, idx, spec, args):
        writer = self.Rows[idx] if idx < len(self.Rows) else None
        bar = writer.Part("/s_bar", None) if writer is not None else None
        tx = args.get("TouchPosX")
        if bar is None or tx is None:
            return
        try:
            gx = float(bar.GetGlobalPosition()[0])
            bw = float(bar.GetSize()[0])
        except Exception:  # noqa
            return
        if bw <= 1.0 or spec.Steps <= 0:
            return
        ratio = max(0.0, min(1.0, (float(tx) - gx) / bw))
        pos = int(round(ratio * float(spec.Steps)))
        SettingsManager.Set(spec.Key, spec.FromPosition(pos))
        self.Render()

    # 排版与绘制
# ======================================================================================================================
    def Layout(self, force=False):
        """ 窗口尺寸对齐编辑器铺满可用区域，屏幕偏小时按可用范围收缩 """
        root = self.GetBaseUIControl(SettingsPath.Root)
        if root is None:
            return
        try:
            width, height = (int(v) for v in root.GetSize())
        except Exception as e:  # noqa
            logger.warn("[MEI/settings] 读取设置窗口尺寸失败: {}".format(error_text(e)))
            return
        window_w = max(240, width - 8)
        window_h = max(140, height - 8)
        key = (window_w, window_h)
        if key == self.LayoutKey and not force:
            return
        self.LayoutKey = key
        window = self.GetBaseUIControl(SettingsPath.Window)
        if window is not None:
            window.SetFullSize("x", {"absoluteValue": window_w})
            window.SetFullSize("y", {"absoluteValue": window_h})
        body_h = max(80, window_h - TOP - SettingsConst.Pad)
        right_w = max(140, window_w - SettingsConst.LeftWidth - SettingsConst.Pad * 2)
        left = self.GetBaseUIControl(SettingsPath.Left)
        if left is not None:
            left.SetFullSize("y", {"absoluteValue": body_h})
        right = self.GetBaseUIControl(SettingsPath.Right)
        if right is not None:
            right.SetFullSize("x", {"absoluteValue": right_w})
            right.SetFullSize("y", {"absoluteValue": body_h})
        self.ViewportH = max(60, body_h - 4)
        self.RowW = max(120, right_w - 16)
        if self.ScrollWriter is not None:
            self.ScrollWriter.SetSize("", (right_w - 4, self.ViewportH))
        self.Render()

    def Render(self):
        """ 按当前页签把全部行差量写入原生 scrolling_content 并更新总高度，统一 flush 一次 """
        for tab, writer in self.TabOns.items():
            writer.SetVisible("", tab == self.ActiveTab)
        if not self.__EnsurePool():
            flush()
            return
        all_rows = settings_layout.build_tab_rows(
            self.ActiveTab, self.Text, self.AboutText(),
            self.EditorInfo(), self.EditorEnabled(), SettingsManager.IsDegraded(),
            content_w=self.RowW,
        )
        placed, total_h = settings_layout.place_rows(all_rows)
        if self.ContentWriter is not None:
            self.ContentWriter.SetSize("", (self.RowW + 8, max(self.ViewportH, total_h)))

        self.BoundRows = {}
        self.BoundKeyRows = {}
        r_idx, k_idx = 0, 0
        about_shown = False

        for entry_idx, (y, row) in enumerate(placed):
            if row.Kind == settings_layout.KEYBIND:
                if k_idx < len(self.KeyRows) and self.KeyRows[k_idx] is not None:
                    self.BoundKeyRows[k_idx] = row
                    self.__DrawKeyRow(self.KeyRows[k_idx], row, y)
                    k_idx += 1
            elif row.Kind == settings_layout.LICENSE:
                if self.AboutBody is not None:
                    self.AboutBody.SetPos((8, y))
                    self.AboutBody.SetSize("", (max(100, self.RowW - 12), row.Height))
                    self.AboutBody.SetText("", row.Title, row.Color or settings_layout.COLOR_MUTE)
                    self.AboutBody.SetVisible("", True)
                    about_shown = True
            else:
                if r_idx < len(self.Rows) and self.Rows[r_idx] is not None:
                    self.BoundRows[r_idx] = row
                    self.__DrawRow(self.Rows[r_idx], row, y, is_first=(entry_idx == 0))
                    r_idx += 1

        for idx in range(r_idx, len(self.Rows)):
            if self.Rows[idx] is not None:
                self.Rows[idx].SetVisible("", False)
        for idx in range(k_idx, len(self.KeyRows)):
            if self.KeyRows[idx] is not None:
                self.KeyRows[idx].SetVisible("", False)
        if self.AboutBody is not None and not about_shown:
            self.AboutBody.SetVisible("", False)
        flush()

    def __DrawRow(self, writer, row, y, is_first):
        kind = row.Kind
        writer.SetPos((4, y))
        writer.SetSize("", (self.RowW, row.Height))
        writer.SetVisible("", True)

        is_group = kind == settings_layout.GROUP
        is_text = kind == settings_layout.TEXT
        is_toggle = kind == settings_layout.TOGGLE
        is_slider = kind == settings_layout.SLIDER
        is_action = kind == settings_layout.ACTION

        writer.SetVisible("/bg", is_toggle or is_slider)
        writer.SetVisible("/line", is_group and not is_first)
        writer.SetVisible("/title", not is_action)
        writer.SetVisible("/toggle", is_toggle)
        writer.SetVisible("/s_prev", is_slider)
        writer.SetVisible("/s_bar", is_slider)
        writer.SetVisible("/s_next", is_slider)
        writer.SetVisible("/action", is_action)

        has_hint = bool(row.Hint) and (is_toggle or is_slider)
        writer.SetVisible("/hint", has_hint)
        if has_hint:
            writer.SetPos((5, 27 if is_slider else 16), "/hint")
            writer.SetText("/hint", row.Hint, settings_layout.COLOR_MUTE)

        if is_group:
            writer.SetPos((3, 4), "/title")
            writer.SetText("/title", _fit(row.Title, self.RowW - 6), row.Color or settings_layout.COLOR_GROUP)
            return
        if is_text:
            writer.SetPos((5, 1), "/title")
            writer.SetText("/title", _fit(row.Title, self.RowW - 10), row.Color or settings_layout.COLOR_MUTE)
            return
        if is_toggle:
            val = bool(SettingsManager.Get(row.Key))
            title_color = settings_layout.COLOR_TITLE if row.Enabled else COLOR_OFF
            writer.SetPos((5, 4), "/title")
            writer.SetText("/title", _fit(row.Title, self.RowW - 50), title_color)
            writer.SetText("/toggle/label", u"已开启" if val else u"已关闭", COLOR_ON if val else COLOR_OFF)
            writer.SetVisible("/toggle/on", val and row.Enabled)
            writer.SetVisible("/toggle/mask", not row.Enabled)
            return
        if is_slider:
            spec = SettingsManager.GetSpec(row.Key)
            cur = SettingsManager.Get(row.Key)
            val_text = to_unicode(self.ValueText(spec, cur)) if spec is not None else u""
            label = u"{}: {}".format(row.Title, val_text) if val_text else row.Title
            writer.SetPos((5, 2), "/title")
            writer.SetText("/title", _fit(label, self.RowW - 10), settings_layout.COLOR_TITLE)
            bar_w = max(40, self.RowW - 43)
            writer.SetSize("/s_bar", (bar_w, 12))
            pos = int(spec.ToPosition(cur)) if spec is not None else 0
            steps = max(1, int(spec.Steps)) if spec is not None else 1
            ratio = max(0.0, min(1.0, float(pos) / float(steps)))
            fill_w = int(round(bar_w * ratio))
            knob_x = max(0, min(bar_w - 5, int(round((bar_w - 5) * ratio))))
            writer.SetVisible("/s_bar/fill", fill_w > 0)
            if fill_w > 0:
                writer.SetSize("/s_bar/fill", (fill_w, 4))
            writer.SetPos((knob_x, 1), "/s_bar/knob")
            writer.SetText("/s_prev/label", u"<", COLOR_BTN)
            writer.SetVisible("/s_prev/mask", pos <= 0 or not row.Enabled)
            writer.SetText("/s_next/label", u">", COLOR_BTN)
            writer.SetVisible("/s_next/mask", pos >= steps or not row.Enabled)
            return
        if is_action:
            btn_w = min(220, max(96, self.RowW - 8))
            writer.SetSize("/action", (btn_w, 18))
            writer.SetText("/action/label", _fit(row.Title, btn_w - 8), COLOR_DANGER if row.Danger else COLOR_BTN)
            writer.SetVisible("/action/mask", not row.Enabled)

    def __DrawKeyRow(self, writer, row, y):
        writer.SetPos((4, y))
        writer.SetSize("", (self.RowW, row.Height))
        writer.SetVisible("", True)
        writer.SetPos((5, 4), "/title")
        writer.SetText("/title", _fit(row.Title, self.RowW - 96), settings_layout.COLOR_TITLE)
        self.__DrawKeyButton(writer, row.Key)

    def __DrawKeyButton(self, writer, key):
        from MEIScripts.mei_mod.ui_script.mei_ui.hotkeys import manager as hotkeys
        text = to_unicode(hotkeys.KeyText(key))
        capturing = hotkeys.CAPTURE.Active() and key.endswith("." + str(hotkeys.CAPTURE.Id))
        color = COLOR_CAPTURE if capturing else COLOR_BTN
        writer.SetText("/key_btn/label", _fit(text, 62), color)
        writer.SetVisible("/key_btn/on", capturing)
        writer.SetVisible("/key_btn/mask", False)

    def __RefreshKeyLabels(self):
        for idx, row in self.BoundKeyRows.items():
            if idx < len(self.KeyRows) and self.KeyRows[idx] is not None:
                self.__DrawKeyButton(self.KeyRows[idx], row.Key)

    # 文案辅助（与 SettingsBinder 保持一致）
# ======================================================================================================================
    @staticmethod
    def Text(key):  # type: (str) -> str
        return native_str(localize(key)) or key

    def ValueText(self, spec, value):  # type: (any, any) -> str
        if spec.KIND == "choice":
            return self.Text(spec.OptionLabel(value))
        return spec.Format(value)

    def AboutText(self):  # type: () -> str
        return "\n".join([
            "{} {}".format(mod_info.ModName, mod_info.Version),
            self.Text("options.mei.about.author").format(mod_info.Author),
            self.Text("options.mei.about.repo").format(mod_info.Repository),
            self.Text("options.mei.about.license").format(mod_info.License),
        ])

    def EditorInfo(self):  # type: () -> str
        from MEIScripts.mei_mod.state import UserRecipeManager
        pages, recipes = UserRecipeManager.Counts()
        key = "options.mei.editor.info" if self.EditorEnabled() else "options.mei.editor.off"
        return self.Text(key).format(pages, recipes)

    @staticmethod
    def EditorEnabled():  # type: () -> bool
        from MEIScripts.mei_mod.ui_script.mei_ui.editor.settings import IsUserRecipesEnabled
        return IsUserRecipesEnabled()
