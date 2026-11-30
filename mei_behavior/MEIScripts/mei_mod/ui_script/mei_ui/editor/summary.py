# coding=utf-8
# ----------------------------------------------------------------------
#  summary.py is part of MoreEnoughItems.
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
自定义配方结构化图标流摘要卡辅助（零缩略图）：
把页面 / 预设的槽位规格与示例配方整理成「工作站大图标 + 槽位规格标签 + 原料→产物物品流」，
供管理视图页面卡（manage.py）与模板选择 / 新建预设浮层（picker.py）共用。
"""
from MEIScripts.constants.texts import EditorText
from MEIScripts.mei_mod.state.user_recipes import holder_index

FLOW_IN = 2
FLOW_OUT = 3


def role_counts(blocks, holds=None):  # type: (list, callable) -> dict
    """ 统计页面或预设里各角色槽位数量（in / out / cat）以及是否含火焰/数值条 """
    counts = {"in": 0, "out": 0, "cat": 0, "flame": 0, "bar": 0}
    blocks = blocks or ()
    if callable(holds):
        for _idx, role, _num in holder_index(blocks, holds):
            if role in ("in", "out", "cat"):
                counts[role] += 1
    else:
        for blk in blocks:
            if not isinstance(blk, dict):
                continue
            role = blk.get("role")
            if blk.get("t") == "mei:slot" and role in ("in", "out", "cat"):
                counts[role] += 1
            elif role in ("in", "out", "cat"):
                counts[role] += 1
    for blk in blocks:
        if not isinstance(blk, dict):
            continue
        btype = blk.get("t")
        if btype == "mei:flame":
            counts["flame"] += 1
        elif btype == "mei:bar":
            counts["bar"] += 1
    return counts


def spec_text(blocks, recipe_count=None, var_count=0, holds=None):  # type: (list, int, int, callable) -> unicode
    """ 生成清晰的槽位规格摘要：如「1原 → 4产 · 2条 · 2变量」或「1原 + 1催 → 1产」"""
    counts = role_counts(blocks, holds=holds)
    left_parts = []
    if counts["in"]:
        left_parts.append(u"{}原".format(counts["in"]))
    if counts["cat"]:
        left_parts.append(u"{}催".format(counts["cat"]))
    left = u" + ".join(left_parts) if left_parts else u"0原"
    spec = u"{} → {}产".format(left, counts["out"])
    meta = [spec]
    if recipe_count is not None:
        meta.append(EditorText.SummaryRecipes.format(int(recipe_count)))
    if var_count:
        meta.append(EditorText.SummaryVars.format(int(var_count)))
    return u" · ".join(meta)


def preset_sub_text(blocks, width, height, holds=None):  # type: (list, int, int, callable) -> unicode
    """ 预设卡底行说明：含火焰 / 数值条 + 画布尺寸 """
    counts = role_counts(blocks, holds=holds)
    tags = []
    if counts["flame"]:
        tags.append(u"含火焰")
    if counts["bar"]:
        tags.append(u"含进度条")
    tags.append(u"{}×{}".format(int(width), int(height)))
    return u" · ".join(tags)


def sample_flow(recipes, resolve, max_in=FLOW_IN, max_out=FLOW_OUT):  # type: (list, callable, int, int) -> tuple
    """ 从该页配方列表中挑第一条可解析出物品的示例流 -> (in_items, out_items) """
    for rec in (recipes or ()):
        ins = []
        for cell in (rec.get("in") or ()):
            if cell:
                item = resolve(cell)
                if item is not None:
                    ins.append(item)
                    if len(ins) >= max_in:
                        break
        outs = []
        for cell in (rec.get("out") or ()):
            if cell:
                item = resolve(cell)
                if item is not None:
                    outs.append(item)
                    if len(outs) >= max_out:
                        break
        if ins or outs:
            return ins, outs
    return [], []


def paint_flow(writer, in_items, out_items, show_label=False, start_x=None, y=24):
    # type: (any, list, list, bool, int, int) -> bool
    """ 把示例配方流紧凑差量写入摘要卡的 ex_in0..1 / ex_arr / ex_out0..2，无多余空洞；两个方向均显式写显隐 """
    has_flow = bool(in_items or out_items)
    if show_label:
        writer.SetVisible("/ex_lbl", has_flow)
    cx = (50 if show_label else 24) if start_x is None else int(start_x)
    for idx in range(FLOW_IN):
        item = in_items[idx] if idx < len(in_items) else None
        shown = writer.SetItem("/ex_in{}".format(idx), item) if has_flow else False
        vis = bool(has_flow and shown)
        writer.SetVisible("/ex_in{}".format(idx), vis)
        if vis:
            writer.SetPos((cx, y), "/ex_in{}".format(idx))
            cx += 15
    writer.SetVisible("/ex_arr", has_flow)
    if has_flow:
        writer.SetPos((cx + 1, y + 2), "/ex_arr")
        cx += 12
    for idx in range(FLOW_OUT):
        item = out_items[idx] if idx < len(out_items) else None
        shown = writer.SetItem("/ex_out{}".format(idx), item) if has_flow else False
        vis = bool(has_flow and shown)
        writer.SetVisible("/ex_out{}".format(idx), vis)
        if vis:
            writer.SetPos((cx, y), "/ex_out{}".format(idx))
            cx += 15
    return has_flow
