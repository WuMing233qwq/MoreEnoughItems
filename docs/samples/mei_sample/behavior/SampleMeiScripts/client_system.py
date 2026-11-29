# coding=utf-8

# ----------------------------------------------------------------------
#  client_system.py is part of MoreEnoughItems.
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
MEI 客户端接入点（软依赖）。

- 玩家未安装 MEI 时，CreateComponent 会返回 None，此处直接跳过。
- 在 UiInitFinished 中注册扩展；MEI 内部自带排队机制，无需关心双方加载顺序。
- 每次进入世界重复注册同一个扩展类（由 mei_extension.build 缓存）是幂等的；
  不要每次动态生成新的类对象，否则会被判定为 ID 冲突。
- 通过 GetApiVersion() 检查最低 API 版本要求。
"""
import mod.client.extraClientApi as clientApi

ClientSystem = clientApi.GetClientSystemCls()

MEI_NAMESPACE = "MoreEnoughItems"
MEI_COMPONENT = "MeiApi"
MIN_MEI_API = 2
"""本示例需要 MEI 扩展 API v2 及以上版本。"""


class SampleClientSystem(ClientSystem):
    def __init__(self, namespace, system_name):
        ClientSystem.__init__(self, namespace, system_name)
        self.ListenForEvent(clientApi.GetEngineNamespace(), clientApi.GetEngineSystemName(), "UiInitFinished",
                            self, self.OnUiInitFinished)

    def OnUiInitFinished(self, args):
        mei = clientApi.CreateComponent(clientApi.GetLocalPlayerId(), MEI_NAMESPACE, MEI_COMPONENT)
        if not mei:
            return  # 玩家未安装 MEI，静默跳过
        version = mei.GetApiVersion()
        if version < MIN_MEI_API:
            print "[SampleMei] 当前 MEI API 版本为 v{}，本示例需要 v{}，请更新 MEI".format(version, MIN_MEI_API)
            return
        from SampleMeiScripts.mei_extension import build
        mei.RegisterExtension(build(mei.GetExtensionCls()))

    def Destroy(self):
        self.UnListenAllEvents()
