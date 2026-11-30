# coding=utf-8
# ----------------------------------------------------------------------
#  recipe.py is part of MoreEnoughItems.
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
配方模式的左栏：
- 顶部精简为单行带产物图标的配方快速切换条（CHIPS，超出一窗自动带 < / > 翻页 + 末尾「+」新建）
- 紧接「配方属性 | 当前格子 | 删除」常驻双切签，消除“选中格子后找不到变量与隐藏空格”的死胡同
- 配方属性：一键隐藏空格 / 全部显示、本条配方的自定义变量值（实时替换文字积木）、数值字段与备注
- 当前格子：物品、隐藏此格 / 取消隐藏、清空、数量、概率（产物）、填法（单个 / 候选 / 标签）
"""
from MEIScripts.constants.texts import EditorText, UserText
from MEIScripts.mei_mod.state import UserRecipeManager
from MEIScripts.mei_mod.state.user_recipes import MAX_AMOUNT, NOTE_LENGTH, TAG_LENGTH, VAR_VALUE_LENGTH, holder_index
from MEIScripts.utils.text import to_unicode

from ..form import BUTTONS, CHIPS, CHOICE, EDIT, ITEM, OFF, ON, RED, STEP, TEXT, TITLE, FormRow
from ..modules import draft

CHANCES = (1.0, 0.9, 0.75, 0.5, 0.33, 0.25, 0.1, 0.05, 0.01)
MODES = ("one", "alts", "tag")
FIELD = "f:"
RVAR = "rv:"
CHIP_WINDOW = 4


def _number(text):  # type: (str) -> any
    """ 输入框里的数：整数、小数，别的给 None """
    text = (text or "").strip()
    if not text:
        return None
    try:
        value = float(text)
    except ValueError:
        return None
    if value != value or abs(value) > 1e15:
        return None
    return int(value) if value == int(value) else value


def _recipe_primary_item(editor, recipe):  # type: (any, dict) -> any
    for role in ("out", "in", "cat"):
        for cell in (recipe.get(role) or ()):
            if cell:
                item = editor.Resolve(cell)
                if item is not None:
                    return item
    return None


def _chip_row(editor, saved):  # type: (any, list) -> FormRow
    """ 单行配方快速切换条：超出一窗时自动在首尾给出 < / >，末尾附带「+」新建按钮 """
    total = len(saved)
    need_pager = total > CHIP_WINDOW
    window = (CHIP_WINDOW - 1) if need_pager else total
    start = max(0, min(editor.RIndex - window // 2, max(0, total - window)))
    end = min(total, start + window)
    buttons, items = [], []
    if need_pager:
        buttons.append(("prev", u"<", None if editor.RIndex > 0 else OFF))
        items.append(None)
    for idx in range(start, end):
        selected = (idx == editor.RIndex and bool(editor.RDraft.get("id")))
        buttons.append(("pick:{}".format(idx), u"#{}".format(idx + 1), ON if selected else None))
        items.append(_recipe_primary_item(editor, saved[idx]))
    buttons.append(("new", u"+", ON if not editor.RDraft.get("id") else None))
    items.append(None)
    if need_pager:
        buttons.append(("next", u">", None if editor.RIndex < total else OFF))
        items.append(None)
    return FormRow(CHIPS, "rchips", buttons=buttons, item=items)


def _holders(editor, page):  # type: (any, dict) -> list
    return holder_index((page or {}).get("blocks"), editor.Holds)


def rows(editor):  # type: (any) -> list
    page, recipe = editor.RPage, editor.RDraft
    saved = UserRecipeManager.Recipes(page["id"])
    holders = _holders(editor, page)
    holder = draft.holder_of(page["blocks"], editor.Cell, editor.Holds) if editor.Cell is not None else None
    result = [
        _chip_row(editor, saved),
        FormRow(BUTTONS, "rtabs", buttons=[
            ("props", EditorText.RecipeTabProps, ON if holder is None else None),
            ("cell", EditorText.RecipeTabCell, ON if holder is not None else (None if holders else OFF)),
            ("delete", EditorText.Confirm if editor.Confirming("delete_recipe") else EditorText.DeleteRecipe,
             RED if recipe.get("id") else OFF),
        ]),
    ]
    if editor.Preview:
        result.append(FormRow(TEXT, label=EditorText.PreviewHint))
        return result
    if holder is None:
        hidden_count = len(recipe.get("hidden") or ())
        result.append(FormRow(BUTTONS, "hides", buttons=[
            ("hide_empty", EditorText.HideEmpty, None),
            ("show_all", EditorText.ShowAll, None if hidden_count else OFF),
        ]))
        if hidden_count:
            result.append(FormRow(TEXT, label=EditorText.HiddenHint.format(hidden_count)))
        page_vars = page.get("vars") or []
        if page_vars:
            result.append(FormRow(TITLE, label=EditorText.VarsSection))
            rvars = recipe.get("vars") or {}
            for item in page_vars:
                vkey = item.get("k") or ""
                if not vkey:
                    continue
                vlabel = to_unicode(item.get("label") or vkey)
                result.append(FormRow(EDIT, RVAR + vkey, label=vlabel, text=to_unicode(rvars.get(vkey) or u"")))
        if page.get("fields"):
            result.append(FormRow(TITLE, label=EditorText.Values))
            values = recipe.get("f") or {}
            for field in page["fields"]:
                name, _unit = UserText.Fields.get(field, (field, u""))
                value = values.get(field)
                result.append(FormRow(EDIT, FIELD + field, label=name, text=u"" if value is None else str(value)))
        result.append(FormRow(EDIT, "note", label=EditorText.Note, text=recipe.get("note") or u""))
        return result
    role, number = holder
    entry = draft.cell(recipe, role, number)
    hidden = draft.is_hidden(recipe, role, number)
    item = editor.Resolve(entry)
    result.append(FormRow(TITLE, label=u"{} {}".format(UserText.RoleName.get(role, u""), number + 1),
                          value=UserText.LoreCatalyst if role == "cat" else u""))
    result.append(FormRow(ITEM, "cell", item=item, value=editor.ItemName(item) if item is not None else EditorText.CellEmpty,
                          buttons=[("clear", EditorText.Clear, None if entry else OFF)]))
    result.append(FormRow(BUTTONS, "slot_vis", buttons=[
        ("toggle", EditorText.UnhideCell if hidden else EditorText.HideCell, ON if hidden else None),
        ("clear", EditorText.ClearCell, RED if entry else OFF),
    ]))
    if entry is None:
        result.append(FormRow(TEXT, label=EditorText.CellHint))
        return result
    fluid = editor.CellUnit() == "mB"
    small, big = (100, 1000) if fluid else (1, 10)
    count = entry.get("n", 1)
    result.append(FormRow(STEP, "count", label=EditorText.Count, value=str(count) if not fluid else u"{}".format(count),
                          buttons=[("-{}".format(big), u"-1k" if fluid else u"-10", None), ("-{}".format(small), u"-", None),
                                   ("+{}".format(small), u"+", None), ("+{}".format(big), u"+1k" if fluid else u"+10", None)]))
    if role == "out":
        chance = entry.get("chance", 1.0)
        result.append(FormRow(CHOICE, "chance", label=EditorText.Chance, value=u"{}%".format(int(round(chance * 100))),
                              buttons=[("prev", u"<", None), ("next", u">", None)]))
    mode = editor.CellMode()
    result.append(FormRow(CHOICE, "mode", label=EditorText.Fill, value=EditorText.FillModes[mode],
                          buttons=[("prev", u"<", None), ("next", u">", None)]))
    if mode == "tag":
        result.append(FormRow(EDIT, "tag", label=EditorText.Tag, text=entry.get("tag") or u""))
    elif mode == "alts":
        result.append(FormRow(TEXT, label=EditorText.AltsHint.format(1 + len(entry.get("alts") or ()))))
    return result


def act(editor, key, op, value):  # type: (any, str, str, any) -> bool
    recipe = editor.RDraft
    if key == "rchips":
        if op == "new":
            editor.LoadRecipe(len(UserRecipeManager.Recipes(editor.RPage["id"])))
        elif op == "prev":
            editor.LoadRecipe(editor.RIndex - 1)
        elif op == "next":
            editor.LoadRecipe(editor.RIndex + 1)
        elif op.startswith("pick:"):
            editor.LoadRecipe(int(op.split(":", 1)[1]))
        return True
    if key == "rtabs":
        if op == "props":
            editor.Cell = None
            editor.Refresh()
        elif op == "cell":
            if editor.Cell is None:
                holders = _holders(editor, editor.RPage)
                if holders:
                    editor.Cell = holders[0][0]
            editor.Refresh()
        elif op == "delete" and recipe.get("id") and editor.Confirm("delete_recipe"):
            UserRecipeManager.DeleteRecipe(recipe["id"])
            editor.Toast(EditorText.Deleted)
            editor.LoadRecipe(editor.RIndex, force=True)
        return True
    if key == "recipe":
        editor.LoadRecipe(editor.RIndex + (1 if op == "next" else -1))
        return True
    if key == "rops":
        if op == "new":
            editor.LoadRecipe(len(UserRecipeManager.Recipes(editor.RPage["id"])))
        elif recipe.get("id") and editor.Confirm("delete_recipe"):
            UserRecipeManager.DeleteRecipe(recipe["id"])
            editor.Toast(EditorText.Deleted)
            editor.LoadRecipe(editor.RIndex, force=True)
        return True
    if key == "hides":
        if op == "hide_empty":
            count = draft.hide_empty_slots(editor.RPage.get("blocks") or [], recipe, editor.Holds)
            editor.Toast(EditorText.HiddenDone.format(count))
            editor.Changed()
        elif op == "show_all":
            draft.show_all_slots(recipe)
            editor.Toast(EditorText.ShownAll)
            editor.Changed()
        return True
    if key.startswith(RVAR) and op == "text":
        vkey = key[len(RVAR):]
        rvars = recipe.setdefault("vars", {})
        text = to_unicode(value or u"").strip()[:VAR_VALUE_LENGTH]
        if text:
            rvars[vkey] = text
        else:
            rvars.pop(vkey, None)
        editor.Changed(form=False)
        return True
    if key == "note" and op == "text":
        text = to_unicode(value or u"")
        recipe["note"] = text.strip()[:NOTE_LENGTH]
        editor.Changed(form=False)
        return True
    if key.startswith(FIELD) and op == "text":
        number = _number(value)
        fields = recipe.setdefault("f", {})
        if number is None:
            fields.pop(key[len(FIELD):], None)
        else:
            fields[key[len(FIELD):]] = number
        editor.Changed(form=False)
        return True
    holder = draft.holder_of(editor.RPage["blocks"], editor.Cell, editor.Holds) if editor.Cell is not None else None
    if holder is None:
        return False
    role, number = holder
    entry = draft.cell(recipe, role, number)
    if key == "slot_vis":
        if op == "toggle":
            draft.toggle_hidden(recipe, role, number)
            editor.Changed()
        elif op == "clear":
            draft.set_cell(recipe, role, number, None)
            editor.SetCellMode("one")
            editor.Changed()
        return True
    if key in ("clear", "cell"):
        draft.set_cell(recipe, role, number, None)
        editor.SetCellMode("one")
        editor.Changed()
        return True
    if entry is None:
        return True
    if key == "count":
        entry["n"] = int(max(1, min(MAX_AMOUNT, int(entry.get("n", 1)) + int(op))))
    elif key == "chance":
        chance = entry.get("chance", 1.0)
        index = min(range(len(CHANCES)), key=lambda i: abs(CHANCES[i] - chance))
        chance = CHANCES[(index + (1 if op == "next" else -1)) % len(CHANCES)]
        if chance >= 1:
            entry.pop("chance", None)
        else:
            entry["chance"] = chance
    elif key == "mode":
        mode = MODES[(MODES.index(editor.CellMode()) + (1 if op == "next" else -1)) % len(MODES)]
        if mode != "alts":
            entry.pop("alts", None)
        if mode != "tag":
            entry.pop("tag", None)
        editor.SetCellMode(mode)
    elif key == "tag" and op == "text":
        text = to_unicode(value or u"").strip()
        try:
            text.encode("ascii")
        except UnicodeError:
            return True  # 标签名只有 ASCII（minecraft:logs 这样）：打到一半的中文不收
        if text:
            entry["tag"] = text[:TAG_LENGTH].encode("ascii")
        else:
            entry.pop("tag", None)
        editor.Changed(form=False)
        return True
    else:
        return False
    editor.Changed()
    return True
