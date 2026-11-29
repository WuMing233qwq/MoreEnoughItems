# coding=utf-8

# ----------------------------------------------------------------------
#  modMain.py is part of MoreEnoughItems.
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
示例 Mod 入口：注册客户端系统，MEI 的软依赖接入在 SampleClientSystem 中完成。
"""
from mod.common.mod import Mod


@Mod.Binding(name="SampleMeiScripts", version="1.0.0")
class SampleMeiScripts(object):

    @Mod.InitClient()
    def ClientInit(self):
        import mod.client.extraClientApi as clientApi
        clientApi.RegisterSystem("SampleMei", "SampleClientSystem", "SampleMeiScripts.client_system.SampleClientSystem")

    @Mod.DestroyClient()
    def ClientDestroy(self):
        pass
