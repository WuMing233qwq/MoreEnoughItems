# coding=utf-8
# ----------------------------------------------------------------------
#  __init__.py is part of MoreEnoughItems.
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
MEI 设置入口与独立设置中心：
- 官方通用设置（暂停菜单 -> 模组 -> RegisterSettingInst）注册精简桥接页，零修改原版 settings_screen.json
- 点按钮关闭官方通用设置页并压栈打开 MEI 独立设置中心（MeiSettings）或统一自定义配方界面
"""
import mod.client.extraClientApi as clientApi
from mod_log import logger

from MEIScripts.constants import mod_info
from MEIScripts.constants.codes import NameConst, PathConst
from MEIScripts.constants.ui import SettingsConst
from MEIScripts.utils.lang import localize
from MEIScripts.utils.text import error_text, native_str

from . import names

LABEL = "MEI 设置中心"


def _text(key, fallback):  # type: (str, str) -> str
    value = native_str(localize(key))
    return value if value and value != key else fallback


def register_screen():  # type: () -> bool
    """ 每次进存档（UiInitFinished）注册 MEI 独立设置中心 """
    from MEIScripts.mei_mod.ui_script.mei_ui.core.screen import register
    return register(NameConst.NameSpace, SettingsConst.ScreenKey, PathConst.SettingsScreenClsPath,
                    SettingsConst.ScreenDef, LABEL)


def OpenSettings(tab=None):  # type: (str) -> bool
    """ 下一拍压栈打开 MEI 独立设置中心 """
    request = {"tab": tab} if tab else {}

    def push():
        from MEIScripts.mei_mod.ui_script.mei_ui.core.screen import push as push_screen
        push_screen(NameConst.NameSpace, SettingsConst.ScreenKey, request, LABEL)

    try:
        clientApi.GetEngineCompFactory().CreateGame(clientApi.GetLevelId()).AddTimer(0.0, push)
    except Exception as e:  # noqa
        logger.error("[MEI/settings] 打开设置中心失败: {}".format(error_text(e)))
        return False
    return True


def _close_official_and(action):
    """ 关闭官方通用设置界面，再于下一拍执行跳转动作 """
    try:
        comp = clientApi.GetEngineCompFactory().CreateNeteaseWindow(clientApi.GetLevelId())
        if comp is not None and hasattr(comp, "CloseSettingUI"):
            comp.CloseSettingUI()
    except Exception as e:  # noqa
        logger.warn("[MEI/settings] 关闭官方设置界面失败: {}".format(error_text(e)))
    try:
        clientApi.GetEngineCompFactory().CreateGame(clientApi.GetLevelId()).AddTimer(0.0, action)
    except Exception as e:  # noqa
        logger.error("[MEI/settings] 排程跳转失败: {}".format(error_text(e)))


def _on_official_open_settings(_key=None, _value=None):
    _close_official_and(OpenSettings)


def _on_official_open_recipes(_key=None, _value=None):
    def launch():
        from MEIScripts.mei_mod.ui_script.mei_ui.editor.settings import OpenFromSettings
        OpenFromSettings()

    _close_official_and(launch)


def register_official_entry():  # type: () -> bool
    """ 向官方通用设置（暂停菜单 -> 模组）注册 MEI 设置桥接入口（UiInitFinished 之后调用）"""
    try:
        comp = clientApi.GetEngineCompFactory().CreateNeteaseWindow(clientApi.GetLevelId())
        if comp is None or not hasattr(comp, "RegisterSettingInst"):
            logger.warn("[MEI/settings] 当前引擎未提供 RegisterSettingInst，跳过官方设置入口注册")
            return False
        inst = comp.RegisterSettingInst(NameConst.NameSpace, mod_info.ModName, SettingsConst.OfficialIcon)
        if inst is None:
            logger.warn("[MEI/settings] RegisterSettingInst 返回 None，未能注册官方设置入口")
            return False
        if hasattr(inst, "Clear"):
            inst.Clear()
        (inst
            .AddText("mei_official_desc", _text(
                "options.mei.official.desc",
                "MoreEnoughItems（MEI）全部设置、快捷键绑定与自定义配方已迁移至独立设置中心。"), 1)
            .AddButton("mei_official_open", _text("options.mei.official.open_name", "MEI 设置中心"),
                       _text("options.mei.official.open_btn", "打开 MEI 设置"),
                       _on_official_open_settings, 2)
            .AddButton("mei_official_recipes", _text("options.mei.official.recipes_name", "自定义配方"),
                       _text("options.mei.official.recipes_btn", "打开自定义配方"),
                       _on_official_open_recipes, 3))
        return True
    except Exception as e:  # noqa
        logger.error("[MEI/settings] 注册官方设置入口失败: {}".format(error_text(e)))
        return False


def Boot():  # type: () -> bool
    """ UiInitFinished 后注册独立设置中心与官方通用设置入口 """
    screen_ok = register_screen()
    entry_ok = register_official_entry()
    return bool(screen_ok and entry_ok)
