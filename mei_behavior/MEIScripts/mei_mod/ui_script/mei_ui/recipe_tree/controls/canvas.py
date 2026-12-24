# coding=utf-8

# ----------------------------------------------------------------------
#  canvas.py is part of MoreEnoughItems.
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
配方树的画布：视口、三层拖动、四个控件池、**只给视口附近的东西分控件**（视口虚拟化）。

**拖动照网易成就界面**（JSON 原生拖拽，引擎结论 §32）：cut（视口，clips_children）→ dragpanel（居中在视口里）→
canvas（可拖的 input_panel，contained）。画布 C 比视口 V 大时 canvas 的大小 I = C、dragpanel 的大小 D = 2I − V，
拖拽偏移 d 夹在 [0, I − V]：d = I − V 时看到画布的左上，d = 0 时看到右下；画布比视口小时整块挪到中间（content 的偏移）。
画布里一点 p 在视口里的位置 s = p + 居中偏移 + d + V − I —— 反过来，视口看到的是画布上 [I − V − d − 居中偏移, 再加 V] 那一块。

**视口的宽跟着右侧汇总栏**（SetSide）：汇总栏占掉的宽从视口里扣掉（cut 的宽 = 窗口 − 8 − 汇总栏），树不会被它挡住；
展开 / 收起时视口中心那一点留在视口中心（按上面的式子反算 d），过渡里每帧调一次，树跟着汇总栏平移。

**只画看得见的**（上万格的树：每格一个控件既建不完，一个父控件下挂太多子控件引擎还会断言，引擎结论 §54）：
- 一版画面（Scene）只是数据：每一格、框、线的位置。画之前按 TILE 见方的格子建空间索引（分帧建，建好之前旧的那一版照常显示）；
- 每帧按拖拽偏移算视口在画布上的那一块：视口里的、外面一圈（PREFETCH 倍视口）的分到控件，离视口超过 KEEP 倍的收回、给新进来的用
  （拖动时一边出一边进，收回的先给进来的用，没用上的才藏起来）。视口里的先画、外面一圈后画，每帧限时，没画完下一帧接着画；
- 控件池只增不减，挂在分桶里（每桶最多 BUCKET_SIZE 个，桶也是动态建的空 panel），池子最多 BUCKET_SIZE × MAX_BUCKETS 个；
- 换一版画面：原来分出去的控件全收回，按新的一版重新分 —— 视口里的那些写完之前整块藏着，不会看到新旧混在一起；
  建索引、写视口里的那些期间一直写着「绘制中… x/y」（建索引时旧的那一版还亮着，字压在上面）。
解算的那几帧（还没有新的画面要画）顺手先建一批控件藏着（Warm），画的时候只剩写。

