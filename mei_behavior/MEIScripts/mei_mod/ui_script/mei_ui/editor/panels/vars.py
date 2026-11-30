# coding=utf-8
# ----------------------------------------------------------------------
#  vars.py is part of MoreEnoughItems.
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
界面模式、没选积木时左栏的「变量」页签：管理页面自定义变量（文字积木可用 {键名} 占位符，每条配方可独立填值）
"""
from MEIScripts.constants.texts import EditorText
from MEIScripts.mei_mod.state.user_recipes import MAX_VARS
from MEIScripts.utils.text import to_unicode

from ..form import BUTTONS, EDIT, OFF, RED, TEXT, TITLE, FormRow
from ..modules import draft
from .palette import tabs

VAR_LABEL = "var_label:"
VAR_DEF = "var_def:"
VAR_OPS = "var_ops:"


def rows(editor):  # type: (any) -> list
    page = editor.Draft
    variables = list(page.get("vars") or ())
    result = [tabs(editor), FormRow(TEXT, label=EditorText.VarsHint)]
    for item in variables:
        key = item.get("k") or ""
        if not key:
            continue
        ukey = to_unicode(key)
        result.append(FormRow(TITLE, label=u"{{{}}}".format(ukey), value=to_unicode(item.get("label") or ukey)))
        result.append(FormRow(EDIT, VAR_LABEL + key, label=EditorText.VarLabel, text=to_unicode(item.get("label") or u"")))
        result.append(FormRow(EDIT, VAR_DEF + key, label=EditorText.VarDefault, text=to_unicode(item.get("def") or u"")))
        result.append(FormRow(BUTTONS, VAR_OPS + key, buttons=[
            ("insert", EditorText.VarInsert, None),
            ("delete", EditorText.VarDelete, RED),
        ]))
    full = len(variables) >= MAX_VARS
    result.append(FormRow(BUTTONS, "var_add", buttons=[
        ("add", EditorText.VarAdd, OFF if full else None),
    ]))
    if not variables:
        result.append(FormRow(TEXT, label=EditorText.VarsEmpty))
    return result


def act(editor, key, op, value):  # type: (any, str, str, any) -> bool
    page = editor.Draft
    if key == "var_add" and op == "add":
        added = draft.add_var(page)
        if added is None:
            editor.Toast(EditorText.VarsFull.format(MAX_VARS))
            return True
        editor.Toast(EditorText.VarAdded.format(to_unicode(added["k"])))
        editor.Changed()
        return True
    if key.startswith(VAR_LABEL) and op == "text":
        if draft.update_var(page, key[len(VAR_LABEL):], label=value or u""):
            editor.Changed(layout=False, form=False)
        return True
    if key.startswith(VAR_DEF) and op == "text":
        if draft.update_var(page, key[len(VAR_DEF):], default=value or u""):
            editor.Changed(layout=False, form=False)
        return True
    if key.startswith(VAR_OPS):
        vkey = key[len(VAR_OPS):]
        if op == "delete":
            if draft.remove_var(page, vkey):
                editor.Changed()
            return True
        if op == "insert":
            token = u"{{{}}}".format(to_unicode(vkey))
            blocks = page.get("blocks") or []
            target = None
            for blk in blocks:
                if isinstance(blk, dict) and blk.get("t") == "mei:text":
                    target = blk
                    break
            if target is not None:
                cur = to_unicode(target.get("v") or u"")
                if token not in cur:
                    target["v"] = (cur + u" " + token).strip() if cur else token
                editor.Toast(EditorText.VarInserted.format(token))
                editor.Changed()
            else:
                # 当前页面还没有文字积木时直接放一块带占位符的文字积木，且留在变量页签方便继续编辑
                editor.AddBlock("mei:text")
                blocks = page.get("blocks") or []
                if blocks and blocks[-1].get("t") == "mei:text":
                    blocks[-1]["v"] = token
                    editor.Selected = None
                    editor.Toast(EditorText.VarInserted.format(token))
                    editor.Changed()
            return True
    return False
