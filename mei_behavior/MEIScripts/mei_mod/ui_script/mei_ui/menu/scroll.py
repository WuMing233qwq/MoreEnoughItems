# coding=utf-8

# ----------------------------------------------------------------------
#  scroll.py is part of MoreEnoughItems.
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
二级菜单过长 HoverText 的纯逻辑滚动判定（不碰引擎）：
- 结合 TextRuler 量出的字宽与单行真高，按菜单屏幕高度扣除固定控件后计算正文可用高度预算；
- 正文未超界时不启用滚动容器（零开销、外观不变）；
- 超界时返回夹紧后的滚动视口尺寸，由原版 scrolling_panel（2px 扁平细滑条）承载。
"""
import math

from MEIScripts.mei_mod.ui_script.mei_ui.menu import layout

SCROLL_BAR_W = 4
""" 2px 扁平滑条 + 2px 左侧留白，启用滚动时给文字右侧多留这么多宽 """

MIN_SCROLL_H = 30
""" 无论屏幕多矮，滚动正文至少保留的高度（约 3 行）"""

SCREEN_MARGIN = 12
""" 菜单上下相对可用屏幕边界留出的安全留白 """


def _unicode(text):  # type: (any) -> unicode
    if not text:
        return u""
    if not isinstance(text, unicode):  # noqa: F821  py2 的 unicode
        return text.decode("utf-8", "replace")
    return text


def scroll_budget(bounds_height, overhead, min_height=MIN_SCROLL_H, margin=SCREEN_MARGIN):
    # type: (float, float, int, int) -> int
    """ 可用屏幕高度减去菜单其余固定区域，得到正文允许的最大像素高度 """
    budget = int(bounds_height) - int(overhead) - int(margin)
    return max(int(min_height), budget)


def text_height(text, max_width=0, font=None):  # type: (any, int, str or None) -> int
    """ 估算一段多行文本在最大宽 max_width（0 不折行）下的总像素高度 """
    raw = _unicode(text)
    if not raw:
        return 0
    used_font = font or layout.font_for(raw)
    line_h = layout.line_height(used_font)
    total = 0
    for line in raw.split(u"\n"):
        if max_width > 0 and line:
            width = layout.real_width(line, used_font)
            rows = max(1, int(math.ceil(float(width) / float(max_width)))) if width > max_width else 1
        else:
            rows = 1
        total += rows * line_h
    return total


def clamp_content(content_size, bounds_height, overhead, min_height=MIN_SCROLL_H, margin=SCREEN_MARGIN):
    # type: (tuple, float, float, int, int) -> tuple
    """
    判断正文是否超界：返回 (是否启用滚动, 夹紧后的 content_size (w, h), 滚动视口高度 view_h)。
    content_size 为含四周 PAD（4px）的内容区尺寸；未超界时原样返回 content_size 且 view_h=0。
    """
    cw, ch = int(round(content_size[0])), int(round(content_size[1]))
    if not bounds_height or bounds_height <= 0:
        return False, (cw, ch), 0
    budget = scroll_budget(bounds_height, overhead, min_height=min_height, margin=margin)
    text_h = max(0, ch - 2 * layout.PAD)
    if text_h <= budget:
        return False, (cw, ch), 0
    return True, (cw + SCROLL_BAR_W, budget + 2 * layout.PAD), budget


def find_scroll_title(get_control, scroll_path, sub_paths):  # type: (callable, str, tuple) -> any
    """ 按 FilterConst.ScrollContents 同款兼容路径，从 scrolling_panel 里找内层文字 label """
    for sub in sub_paths:
        control = get_control(scroll_path + sub)
        if control is not None:
            return control
    return None