**点格子**：格子盖着一层按钮（触摸回调，不吞事件：按在格子上也能拖）。按下记位置与拖拽偏移，松手比一下，动过就是在拖、不算点；
控件现在分给了哪一格（TreeCell.Target）就是点了哪一格
"""
import math
import time

from mod_log import logger

from MEIScripts.constants.texts import TreeText
from MEIScripts.constants.ui import TreeConst, TreePath
from MEIScripts.mei_mod.ui_script.mei_ui.blocks.writer import flush, full_size, mark_dirty, show_later
from MEIScripts.mei_mod.ui_script.proxy.focus.manager import GetCursorPos
from MEIScripts.utils import utilities
from MEIScripts.utils.text import error_text, native_str

from .cell import TreeCell

KIND_CELL = "cell"
KIND_WS = "ws"
KIND_ING = "ing"
KIND_LINE = "line"
KINDS = (KIND_CELL, KIND_WS, KIND_ING, KIND_LINE)
""" 分控件的先后：格子最要紧，框、线其次 """
DEFS = {KIND_CELL: TreeConst.CellDef, KIND_WS: TreeConst.WsFrameDef, KIND_ING: TreeConst.IngFrameDef,
        KIND_LINE: TreeConst.LineDef}
PREFIX = {KIND_CELL: "n", KIND_WS: "w", KIND_ING: "g", KIND_LINE: "l"}

CLICK_SLOP = 4
""" 按下到松手动了几像素以上就算拖，不算点 """

VIEW_FRAMES = 3
""" 改完画布大小后这么多帧里，拖拽偏移被引擎按旧大小夹过就再写一遍；最后一帧还对不上（大小没生效、偏移被夹了）记一行警告 """

CUT_MARGIN = 8
""" 视口比窗口窄多少（JSON 里 cut 的 "100% - 8px"，左右各 4）"""

TILE = 128
""" 空间索引一格多大（GUI 像素）：视口几百像素，一次查十几格 """

PREFETCH = 0.5
""" 视口外面先画出多宽一圈（视口宽 / 高的倍数）：拖得不太快就看不到空白 """

KEEP = 1.0
""" 离视口多远（视口宽 / 高的倍数）才把控件收回：比 PREFETCH 大，来回拖时不反复换 """

BUCKET_SIZE = 64
""" 一个桶里最多挂几个控件：桶数 + 一桶的子控件 + 上面几层没走完的兄弟，远低于引擎的 250（引擎结论 §54） """

MAX_BUCKETS = 48
""" 每一种控件最多几个桶 —— 池子最多 BUCKET_SIZE × MAX_BUCKETS 个；视口附近的东西比这还多就有一部分不画（记一行警告）"""

FIRST_BUDGET_MS = 16.0
""" 整块藏着（建索引、写视口里的那些）的时候每帧做多久：没东西在动，掉几帧看不出 """

WARM_BUDGET_MS = 3.0
""" 解算期间每帧顺手建控件的时间 """

SYNC_STEP = 12
""" 拖拽偏移变了不到这么多像素就不重新分控件（外面那一圈够用；拖动时每帧省一次查索引）"""

RETRY_LIMIT = 5
""" 一格的子控件取不到，最多再写这么多帧 """

MIN_SCALE = 0.45
""" 最小缩放倍率（再小图标辨识度不足且视口控件数激增）"""

MAX_SCALE = 1.80
""" 最大缩放倍率 """

DEFAULT_SCALE = 1.0
""" 默认缩放倍率 """

ZOOM_STEP = 1.18
""" 单次滚轮 / 按钮的乘法缩放步长 """

ZOOM_SNAP_EPS = 0.03
""" 步进缩放接近 1.0 时的自动吸附范围 """

ZOOM_EASE = 0.42
""" 缩放插值阻尼系数（每秒 30 帧下约 5~6 帧收敛）"""

SCALE_EPS = 0.004
""" 缩放插值收敛阈值 """

ZOOM_HOLD_FRAMES = 4
""" 缩放停下后的冷却帧数：期间冻结新建/回收，避免连续滚轮间隙触发建控件尖峰 """

PINCH_MIN_DIST = 12.0
""" 触屏双指进入捏合手势的最小间距（UI 逻辑像素）"""

PINCH_TIMEOUT = 0.8
""" 触屏触点超时时间（秒）：收不到抬手时自动清理防卡指 """

DOUBLE_TAP_TIME = 0.30
""" 触屏空白区双击判定的最大间隔（秒）"""

DOUBLE_TAP_SLOP = 12.0
""" 触屏空白区双击两次落点的最大偏移（UI 逻辑像素）"""

DOUBLE_TAP_ZOOM = 0.65
""" 触屏空白区双击在 1.0x 与此倍率之间切换 """


set_size = full_size
""" 改控件的大小：写尺寸规则（blocks.writer.full_size）—— SetSize 只改当前的值，大树「偏下、拉不到剩下的」多半就是它（引擎结论 §28）"""


def _is_touch():  # type: () -> bool
    try:
        return utilities.GetInputMode() == 1
    except Exception:  # noqa
        return False


def clamp_scale(scale):  # type: (float) -> float
    return max(MIN_SCALE, min(MAX_SCALE, float(scale)))


def adaptive_prefetch(scale):  # type: (float) -> float
    """ 缩小时按倍率平方衰减预取外圈，避免 0.45x 下覆盖面积膨胀导致控件池爆炸 """
    if scale >= 1.0:
        return PREFETCH
    return max(0.08, PREFETCH * scale * scale)


def adaptive_keep(scale):  # type: (float) -> float
    """ 缩小时同步衰减回收距离，仍保留 0.15 倍视口迟滞防止来回拖动抖动 """
    if scale >= 1.0:
        return KEEP
    return max(adaptive_prefetch(scale) + 0.15, KEEP * scale * scale)


def adaptive_sync_step(scale):  # type: (float) -> int
    return min(SYNC_STEP, max(4, int(SYNC_STEP * scale)))


def scale_cell_pos(pos, scale):  # type: (tuple, float) -> tuple
    return int(round(pos[0] * scale)), int(round(pos[1] * scale))


def scale_frame_rect(x, y, w, h, scale):  # type: (float, float, float, float, float) -> tuple
    """ 边框按起止边取整再作差，保证 0.45x 等小倍率下仍与格子对称对齐 """
    x0, y0 = int(round(x * scale)), int(round(y * scale))
    x1, y1 = int(round((x + w) * scale)), int(round((y + h) * scale))
    return (x0, y0), (max(1, x1 - x0), max(1, y1 - y0))


def scale_line_rect(rect, scale):  # type: (tuple, float) -> tuple
    """ 连线按倍率缩放：线宽 max(1, round(scale))，横线末端齐平拐角 """
    x, y, w, h = rect
    thick = max(1, int(round(scale)))
    if w <= h:
        sx = int(round(x * scale))
        sy0 = int(round(y * scale))
        sy1 = int(round((y + h) * scale))
        return (sx, sy0), (thick, max(thick, sy1 - sy0))
    sx0 = int(round(x * scale))
    sx1 = int(round((x + w - 1) * scale))
    sy = int(round(y * scale))
    return (sx0, sy), (max(thick, sx1 - sx0 + thick), thick)


def _touch_info(args):  # type: (dict) -> tuple or None
    if not isinstance(args, dict):
        return None
    x, y = args.get("TouchPosX"), args.get("TouchPosY")
    if x is None or y is None:
        return None
    touch_id = args.get("TouchId")
    if touch_id is None:
        touch_id = 0
    return touch_id, float(x), float(y)


class TouchPinchTracker(object):
    """
    触屏画布输入追踪器（由触屏态 pinch_bg 统一承接，PC 态隐藏零介入）：
    - 单指拖动：通过 Canvas.PanBy 浮点累加驱动 SetOffsetDelta，彻底避开 button move 拦截 input_panel 原生拖拽的冲突；
    - 双指捏合：>= 2 个不同 TouchId 且间距 >= PINCH_MIN_DIST 时驱动锚点缩放 + 双指平移；
    - 单指短按：经 Canvas.TargetAt 空间索引 O(1) 命中格子瞬开节点菜单，未命中（空白区）则支持双击切换 1.0x ↔ DOUBLE_TAP_ZOOM
    """

    def __init__(self, canvas, clock=None):
        self.Canvas = canvas
        self.Clock = clock or time.time
        self.Touches = {}  # type: dict  # touch_id -> [x, y, ts]
        self.Active = False  # type: bool
        self.Pair = None  # type: tuple or None
        self.StartDist = 0.0  # type: float
        self.StartScale = DEFAULT_SCALE  # type: float
        self.TapStart = None  # type: tuple or None  # (touch_id, x, y)
        self.TapMoved = False  # type: bool
        self.LastTap = None  # type: tuple or None  # (ts, x, y)
        self.Serial = 0  # type: int  # 每次触控事件递增，供延迟释放守卫辨认是否有新事件
        self.PendingReleaseSerial = None  # type: int or None

    def HasTouches(self):  # type: () -> bool
        return bool(self.Touches)

    def OnDown(self, touch_id, x, y):
        now = self.Clock()
        self.Serial += 1
        self.PendingReleaseSerial = None
        self.Prune(now)
        self.Touches[touch_id] = [x, y, now]
        if len(self.Touches) == 1 and not self.Active:
            self.TapStart = (touch_id, x, y)
            self.TapMoved = False
            self.Canvas.BeginPan()
        elif not self.Active and len(self.Touches) >= 2:
            self.TapStart = None
            self.TapMoved = True
            self.Canvas.EndPan()
            self.__TryBegin()

    def OnMove(self, touch_id, x, y):
        now = self.Clock()
        self.Serial += 1
        self.PendingReleaseSerial = None
        if touch_id not in self.Touches and len(self.Touches) >= 4:
            return
        prev = self.Touches.get(touch_id)
        self.Touches[touch_id] = [x, y, now]
        if self.Active:
            if self.Pair is None or self.Pair[0] not in self.Touches or self.Pair[1] not in self.Touches:
                self.__End()
                return
            p0 = self.Touches[self.Pair[0]]
            p1 = self.Touches[self.Pair[1]]
            dist = math.hypot(p0[0] - p1[0], p0[1] - p1[1])
            if self.StartDist > 0.0 and dist >= 4.0:
                mid = ((p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5)
                self.Canvas.UpdateZoomGesture(clamp_scale(self.StartScale * (dist / self.StartDist)), mid)
            return
        if len(self.Touches) >= 2:
            self.TapStart = None
            self.TapMoved = True
            self.Canvas.EndPan()
            self.__TryBegin()
            return
        if prev is None:
            return
        if not self.TapMoved:
            if self.TapStart is not None and self.TapStart[0] == touch_id:
                sx, sy = self.TapStart[1], self.TapStart[2]
                if abs(x - sx) > CLICK_SLOP or abs(y - sy) > CLICK_SLOP:
                    self.TapMoved = True
                    self.LastTap = None
                    self.Canvas.PanBy(x - sx, y - sy)
            return
        self.Canvas.PanBy(x - prev[0], y - prev[1])

    def OnUp(self, touch_id, x, y):
        now = self.Clock()
        self.Serial += 1
        self.PendingReleaseSerial = None
        was_active = self.Active
        self.Touches.pop(touch_id, None)
        if was_active:
            if self.Pair is None or self.Pair[0] not in self.Touches or self.Pair[1] not in self.Touches:
                self.__End()
            self.TapStart = None
            self.TapMoved = True
            self.LastTap = None
            return
        self.Canvas.EndPan()
        tap = self.TapStart
        moved = self.TapMoved
        self.TapStart = None
        if tap is None or tap[0] != touch_id or moved or self.Touches:
            if moved:
                self.LastTap = None
            return
        if abs(x - tap[1]) > CLICK_SLOP or abs(y - tap[2]) > CLICK_SLOP:
            self.LastTap = None
            return
        if self.Canvas.IsDrawing() or self.Canvas.IsZoomActive():
            return
        hit = self.Canvas.TargetAt(x, y)
        if hit is not None:
            self.LastTap = None
            self.Canvas.OnClick(hit[0], hit[1])
            return
        if self.LastTap is not None:
            lt, lx, ly = self.LastTap
            if (now - lt) <= DOUBLE_TAP_TIME and abs(x - lx) <= DOUBLE_TAP_SLOP and abs(y - ly) <= DOUBLE_TAP_SLOP:
                self.LastTap = None
                target = DEFAULT_SCALE if abs(self.Canvas.TargetScale - DEFAULT_SCALE) > 0.08 else DOUBLE_TAP_ZOOM
                self.Canvas.ZoomTo(target, anchor_global=(x, y), animate=True)
                return
        self.LastTap = (now, x, y)

    def OnCancel(self, touch_id=None):
        self.Serial += 1
        self.PendingReleaseSerial = None
        if touch_id is None:
            self.Touches.clear()
            self.TapStart = None
            self.TapMoved = False
            self.Canvas.EndPan()
        else:
            self.Touches.pop(touch_id, None)
            if self.TapStart is not None and self.TapStart[0] == touch_id:
                self.TapStart = None
                self.Canvas.EndPan()
        if self.Active and (self.Pair is None or self.Pair[0] not in self.Touches or self.Pair[1] not in self.Touches):
            self.__End()

    def OnPointerRelease(self):
        """ PointerPressRelease 先于 OnPinchUp 到达：仅登记延迟兜底序号、不立刻吞掉待派发的 OnPinchUp """
        if self.Touches:
            self.PendingReleaseSerial = self.Serial
            if len(self.Touches) <= 1:
                self.Canvas.EndPan()

    def Prune(self, now=None):
        if self.PendingReleaseSerial is not None:
            pending = self.PendingReleaseSerial
            self.PendingReleaseSerial = None
            if pending == self.Serial and len(self.Touches) <= 1:
                self.OnCancel(None)
                return
        if not self.Touches:
            return
        now = self.Clock() if now is None else now
        stale = [tid for tid, entry in self.Touches.items() if (now - entry[2]) > PINCH_TIMEOUT]
        for tid in stale:
            self.Touches.pop(tid, None)
            if self.TapStart is not None and self.TapStart[0] == tid:
                self.TapStart = None
                self.Canvas.EndPan()
        if self.Active and (self.Pair is None or self.Pair[0] not in self.Touches or self.Pair[1] not in self.Touches):
            self.__End()

    def __TryBegin(self):
        ids = list(self.Touches.keys())
        best_pair = None
        best_dist = 0.0
        for i in range(len(ids)):
            p0 = self.Touches[ids[i]]
            for j in range(i + 1, len(ids)):
                p1 = self.Touches[ids[j]]
                dist = math.hypot(p0[0] - p1[0], p0[1] - p1[1])
                if dist > best_dist:
                    best_dist = dist
                    best_pair = (ids[i], ids[j])
        if best_pair is None or best_dist < PINCH_MIN_DIST:
            return
        self.Active = True
        self.Pair = best_pair
        self.StartDist = best_dist
        self.StartScale = self.Canvas.Scale
        self.TapStart = None
        self.TapMoved = True
        self.LastTap = None
        p0, p1 = self.Touches[best_pair[0]], self.Touches[best_pair[1]]
        mid = ((p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5)
        self.Canvas.BeginZoomGesture(mid)

    def __End(self):
        self.Active = False
        self.Pair = None
        self.StartDist = 0.0
        self.TapStart = None
        self.TapMoved = True
        self.Canvas.EndZoomGesture()
        self.Canvas.ResetDrag()


def _hits(rect, area):  # type: (tuple, tuple) -> bool
    """ rect (x, y, 宽, 高) 和 area (左, 上, 右, 下) 有没有交 """
    return rect[0] < area[2] and rect[0] + rect[2] > area[0] and rect[1] < area[3] and rect[1] + rect[3] > area[1]


def _grow(area, view, ratio):  # type: (tuple, tuple, float) -> tuple
    dx, dy = view[0] * ratio, view[1] * ratio
    return area[0] - dx, area[1] - dy, area[2] + dx, area[3] + dy


class Scene(object):
    """
    一版画面：Cells [CellSpec 或 LazyCell]（第一格总是根）、WsFrames [(x, y)]、IngFrames [((x, y), (w, h))]、Lines [(x, y, w, h)]、
    Size 画布大小、CellSize 一格多大、WsSize 工作方块的框多大
    """
    __slots__ = ("Cells", "WsFrames", "IngFrames", "Lines", "Size", "CellSize", "WsSize", "PosMap")

    def __init__(self, size=(0, 0), cell=20, ws=24):
        self.Cells = []  # type: list
        self.WsFrames = []  # type: list
        self.IngFrames = []  # type: list
        self.Lines = []  # type: list
        self.Size = (int(size[0]), int(size[1]))
        self.CellSize = int(cell)
        self.WsSize = int(ws)
        self.PosMap = None  # type: dict or None

    def Positions(self):  # type: () -> dict
        """ {target: 位置}（第一次要时建好，之后不变：画面建好就不再改）"""
        if self.PosMap is None:
            self.PosMap = dict((spec.Target, spec.Pos) for spec in self.Cells)
        return self.PosMap

    def Count(self, kind):  # type: (str) -> int
        if kind == KIND_CELL:
            return len(self.Cells)
        if kind == KIND_WS:
            return len(self.WsFrames)
        if kind == KIND_ING:
            return len(self.IngFrames)
        return len(self.Lines)

    def Rect(self, kind, index):  # type: (str, int) -> tuple
        """ 第 index 个东西的矩形 (x, y, 宽, 高) """
        if kind == KIND_CELL:
            pos = self.Cells[index].Pos
            return pos[0], pos[1], self.CellSize, self.CellSize
        if kind == KIND_WS:
            pos = self.WsFrames[index]
            return pos[0], pos[1], self.WsSize, self.WsSize
        if kind == KIND_ING:
            pos, size = self.IngFrames[index]
            return pos[0], pos[1], size[0], size[1]
        return self.Lines[index]


class TreeShape(object):
    """ 框、连线：位置、大小、显隐各记着上次写的，没变不碰引擎；显隐不当场刷新（画布这一批分完控件 flush 一次）"""
    __slots__ = ("Control", "Screen", "Pos", "Size", "Shown", "Fresh")

    def __init__(self, control, screen=None):
        self.Control = control
        self.Screen = screen
        self.Pos = None  # type: tuple or None
        self.Size = None  # type: tuple or None
        self.Shown = True  # 刚建出来是亮着的（模板没写 visible）
        self.Fresh = False  # 建出来就藏着、还没亮过（第一次亮的那一帧要 UpdateScreen）

    def Apply(self, pos, size=None):
        pos = (int(pos[0]), int(pos[1]))
        if pos != self.Pos:
            self.Control.SetPosition(pos)
            self.Pos = pos
        if size is not None:
            size = (int(size[0]), int(size[1]))
            if size != self.Size:
                set_size(self.Control, size)
                self.Size = size
                mark_dirty(self.Screen)
        self.Show(True)

    def Show(self, on):
        on = bool(on)
        if on != self.Shown:
            show_later(self.Control, on, self.Screen)
            self.Shown = on


class TreeCanvas(object):
    """ on_click(target, cell)：点了画布上的一格；on_zoom(scale, started)：缩放倍率变化或开始缩放时通知控制器 """

    def __init__(self, screen, on_click, on_zoom=None):
        self.Screen = screen
        self.OnClick = on_click
        self.OnZoom = on_zoom
        get = screen.GetBaseUIControl
        self.Window = get(TreePath.Window)
        self.Cut = get(TreePath.Cut)
        self.Drag = get(TreePath.DragPanel)
        self.CanvasControl = get(TreePath.Canvas)
        self.Input = self.CanvasControl.asInputPanel() if self.CanvasControl is not None else None
        self.Content = get(TreePath.Content)
        self.Busy = get(TreePath.Busy)
        self.PinchBg = get(TreePath.PinchBg)
        self.Parents = {KIND_CELL: get(TreePath.Cells), KIND_WS: get(TreePath.Frames), KIND_ING: get(TreePath.Frames),
                        KIND_LINE: get(TreePath.Lines)}
        self.Pools = dict((kind, []) for kind in KINDS)  # 建过的全部（TreeCell / TreeShape），只增不减
        self.Buckets = dict((kind, []) for kind in KINDS)
        self.Live = dict((kind, {}) for kind in KINDS)  # 画面里第几个 -> 池里第几个
        self.Owner = dict((kind, {}) for kind in KINDS)  # 池里第几个 -> 画面里第几个（None 是空着）
        self.Free = dict((kind, []) for kind in KINDS)  # 池里空着的（下标）
        self.Released = []  # type: list  # 收回了、还亮着的 (种类, 池里第几个)：分控件那一步结束时没再用上的藏起来
        self.Scene = None  # type: Scene or None  # 正在显示的那一版
        self.Pending = None  # type: Scene or None  # 正在建索引的那一版
        self.Index = None  # type: dict or None  # 正在显示的那一版的空间索引：(格 x, 格 y) -> [(种类, 第几个)]
        self.Building = None  # type: list or None  # [索引, 第几种, 第几个]：Pending 的索引建到哪了
        self.Anchor = None  # type: tuple or None  # (锚点 target, 它在视口里的位置, 根在视口里的位置)：画完按它摆视野
        self.First = False  # type: bool  # 刚换了一版，视口里的还没写完
        self.FirstLeft = 0  # type: int
        self.FirstTotal = 0  # type: int
        self.Synced = None  # type: tuple or None  # 上次分完控件时的（拖拽偏移, (视口, 画布, 居中偏移, 倍率)）
        self.Retry = {}  # type: dict  # (种类, 画面里第几个) -> 写过几次：子控件没取到、下一帧再写一遍
        self.Warned = set()  # type: set
        self.Warmed = False  # type: bool  # 解算期间预先建的已经够数了（之后不再量视口）
        self.Hidden = False  # type: bool
        self.BusyShown = False  # type: bool  # 「绘制中」亮着没有
        self.Scale = DEFAULT_SCALE  # type: float  # 当前画布缩放倍率
        self.TargetScale = DEFAULT_SCALE  # type: float  # 动画目标缩放倍率
        self.ZoomAnchor = None  # type: tuple or None  # (逻辑 x, 逻辑 y, 视口局部 x, 视口局部 y)
        self.GestureActive = False  # type: bool  # 连续缩放手势（双指捏合）进行中
        self.ZoomHoldFrames = 0  # type: int  # 缩放结束后的冻结冷却帧
        self.__HoldDelta = (0.0, 0.0)  # type: tuple
        self.ZoomSerial = 0  # type: int  # 每次缩放递增，用于拦截手势抬手误点格子
        self.ZoomStale = set()  # type: set  # 缩放期视口外暂隐/跳过更新的 (kind, item)
        self.__ScaleDirty = False  # type: bool
        self.__PendingDelta = None  # type: tuple or None  # 留待本帧 flush() 后立即写入的拖拽偏移
        self.__PanPos = None  # type: list or None  # 单指/PC 格子平移的浮点累加器，防慢拖丢亚像素位移
        self.__CellDrag = None  # type: list or None  # PC 态按在格子上起拖：[起点x, 起点y, 上帧x, 上帧y, 已超过阈值, 按住中]
        self.__TouchSerial = 0  # type: int  # 每次格子 Down/Up/Cancel 递增，供 ResetDrag 延迟清理守卫
        self.__ReleaseTouchSerial = None  # type: int or None
        self.TouchMode = _is_touch()  # type: bool
        self.Pinch = TouchPinchTracker(self)
        self.Inner = (0, 0)  # type: tuple  # canvas 的大小 I
        self.Outer = (0, 0)  # type: tuple  # dragpanel 的大小 D = 2I − V
        self.Shift = (0, 0)  # type: tuple  # 画布比视口小时 content 的居中偏移
        self.View = (0, 0)  # type: tuple  # 视口大小 V
        self.Side = 0  # type: int  # 右侧汇总栏占掉的宽（连同它和视口之间的空）
        self.Wanted = None  # type: tuple or None  # 要写的拖拽偏移（改完大小后再写几帧）
        self.WantedFrames = 0  # type: int
        self.Selected = None  # type: tuple or None
        self.Touch = None  # type: tuple or None  # 按下时 (池序号, x, y, 拖拽偏移, ZoomSerial)
        self.__Ready = None not in (self.Cut, self.Drag, self.Input, self.Content) and None not in self.Parents.values()
        if not self.__Ready:
            logger.error("[MEI/tree] 配方树的画布控件不全，画不了")
        else:
            self.__InitPinch()

    def __InitPinch(self):
        if self.PinchBg is None:
            return
        for idx, pad_name in enumerate(TreeConst.PinchPads):
            control = self.Screen.GetBaseUIControl(TreePath.PinchPad.format(pad_name))
            if control is None:
                continue
            button = control.asButton()
            if button is None:
                continue
            button.AddTouchEventParams({"isSwallow": True, "pad": idx})
            button.SetButtonTouchDownCallback(self.OnPinchDown)
            button.SetButtonTouchUpCallback(self.OnPinchUp)
            move_cb = getattr(button, "SetButtonTouchMoveCallback", None)
            if move_cb is not None:
                move_cb(self.OnPinchMove)
            cancel_cb = getattr(button, "SetButtonTouchCancelCallback", None)
            if cancel_cb is not None:
                cancel_cb(self.OnPinchCancel)
            exit_cb = getattr(button, "SetButtonScreenExitCallback", None)
            if exit_cb is not None:
                exit_cb(self.OnPinchCancel)
        show_later(self.PinchBg, self.TouchMode, self.Screen)

    def SetTouchMode(self, on):  # type: (bool) -> None
        """ 切换触屏捕获层显隐（PC 隐藏保留原生拖拽，触屏显示由 pinch_bg 统一处理平移/捏合/点格）"""
        on = bool(on)
        if on == self.TouchMode:
            return
        self.TouchMode = on
        if not on:
            self.Pinch.OnCancel(None)
        if self.PinchBg is not None:
            show_later(self.PinchBg, on, self.Screen)

    def BeginPan(self):
        """ 触屏单指开始拖动：用当前偏移初始化浮点累加器 """
        if not self.__Ready or self.Scene is None:
            self.__PanPos = None
            return
        cur = self.__Delta()
        self.__PanPos = [cur[0], cur[1]]
        self.Wanted = None
        self.WantedFrames = 0

    def PanBy(self, dx, dy):  # type: (float, float) -> None
        """ 触屏单指拖动增量：浮点累加后夹在 [0, I - V] 并写 SetOffsetDelta """
        if not self.__Ready or self.Scene is None or self.Input is None:
            return
        if self.__PanPos is None:
            cur = self.__Delta()
            self.__PanPos = [cur[0], cur[1]]
        max_x = float(max(0, self.Inner[0] - self.View[0]))
        max_y = float(max(0, self.Inner[1] - self.View[1]))
        nx = max(0.0, min(max_x, self.__PanPos[0] + float(dx)))
        ny = max(0.0, min(max_y, self.__PanPos[1] + float(dy)))
        self.__PanPos[0], self.__PanPos[1] = nx, ny
        self.Wanted = None
        self.WantedFrames = 0
        self.Input.SetOffsetDelta((int(round(nx)), int(round(ny))))

    def EndPan(self):
        self.__PanPos = None

    def TargetAt(self, gx, gy):  # type: (float, float) -> tuple or None
        """ 按全局 UI 坐标查当前画面命中的格子：(target, TreeCell 或 None)；未命中返回 None """
        if self.Scene is None or self.Index is None or self.Cut is None:
            return None
        try:
            cx, cy = self.Cut.GetGlobalPosition()
        except Exception:  # noqa
            return None
        sx, sy = float(gx) - float(cx), float(gy) - float(cy)
        if not (0.0 <= sx <= self.View[0] and 0.0 <= sy <= self.View[1]):
            return None
        px, py = self.__ToLogical((sx, sy))
        bucket = self.Index.get((int(px) // TILE, int(py) // TILE))
        if not bucket:
            return None
        cell_size = self.Scene.CellSize
        cells = self.Scene.Cells
        for kind, item in bucket:
            if kind != KIND_CELL:
                continue
            entry = cells[item]
            ex, ey = entry.Pos
            if ex <= px <= ex + cell_size and ey <= py <= ey + cell_size:
                return entry.Target, self.CellOf(entry.Target)
        return None

    # 画
# ======================================================================================================================
    def Draw(self, scene, anchor=None):  # type: (Scene, any) -> None
        """
        排一版画面：先分帧建索引（旧的那一版照常显示），建好换上、把视口里的写完再显示。anchor 是要摆回原处的那一格的
        target（找不到退回根）；还没画过时根摆在视口上方正中
        """
        if not self.__Ready:
            return
        self.Anchor = self.__Capture(anchor)
        self.Pending = scene
        self.Building = [{}, 0, 0]

    def IsDrawing(self):  # type: () -> bool
        """ 正在换新的一版（建索引、写视口里的那些）：这时点格子不算（池里的控件可能还是旧的那一版）"""
        return self.Building is not None or self.First

    def IsZoomActive(self):  # type: () -> bool
        """ 活跃缩放期（动画插值中或连续手势中，不含被动冷却帧）：用于拦截误点格子 """
        return self.GestureActive or abs(self.TargetScale - self.Scale) > SCALE_EPS or self.__ScaleDirty

    def IsZooming(self):  # type: () -> bool
        """ 缩放动画、连续手势或缩放冷却帧期间返回 True（冻结新建/回收）"""
        return self.IsZoomActive() or self.ZoomHoldFrames > 0

    def CellPixelSize(self):  # type: () -> int
        base = self.Scene.CellSize if self.Scene is not None else 20
        return max(1, int(round(base * self.Scale)))

    def ZoomPercent(self):  # type: () -> int
        return int(round(self.Scale * 100.0))

    def ResetZoom(self):
        """ 重置缩放到 1.0x（新开树 / 以它为根 / 返回时调用）"""
        changed = abs(self.Scale - DEFAULT_SCALE) > SCALE_EPS or abs(self.TargetScale - DEFAULT_SCALE) > SCALE_EPS
        self.Scale = DEFAULT_SCALE
        self.TargetScale = DEFAULT_SCALE
        self.ZoomAnchor = None
        self.GestureActive = False
        self.ZoomHoldFrames = 0
        self.__ScaleDirty = False
        self.ZoomStale.clear()
        self.__StopCellDrag()
        self.Touch = None
        self.Pinch.OnCancel(None)
        if changed:
            self.__NotifyZoom(started=False)

    def ZoomBy(self, factor, anchor_global=None, animate=True):  # type: (float, tuple, bool) -> None
        """ 按倍率因子缩放（滚轮 / 按钮）；经过 1.0 ± ZOOM_SNAP_EPS 时自动吸附 1.0 """
        if not self.__Ready or self.Scene is None:
            return
        base = self.TargetScale if animate else self.Scale
        target = clamp_scale(base * float(factor))
        if abs(target - DEFAULT_SCALE) <= ZOOM_SNAP_EPS and abs(base - DEFAULT_SCALE) > ZOOM_SNAP_EPS:
            target = DEFAULT_SCALE
        self.ZoomTo(target, anchor_global=anchor_global, animate=animate)

    def ZoomTo(self, target_scale, anchor_global=None, animate=True):  # type: (float, tuple, bool) -> None
        """ 缩放到目标倍率，以 anchor_global（全局 UI 坐标；None 或越出视口则以视口中心）为锚 """
        if not self.__Ready or self.Scene is None or self.IsDrawing():
            return
        target = clamp_scale(target_scale)
        if abs(target - self.TargetScale) <= SCALE_EPS and abs(target - self.Scale) <= SCALE_EPS:
            return
        local = self.__LocalAnchor(anchor_global)
        if self.ZoomAnchor is None or abs(local[0] - self.ZoomAnchor[2]) > 2.0 or abs(local[1] - self.ZoomAnchor[3]) > 2.0:
            px, py = self.__ToLogical(local)
            self.ZoomAnchor = (px, py, local[0], local[1])
        was_zooming = self.IsZooming()
        self.ZoomSerial += 1
        self.TargetScale = target
        self.ZoomHoldFrames = ZOOM_HOLD_FRAMES
        self.__HoldDelta = self.__Delta()
        if not animate:
            self.Scale = target
            self.__ScaleDirty = False
            self.__Resize(self.Scene, self.__ViewSize())
            delta = self.__AnchorDelta(self.ZoomAnchor)
            self.__CommitTransform(delta, notify_started=True)
            self.ZoomAnchor = None
            return
        self.__ScaleDirty = True
        if not was_zooming:
            self.__NotifyZoom(started=True)

    def BeginZoomGesture(self, anchor_global):  # type: (tuple) -> None
        """ 开始连续缩放手势（双指捏合）：锁定浮点锚点并中止原生单指拖拽 """
        if not self.__Ready or self.Scene is None or self.IsDrawing():
            return
        local = self.__LocalAnchor(anchor_global, clamp_to_view=True)
        px, py = self.__ToLogical(local)
        self.ZoomAnchor = (px, py, local[0], local[1])
        self.GestureActive = True
        self.TargetScale = self.Scale
        self.ZoomHoldFrames = ZOOM_HOLD_FRAMES
        self.__HoldDelta = self.__Delta()
        self.ZoomSerial += 1
        self.__StopCellDrag()
        self.Touch = None
        self.Wanted = None
        self.ResetDrag()
        self.__NotifyZoom(started=True)

    def UpdateZoomGesture(self, scale, anchor_global):  # type: (float, tuple) -> None
        """ 更新连续手势倍率与实时锚点（同帧合并至 Tick 单次 UpdateScreen）"""
        if not self.GestureActive or self.Scene is None:
            return
        new_scale = clamp_scale(scale)
        local = self.__LocalAnchor(anchor_global, clamp_to_view=True)
        if self.ZoomAnchor is None:
            px, py = self.__ToLogical(local)
            self.ZoomAnchor = (px, py, local[0], local[1])
        else:
            self.ZoomAnchor = (self.ZoomAnchor[0], self.ZoomAnchor[1], local[0], local[1])
        self.Scale = new_scale
        self.TargetScale = new_scale
        self.__ScaleDirty = True

    def EndZoomGesture(self):
        """ 结束连续缩放手势：留 1 帧冷却后由 __Sync 分帧补齐新露出边缘 """
        if not self.GestureActive:
            return
        self.GestureActive = False
        self.ZoomSerial += 1
        self.Touch = None
        self.ZoomHoldFrames = 1
        self.__HoldDelta = self.__Delta()
        if not self.__ScaleDirty:
            self.ZoomAnchor = None

    def CancelPinch(self, deferred=False):  # type: (bool) -> None
        if deferred:
            self.Pinch.OnPointerRelease()
        else:
            self.Pinch.OnCancel(None)

    def __NotifyZoom(self, started=False):
        if self.OnZoom is not None:
            try:
                self.OnZoom(self.Scale, started)
            except Exception as e:  # noqa
                logger.error("[MEI/tree] 缩放回调出错: {}".format(error_text(e)))

    def Tick(self, budget_ms):  # type: (float) -> bool
        """ 每帧：建索引 / 推进平滑缩放 / 推进 PC 格子起拖 / 给视口附近分控件（限时），补写拖拽偏移。新的一版画完了返回 True（只在画完的那一帧）"""
        self.Pinch.Prune()
        if self.__ReleaseTouchSerial is not None:
            if self.__TouchSerial == self.__ReleaseTouchSerial:
                self.__StopCellDrag()
                self.Touch = None
            self.__ReleaseTouchSerial = None
        self.__StepCellDrag()
        self.__KeepView()
        if not self.__Ready:
            return False
        hidden = self.Building is not None or self.First
        deadline = time.time() + max(budget_ms, FIRST_BUDGET_MS if hidden else 0) / 1000.0
        if self.Building is not None:
            if not self.__BuildIndex(deadline):
                self.__Progress()
                return False
            self.__Switch()
        if self.Scene is None:
            return False
        if not self.First and self.__StepZoom():
            return False
        self.__Sync(deadline)
        if not self.First:
            return False
        if self.FirstLeft > 0:
            self.__SetHidden(True)
            self.__Progress()
            return False
        self.First = False
        self.__PendingDelta = None
        self.__SetHidden(False)
        self.__SetBusy(False)
        return True

    def __StepZoom(self):  # type: () -> bool
        """
        推进一帧缩放或处理缩放冷却帧 / 延迟提交的拖拽偏移。
        返回 True 表示本帧处于缩放冻结期，跳过 __Sync 的控件新建与回收
        """
        if self.GestureActive:
            if self.__ScaleDirty:
                self.__ScaleDirty = False
                self.__Resize(self.Scene, self.__ViewSize())
                delta = self.__AnchorDelta(self.ZoomAnchor) if self.ZoomAnchor is not None else self.__Delta()
                self.__CommitTransform(delta, notify_started=False)
            return True
        diff = self.TargetScale - self.Scale
        if abs(diff) > SCALE_EPS or self.__ScaleDirty:
            if abs(diff) <= SCALE_EPS * 2.5:
                self.Scale = self.TargetScale
            else:
                self.Scale = clamp_scale(self.Scale + diff * ZOOM_EASE)
            self.__ScaleDirty = False
            self.__Resize(self.Scene, self.__ViewSize())
            delta = self.__AnchorDelta(self.ZoomAnchor) if self.ZoomAnchor is not None else self.__Delta()
            self.__CommitTransform(delta, notify_started=False)
            if abs(self.TargetScale - self.Scale) <= SCALE_EPS:
                self.Scale = self.TargetScale
                self.ZoomAnchor = None
                self.__HoldDelta = self.__Delta()
            return True
        if self.__PendingDelta is not None:
            pending, self.__PendingDelta = self.__PendingDelta, None
            mark_dirty(self.Screen)
            flush()
            self.__ApplyDeltaImmediate(pending)
        if self.ZoomHoldFrames > 0:
            cur = self.__Delta()
            step = adaptive_sync_step(self.Scale)
            if abs(cur[0] - self.__HoldDelta[0]) >= step or abs(cur[1] - self.__HoldDelta[1]) >= step:
                self.ZoomHoldFrames = 0
            else:
                self.ZoomHoldFrames -= 1
                return True
        return False

    def __RescaleLive(self, delta):  # type: (tuple) -> None
        """ 仅对落入当前视口的活跃控件同步位置/尺寸/LOD，移出视口的暂隐并记入 ZoomStale（不新建、不回收）"""
        scene = self.Scene
        scale = self.Scale
        view = self.__Area(delta)
        for kind in KINDS:
            pool = self.Pools[kind]
            for item, slot in self.Live[kind].items():
                target = pool[slot]
                if _hits(scene.Rect(kind, item), view):
                    self.ZoomStale.discard((kind, item))
                    if kind == KIND_CELL:
                        target.ApplyTransform(scale_cell_pos(scene.Cells[item].Pos, scale), scale, scene.CellSize)
                    elif kind == KIND_WS:
                        fx, fy = scene.WsFrames[item]
                        pos, size = scale_frame_rect(fx, fy, scene.WsSize, scene.WsSize, scale)
                        target.Apply(pos, size)
                    elif kind == KIND_ING:
                        (fx, fy), (fw, fh) = scene.IngFrames[item]
                        pos, size = scale_frame_rect(fx, fy, fw, fh, scale)
                        target.Apply(pos, size)
                    else:
                        pos, size = scale_line_rect(scene.Lines[item], scale)
                        target.Apply(pos, size)
                else:
                    self.ZoomStale.add((kind, item))
                    if kind == KIND_CELL:
                        target.SetVisible(False)
                    else:
                        target.Show(False)

    def __CommitTransform(self, delta, notify_started=None):  # type: (tuple, bool or None) -> None
        """ 同帧提交序：SetFullSize(Drag/Canvas) + __RescaleLive + 缩放条更新 -> 单次 UpdateScreen(True) -> SetOffsetDelta(clamped) """
        clamped = self.__ClampDelta(delta)
        self.__PendingDelta = None
        self.__RescaleLive(clamped)
        if notify_started is not None:
            self.__NotifyZoom(started=notify_started)
        mark_dirty(self.Screen)
        flush()
        self.__ApplyDeltaImmediate(clamped)
        self.Synced = None

    def __ApplyDeltaImmediate(self, clamped):  # type: (tuple) -> None
        self.Input.SetOffsetDelta(clamped)
        actual = self.__Delta()
        if abs(actual[0] - clamped[0]) <= 0.5 and abs(actual[1] - clamped[1]) <= 0.5:
            self.Wanted = None
            self.WantedFrames = 0
        else:
            self.Wanted = clamped
            self.WantedFrames = VIEW_FRAMES

    def __BuildIndex(self, deadline):  # type: (float) -> bool
        """ 往 Pending 的索引里加一段（限时），建完返回 True """
        scene, state = self.Pending, self.Building
        tiles = state[0]
        while state[1] < len(KINDS):
            kind = KINDS[state[1]]
            count, index = scene.Count(kind), state[2]
            while index < count:
                x, y, w, h = scene.Rect(kind, index)
                entry = (kind, index)
                for tx in range(int(x) // TILE, int(x + max(w, 1) - 1) // TILE + 1):
                    for ty in range(int(y) // TILE, int(y + max(h, 1) - 1) // TILE + 1):
                        bucket = tiles.get((tx, ty))
                        if bucket is None:
                            tiles[(tx, ty)] = [entry]
                        else:
                            bucket.append(entry)
                index += 1
                if index & 63 == 0 and time.time() >= deadline:
                    state[2] = index
                    return False
            state[1] += 1
            state[2] = 0
        return True

    def __Switch(self):
        """ 索引建好了：换上新的一版、按锚点摆视野，原来分出去的控件全收回（下一步按新的一版重新分）"""
        scene = self.Pending
        self.Scene, self.Index = scene, self.Building[0]
        self.Pending, self.Building = None, None
        self.Retry = {}
        self.ZoomStale.clear()
        self.ZoomAnchor = None
        self.__ScaleDirty = False
        self.__PendingDelta = None
        self.__StopCellDrag()
        self.Touch = None
        self.__Fit(scene)
        for kind in KINDS:
            owner = self.Owner[kind]
            for slot in self.Live[kind].values():
                owner[slot] = None
                self.Free[kind].append(slot)
                self.Released.append((kind, slot))
            self.Live[kind] = {}
        self.First = True
        self.FirstTotal = self.FirstLeft = 0
        self.Synced = None

    def __Progress(self):
        if self.Busy is None:
            return
        self.__SetBusy(True)
        if self.Building is not None:
            done = sum(self.Pending.Count(kind) for kind in KINDS[:self.Building[1]]) + self.Building[2]
            total = sum(self.Pending.Count(kind) for kind in KINDS)
        else:
            done, total = self.FirstTotal - self.FirstLeft, self.FirstTotal
        self.Busy.asLabel().SetText(native_str(TreeText.Drawing.format(done, total)))

    # 只给视口附近的东西分控件
# ======================================================================================================================
    def __Area(self, delta):  # type: (tuple) -> tuple
        """ 视口现在看到的是 1.0x 逻辑画布上的哪一块 (左, 上, 右, 下) """
        scale = self.Scale
        left = (self.Inner[0] - self.View[0] - delta[0] - self.Shift[0]) / scale
        top = (self.Inner[1] - self.View[1] - delta[1] - self.Shift[1]) / scale
        return left, top, left + self.View[0] / scale, top + self.View[1] / scale

    def __Query(self, area):  # type: (tuple) -> set
        found = set()
        tiles = self.Index
        for tx in range(int(area[0]) // TILE, int(area[2]) // TILE + 1):
            for ty in range(int(area[1]) // TILE, int(area[3]) // TILE + 1):
                bucket = tiles.get((tx, ty))
                if bucket:
                    found.update(bucket)
        return found

    def __Sync(self, deadline):  # type: (float) -> None
        scene = self.Scene
        scale = self.Scale
        delta = self.Wanted if self.Wanted is not None else self.__Delta()
        frame = (self.View, self.Inner, self.Shift, scale)
        step = adaptive_sync_step(scale)
        if self.Synced is not None and not self.Retry and not self.ZoomStale and self.Synced[1] == frame \
                and abs(delta[0] - self.Synced[0][0]) < step and abs(delta[1] - self.Synced[0][1]) < step:
            return  # 没怎么动：外面那一圈够用
        view = self.__Area(delta)
        view_logical = (view[2] - view[0], view[3] - view[1])
        want = _grow(view, view_logical, adaptive_prefetch(scale))
        keep = _grow(view, view_logical, adaptive_keep(scale))
        # 离得太远的（或缩放期已暂隐且不在预取区 want 内的 ZoomStale）收回，避免静止后 ZoomStale 残留导致空转
        released = self.Released
        for kind in KINDS:
            live, owner, free = self.Live[kind], self.Owner[kind], self.Free[kind]
            for item, slot in list(live.items()):
                rect = scene.Rect(kind, item)
                key = (kind, item)
                if not _hits(rect, keep) or (key in self.ZoomStale and not _hits(rect, want)):
                    del live[item]
                    owner[slot] = None
                    free.append(slot)
                    released.append((kind, slot))
                    self.Retry.pop(key, None)
                    self.ZoomStale.discard(key)
        # 要画的：视口里的在前、外面一圈在后；同一圈里格子在前。子控件上次没取到的（Retry）或缩放期暂隐的（ZoomStale）补写一遍
        near, around = [], []
        found = self.__Query(want)
        for key in [key for key in self.Retry if key not in found]:
            del self.Retry[key]  # 已经不在附近了：等它再进来时整格重写
        for kind, item in found:
            if item in self.Live[kind] and (kind, item) not in self.Retry and (kind, item) not in self.ZoomStale:
                continue
            rect = scene.Rect(kind, item)
            if _hits(rect, view):
                near.append((KINDS.index(kind), item, kind))
            elif _hits(rect, want):
                around.append((KINDS.index(kind), item, kind))
        near.sort()
        around.sort()
        if self.First and not self.FirstTotal:
            self.FirstTotal = len(near)
        refresh, stopped, left, placed = False, False, 0, 0
        for group in (near, around):
            for position, (_, item, kind) in enumerate(group):
                if placed and time.time() >= deadline:  # 每帧至少写一个：预算再紧也画得完
                    stopped = True
                    if group is near:
                        left = len(near) - position
                    break
                try:
                    created = self.__Place(kind, item)
                except Exception as e:  # noqa  一格写坏了不能让整版停住
                    logger.error("[MEI/tree] 画配方树出错: {}".format(error_text(e)))
                    continue
                placed += 1
                refresh = refresh or bool(created)
            if stopped:
                break
        if self.First:
            self.FirstLeft = left
        # 收回了、这一帧没再用上的藏起来：拖动时收回的在视口外面，可下一版画面里同一个位置可能不是它；
        # 换一版时收回的是上一版的，没用上的不藏就一直画在那儿
        for kind, slot in released:
            if self.Owner[kind].get(slot) is None:
                self.__Hide(kind, slot)
        self.Released = []
        if refresh:
            mark_dirty(self.Screen)
        flush()  # 这一批分控件里建的、改了显隐的一起刷新一次（显隐都没当场刷新：拖动时一批进出视口就是一批整屏重排）
        self.Synced = None if stopped else (delta, frame)

    def __Place(self, kind, item):  # type: (str, int) -> bool or None
        """ 给画面里第 item 个分一个控件并写上；建了新控件（或第一次亮出建好藏着的）给 True，分不到给 None """
        live = self.Live[kind]
        slot = live.get(item)
        created = False
        reused_live = slot is not None
        if slot is None:
            free = self.Free[kind]
            if free:
                slot = free.pop()
            else:
                slot = self.__Create(kind)
                if slot is None:
                    return None
                created = True
            live[item] = slot
            self.Owner[kind][slot] = item
        target = self.Pools[kind][slot]
        if getattr(target, "Fresh", False):
            target.Fresh = False
            created = True
        scene = self.Scene
        scale = self.Scale
        key = (kind, item)
        stale = key in self.ZoomStale
        self.ZoomStale.discard(key)
        if kind == KIND_CELL:
            entry = scene.Cells[item]
            pos = scale_cell_pos(entry.Pos, scale)
            if reused_live and stale and key not in self.Retry and target.Target == entry.Target:
                target.ApplyTransform(pos, scale, scene.CellSize)
            else:
                spec = entry.Spec()
                spec.Selected = spec.Target == self.Selected
                target.Apply(spec, pos=pos, scale=scale, cell_size=scene.CellSize)
            if target.Missed:
                tries = self.Retry.get(key, 0) + 1
                if tries < RETRY_LIMIT:
                    self.Retry[key] = tries
                else:
                    self.Retry.pop(key, None)
            else:
                self.Retry.pop(key, None)
        elif kind == KIND_WS:
            fx, fy = scene.WsFrames[item]
            pos, size = scale_frame_rect(fx, fy, scene.WsSize, scene.WsSize, scale)
            target.Apply(pos, size)
        elif kind == KIND_ING:
            (fx, fy), (fw, fh) = scene.IngFrames[item]
            pos, size = scale_frame_rect(fx, fy, fw, fh, scale)
            target.Apply(pos, size)
        else:
            pos, size = scale_line_rect(scene.Lines[item], scale)
            target.Apply(pos, size)
        return created

    def __Hide(self, kind, slot):
        target = self.Pools[kind][slot]
        if kind == KIND_CELL:
            target.Hide()
        else:
            target.Show(False)

    def __Create(self, kind):  # type: (str) -> int or None
        """ 建一个控件放进池里（挂在当前的桶里，桶满了先建下一个桶）；池满了、建不出给 None """
        pool = self.Pools[kind]
        index = len(pool)
        number = index // BUCKET_SIZE
        if number >= MAX_BUCKETS:
            if kind not in self.Warned:
                self.Warned.add(kind)
                logger.warn("[MEI/tree] 视口附近的{}超过 {} 个，多出来的不画".format(kind, BUCKET_SIZE * MAX_BUCKETS))
            return None
        buckets = self.Buckets[kind]
        while len(buckets) <= number:
            name = "{}b{}".format(PREFIX[kind], len(buckets))
            bucket = self.Screen.CreateChildControl(TreeConst.BucketDef, name, self.Parents[kind], False)
            if bucket is None:
                raise RuntimeError("建不出 {}（{}）".format(name, TreeConst.BucketDef))
            buckets.append(bucket)
        name = "{}{}".format(PREFIX[kind], index)
        control = self.Screen.CreateChildControl(DEFS[kind], name, buckets[number], False)
        if control is None:
            raise RuntimeError("建不出 {}（{}）".format(name, DEFS[kind]))
        if kind == KIND_CELL:
            item = TreeCell(self.Screen, control, index)
            item.Prime()
            self.__Bind(item)
        else:
            item = TreeShape(control, self.Screen)
        pool.append(item)
        self.Owner[kind][index] = None
        return index

    def Warm(self, budget_ms=WARM_BUDGET_MS):  # type: (float) -> None
        """
        解算的那几帧顺手建一批控件藏着（视口大概放得下多少就建多少），画的时候只剩写。正在换一版画面时不建（那时自己会建）
        """
        if not self.__Ready or self.Warmed or self.Building is not None or self.First:
            return
        view = self.__ViewSize()
        cells = (view[0] // 20 + 1) * (view[1] // 44 + 1)
        targets = {KIND_CELL: cells, KIND_LINE: cells, KIND_WS: cells // 3 + 1, KIND_ING: cells // 3 + 1}
        if all(len(self.Pools[kind]) >= targets[kind] for kind in KINDS):
            self.Warmed = True
            return
        deadline = time.time() + budget_ms / 1000.0
        created = False
        for kind in KINDS:
            while len(self.Pools[kind]) < targets[kind] and time.time() < deadline:
                try:
                    slot = self.__Create(kind)
                except Exception as e:  # noqa
                    logger.error("[MEI/tree] 预先建配方树的控件出错: {}".format(error_text(e)))
                    return
                if slot is None:
                    break
                self.__Hide(kind, slot)
                self.Pools[kind][slot].Fresh = True
                self.Free[kind].append(slot)
                created = True
        if created:
            mark_dirty(self.Screen)
            flush()

    def __SetHidden(self, hidden):
        """ 整块画布藏不藏（视口里的还没写完时藏）；「绘制中」另由 __SetBusy 管 """
        if self.Hidden == hidden:
            return
        self.Hidden = hidden
        show_later(self.Content, not hidden, self.Screen)

    def __SetBusy(self, shown):
        if self.BusyShown == shown or self.Busy is None:
            return
        self.BusyShown = shown
        show_later(self.Busy, shown, self.Screen)

    # 视野
# ======================================================================================================================
    def __ViewSize(self):  # type: () -> tuple
        """ 视口多大：高读 cut，宽按窗口减去边距与汇总栏算（刚改过 cut 的宽，这一帧读回来的可能还是旧的）"""
        try:
            size = self.Cut.GetSize()
            width, height = int(size[0]), int(size[1])
        except Exception:  # noqa
            return self.View
        if self.Window is not None:
            try:
                width = int(self.Window.GetSize()[0]) - CUT_MARGIN - self.Side
            except Exception:  # noqa
                pass
        return max(1, width), height

    def __Delta(self):  # type: () -> tuple
        try:
            delta = self.Input.GetOffsetDelta()
            return float(delta[0]), float(delta[1])
        except Exception:  # noqa
            return 0.0, 0.0

    def ScreenPos(self, target):  # type: (any) -> tuple or None
        """ 这一格现在在视口里的哪儿（左上角）；不在当前画面里给 None """
        if self.Scene is None:
            return None
        pos = self.Scene.Positions().get(target)
        if pos is None:
            return None
        delta = self.__Delta()
        scale = self.Scale
        return tuple(pos[axis] * scale + self.Shift[axis] + delta[axis] + self.View[axis] - self.Inner[axis]
                     for axis in (0, 1))

    def __LocalAnchor(self, anchor_global, clamp_to_view=False):  # type: (tuple, bool) -> tuple
        """ 全局 UI 坐标换算为视口局部坐标；空或越出视口时退回视口中心（或夹边）"""
        center = (self.View[0] * 0.5, self.View[1] * 0.5)
        if anchor_global is None or self.Cut is None:
            return center
        try:
            cx, cy = self.Cut.GetGlobalPosition()
        except Exception:  # noqa
            return center
        sx = float(anchor_global[0]) - float(cx)
        sy = float(anchor_global[1]) - float(cy)
        if clamp_to_view:
            return max(0.0, min(float(self.View[0]), sx)), max(0.0, min(float(self.View[1]), sy))
        if 0.0 <= sx <= self.View[0] and 0.0 <= sy <= self.View[1]:
            return sx, sy
        return center

    def __ToLogical(self, local):  # type: (tuple) -> tuple
        """ 视口局部坐标 -> 1.0x 逻辑画布坐标 """
        delta = self.Wanted if self.Wanted is not None else self.__Delta()
        scale = self.Scale
        return ((self.Inner[0] - self.View[0] - delta[0] - self.Shift[0] + local[0]) / scale,
                (self.Inner[1] - self.View[1] - delta[1] - self.Shift[1] + local[1]) / scale)

    def __AnchorDelta(self, anchor):  # type: (tuple) -> tuple
        """ 由锁定的浮点锚点 (px, py, sx, sy) 反算当前倍率下的拖拽偏移 """
        px, py, sx, sy = anchor
        scale = self.Scale
        return (self.Inner[0] - self.View[0] - self.Shift[0] + sx - px * scale,
                self.Inner[1] - self.View[1] - self.Shift[1] + sy - py * scale)

    def __ScaledSize(self, scene):  # type: (Scene) -> tuple
        return max(1, int(round(scene.Size[0] * self.Scale))), max(1, int(round(scene.Size[1] * self.Scale)))

    def __ClampDelta(self, delta):  # type: (tuple) -> tuple
        return tuple(max(0, min(self.Inner[axis] - self.View[axis], int(round(delta[axis])))) for axis in (0, 1))

    def HasTarget(self, target):  # type: (any) -> bool
        """ 这一格在正在显示的那一版里吗（不管它现在有没有分到控件）"""
        return self.Scene is not None and target in self.Scene.Positions()

    def GlobalPos(self, target):  # type: (any) -> tuple or None
        """ 这一格的全局位置（左上角）：分到了控件读控件的，没分到（在视口外）按视口的位置算；不在画面里给 None """
        cell = self.CellOf(target)
        if cell is not None and cell.Control is not None and getattr(cell, "Scale", 1.0) == self.Scale:
            try:
                return tuple(cell.Control.GetGlobalPosition())
            except Exception:  # noqa
                pass
        pos = self.ScreenPos(target)
        if pos is None:
            return None
        try:
            x, y = self.Cut.GetGlobalPosition()
        except Exception:  # noqa
            return None
        return x + pos[0], y + pos[1]

    def __Capture(self, anchor):  # type: (any) -> tuple or None
        """ 重画之前记下锚点那一格、根（画面里第一格总是根）现在在视口里的位置 """
        if self.Scene is None or not self.Scene.Cells:
            return None
        root = self.Scene.Cells[0].Target
        return anchor, (self.ScreenPos(anchor) if anchor is not None else None), self.ScreenPos(root)

    def __Resize(self, scene, view):  # type: (Scene, tuple) -> None
        """ 按缩放后画布大小与视口设 dragpanel / canvas 的大小、content 的居中偏移 """
        self.View = view
        width, height = self.__ScaledSize(scene)
        inner = (max(view[0], width), max(view[1], height))
        self.Inner = inner
        self.Shift = ((inner[0] - width) // 2 if width < view[0] else 0, (inner[1] - height) // 2 if height < view[1] else 0)
        self.Outer = (2 * inner[0] - view[0], 2 * inner[1] - view[1])
        set_size(self.Drag, self.Outer)
        set_size(self.CanvasControl, inner)
        self.Content.SetPosition(self.Shift)

    def __Fit(self, scene):
        """ 设大小（__Resize），再按锚点算拖拽偏移 """
        view = self.__ViewSize()
        self.__Resize(scene, view)
        inner = self.Inner
        scale = self.Scale
        root = scene.Cells[0] if scene.Cells else None
        if root is None:
            self.SetDelta((0, 0))
            return
        target, screen, root_screen = self.Anchor or (None, None, None)
        pos = scene.Positions().get(target) if target is not None and screen is not None else None
        if pos is None:
            # 锚点那一格这一版里没有了（折叠掉了、换配方后没了）：根摆回它原来的位置；还没画过的摆在视口上方正中
            pos = root.Pos
            screen = root_screen or (view[0] / 2.0 - scene.CellSize * scale / 2.0, 18.0)
        self.SetDelta(tuple(screen[axis] - pos[axis] * scale - self.Shift[axis] - view[axis] + inner[axis]
                            for axis in (0, 1)))

    def SetSide(self, side):  # type: (int) -> None
        """
        右侧汇总栏占掉多宽（展开 / 收起的过渡里每帧调）：视口跟着变窄 / 变宽，视口中心那一点留在新视口的中心 ——
        逻辑中心 p = (I − V/2 − 居中偏移 − d) / k，新的 d = I' − V'/2 − p * k − 居中偏移'。
        cut 的宽写成「父控件 100% − 边距 − 汇总栏」（SetFullSize 跟随父控件）：屏幕尺寸变了照样对
        """
        side = max(0, int(round(side)))
        if not self.__Ready or side == self.Side:
            return
        center = None
        if self.Scene is not None and self.View[0] > 0:
            delta = self.Wanted if self.Wanted is not None else self.__Delta()
            scale = self.Scale
            center = tuple((self.Inner[axis] - self.View[axis] / 2.0 - self.Shift[axis] - delta[axis]) / scale
                           for axis in (0, 1))
        self.Side = side
        self.Cut.SetFullSize("x", {"followType": "parent", "relativeValue": 1.0, "absoluteValue": -(CUT_MARGIN + side)})
        if self.Scene is None:
            return  # 还没有画好的画面：画完 __Fit 按新的视口摆
        self.__Resize(self.Scene, self.__ViewSize())
        if self.ZoomAnchor is not None:
            px, py, sx, sy = self.ZoomAnchor
            self.ZoomAnchor = (px, py, max(0.0, min(float(self.View[0]), sx)), sy)
            self.__ScaleDirty = True
            return
        if center is not None:
            scale = self.Scale
            self.SetDelta(tuple(self.Inner[axis] - self.View[axis] / 2.0 - center[axis] * scale - self.Shift[axis]
                                for axis in (0, 1)))
            if not self.IsDrawing():
                self.__PendingDelta = self.Wanted
                mark_dirty(self.Screen)

    def SetDelta(self, delta):  # type: (tuple) -> None
        """ 写拖拽偏移（夹在 [0, I − V]）；刚改过大小时引擎可能按旧大小夹，之后几帧不对就再写 """
        clamped = self.__ClampDelta(delta)
        self.Wanted = clamped
        self.WantedFrames = VIEW_FRAMES
        self.Input.SetOffsetDelta(clamped)

    def __KeepView(self):
        if self.Wanted is None:
            return
        if self.GestureActive or self.Touch is not None or self.Pinch.HasTouches():
            self.Wanted = None
            self.WantedFrames = 0
            return
        self.WantedFrames -= 1
        current = self.__Delta()
        off = abs(current[0] - self.Wanted[0]) > 0.5 or abs(current[1] - self.Wanted[1]) > 0.5
        if self.WantedFrames <= 0:
            if off:
                self.__Report(current)
            self.Wanted = None
        elif off:
            self.Input.SetOffsetDelta(self.Wanted)

    def __Report(self, current):
        """ 自检：几帧过去拖拽偏移还是对不上（多半是大小没生效、引擎按别的范围夹了），记一行，看日志就知道是哪样 """
        try:
            drag, canvas = tuple(self.Drag.GetSize()), tuple(self.CanvasControl.GetSize())
        except Exception:  # noqa
            drag, canvas = None, None
        logger.warn("[MEI/tree] 拖拽偏移没摆到位：要 {}、读回 {}；视口 {}，dragpanel 设 {} 读回 {}，canvas 设 {} 读回 {}".format(
            self.Wanted, current, self.View, self.Outer, drag, self.Inner, canvas))

    def CenterRoot(self):
        """ 根摆回视口上方正中 """
        if self.Scene is None or not self.Scene.Cells:
            return
        root = self.Scene.Cells[0].Pos
        scale = self.Scale
        target_x = self.View[0] / 2.0 - self.Scene.CellSize * scale / 2.0
        self.SetDelta(tuple(target - root[axis] * scale - self.Shift[axis] - self.View[axis] + self.Inner[axis]
                            for axis, target in ((0, target_x), (1, 18.0))))

    def Scroll(self, dy):  # type: (int) -> None
        """ 滚轮：上下挪 dy 像素（正数往上看）"""
        if self.Scene is None or self.Input is None:
            return
        delta = self.__Delta()
        self.SetDelta((delta[0], delta[1] + dy))

    def ResetDrag(self):
        """
        松手时（PointerPressReleaseClientEvent → ResetDrag）：引擎先发本事件再派发按钮 OnCellUp，
        这里只暂停 PC 格子拖动跟踪并记序号待下一帧 Tick 兜底清残余，绝不同步清掉同帧待派发的 self.Touch 与已拖标记
        """
        drag = self.__CellDrag
        if drag is not None:
            if drag[4]:
                self.EndPan()
            drag[5] = False
        if self.Touch is not None or drag is not None:
            self.__ReleaseTouchSerial = self.__TouchSerial
        if self.Input is not None:
            try:
                self.Input.ResetDrag()
            except Exception:  # noqa
                pass

    def __StepCellDrag(self):
        """ PC 态按在格子上拖出：button 会拦截 input_panel 原生拖拽，这里按每帧光标位移经 PanBy 补齐平滑拖动 """
        drag = self.__CellDrag
        if drag is None or not drag[5]:
            return
        if self.TouchMode or self.Touch is None or self.Scene is None or self.IsDrawing() or self.IsZoomActive():
            self.__StopCellDrag()
            return
        pos = GetCursorPos()
        if pos is None:
            return
        x, y = pos[0], pos[1]
        if x == drag[2] and y == drag[3]:
            return
        if not drag[4]:
            if abs(x - drag[0]) > CLICK_SLOP or abs(y - drag[1]) > CLICK_SLOP:
                drag[4] = True
                self.BeginPan()
                self.PanBy(x - drag[0], y - drag[1])
                drag[2], drag[3] = x, y
            return
        self.PanBy(x - drag[2], y - drag[3])
        drag[2], drag[3] = x, y

    def __StopCellDrag(self):
        drag = self.__CellDrag
        if drag is None:
            return
        self.__CellDrag = None
        if drag[4]:
            self.EndPan()

    # 选中、点击
# ======================================================================================================================
    def Select(self, target):  # type: (any) -> None
        """ 菜单开着的那一格画选中框（换一格只碰新旧两格；没分到控件的等它进视口时按 Selected 画）"""
        if target == self.Selected:
            return
        self.Selected = target
        pool = self.Pools[KIND_CELL]
        for slot in self.Live[KIND_CELL].values():
            cell = pool[slot]
            if cell.Target is not None:
                cell.SetSelected(cell.Target == target)

    def CellOf(self, target):  # type: (any) -> TreeCell or None
        """ 这一格现在分到的格子控件；在视口外、没分到给 None """
        pool = self.Pools[KIND_CELL]
        for slot in self.Live[KIND_CELL].values():
            if pool[slot].Target == target:
                return pool[slot]
        return None

    def __Bind(self, cell):
        button = cell.Button()
        if button is None:
            return
        button.AddTouchEventParams({"isSwallow": False, "pool": cell.Index})
        button.SetButtonTouchDownCallback(self.OnCellDown)
        button.SetButtonTouchUpCallback(self.OnCellUp)
        cancel_cb = getattr(button, "SetButtonTouchCancelCallback", None)
        if cancel_cb is not None:
            cancel_cb(self.OnCellCancel)
        exit_cb = getattr(button, "SetButtonScreenExitCallback", None)
        if exit_cb is not None:
            exit_cb(self.OnCellCancel)

    def OnPinchDown(self, args):
        info = _touch_info(args)
        if info is not None:
            self.Pinch.OnDown(info[0], info[1], info[2])

    def OnPinchMove(self, args):
        info = _touch_info(args)
        if info is not None:
            self.Pinch.OnMove(info[0], info[1], info[2])

    def OnPinchUp(self, args):
        info = _touch_info(args)
        if info is not None:
            self.Pinch.OnUp(info[0], info[1], info[2])

    def OnPinchCancel(self, args):
        info = _touch_info(args)
        self.Pinch.OnCancel(info[0] if info is not None else None)

    def OnCellDown(self, args):
        params = args.get("AddTouchEventParams") or {}
        delta = self.__Delta()
        self.__TouchSerial += 1
        self.__ReleaseTouchSerial = None
        self.Touch = (params.get("pool"), args.get("TouchPosX"), args.get("TouchPosY"), delta, self.ZoomSerial)
        self.__StopCellDrag()
        if not self.TouchMode:
            pos = GetCursorPos()
            if pos is None:
                tx, ty = args.get("TouchPosX"), args.get("TouchPosY")
                if tx is not None and ty is not None:
                    pos = (float(tx), float(ty))
            if pos is not None:
                self.__CellDrag = [pos[0], pos[1], pos[0], pos[1], False, True]

    def OnCellCancel(self, _args=None):
        self.__TouchSerial += 1
        self.__ReleaseTouchSerial = None
        self.__StopCellDrag()
        self.Touch = None

    def OnCellUp(self, args):
        params = args.get("AddTouchEventParams") or {}
        self.__TouchSerial += 1
        self.__ReleaseTouchSerial = None
        dragged = bool(self.__CellDrag is not None and self.__CellDrag[4])
        self.__StopCellDrag()
        down, self.Touch = self.Touch, None
        delta = self.__Delta()
        index = params.get("pool")
        if down is None or down[0] != index or dragged or self.IsDrawing() or down[4] != self.ZoomSerial or self.IsZoomActive():
            return
        x, y = args.get("TouchPosX"), args.get("TouchPosY")
        if None not in (x, y, down[1], down[2]) and (abs(x - down[1]) > CLICK_SLOP or abs(y - down[2]) > CLICK_SLOP):
            return
        if abs(delta[0] - down[3][0]) > CLICK_SLOP or abs(delta[1] - down[3][1]) > CLICK_SLOP:
            return
        pool = self.Pools[KIND_CELL]
        if index is None or not 0 <= index < len(pool) or pool[index].Target is None:
            return
        self.OnClick(pool[index].Target, pool[index])
