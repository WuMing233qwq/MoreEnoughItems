# coding=utf-8

# ----------------------------------------------------------------------
#  texts.py is part of MoreEnoughItems.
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
# 玩家可见、直接写成中文串的文案集中在这里.
#
# 走 .lang 的字(类型名、配方页的说明行这类)不在这里, 一律经 utils/lang.localize 查(CLAUDE.md「界面文字」).
# 集中放是为了改字、改成走 .lang 时都「只改一处」, 调用方一行都不用动.
#
# ⚠ 文本的两个方向都会出事, 靠"统一用哪种字面量"是解不掉的:
#   · 字节串模板 .format(unicode) -> py2 按 ASCII 解码模板 -> UnicodeDecodeError;
#   · 拼出 unicode 递给引擎     -> 引擎不抛不报, 只是安静地取不到东西(引擎结论 §2).
#   ⇒ 本模块的模板用 u"...", 好让 .format(引擎给的 unicode) 安全;
#     **而在递给引擎之前必须经 utils/text.py 的 native_str 收敛成 str**.
#     那才是唯一的规矩 —— 收敛点在边界, 不在字面量.

class RecipeText(object):
    # 查询无结果时的提示. {} 为物品显示名.
    NoRecipesForOutput = u"没有能做出 {} 的配方"
    NoRecipesForInput = u"没有用到 {} 的配方"
    # 配方页顶栏的页码: 查工作站的用途时这个类型的全表还在扫. {} 是页码 (1/37).
    # （点了 + 没成的原因不在这里拼：直接写在顶栏的标题处，挂几秒换回类型名）
    Scanning = u"{} · 扫描中"
    # 配方行动作按钮的悬停文字（星标、置顶两种状态各一句）.
    StarHover = u"收藏这条配方"
    UnstarHover = u"取消收藏"
    PinHover = u"置顶这条配方"
    UnpinHover = u"取消置顶"
    TreeHover = u"查看配方树"


class TransferText(object):
    # 配方行 + 的悬停文字与点了没成时的提示（转移处理器、原版合成格共用）.
    # 「缺少: 铁锭 ×2、木棍 ×1 等 3 样」: {} 是 describe_missing 拼好的那一串.
    Missing = u"§c缺少: {}"
    MissingItem = u"{} ×{}"
    Separator = u"、"
    More = u" 等 {} 样"
    Default = u"§7点击转移这条配方"
    Rejected = u"§7当前界面不收这一条配方"
    Failed = u"§c没能转移这条配方"
    NothingMoved = u"§c没有放进去任何东西"
    Partial = u"§c只放进去了一部分"
    WrongScreen = u"§7当前界面不能转移这一类配方"
    TooBig = u"§7这条配方放不进当前的合成格"
    Unsupported = u"§7这一类配方不能转移"

class ItemText(object):
    # 物品分组面板的悬浮文本. {} 依次为分组名、物品数量.
    GroupHover = u"物品分组: {}\n\n§7包含 {} 物品\n§7单击展开/收起"
    # 悬停文字最后两行（设置「启用显示物品ID」「启用显示物品命名空间」）. {} 是英文 ID / 命名空间.
    # 颜色照 Java 版: 高级提示框的 ID 是深灰 §8; JEI / REI 写模组名是蓝色斜体 §9§o. 开头的 §r 把上一行的格式清掉
    IdLine = u"§r§8{}"
    NamespaceLine = u"§r§9§o{}"

class BookmarkText(object):
    # 收藏栏. Invalid / InvalidRecipe 的 {} 是存下来的物品 id 或配方 Id.
    Invalid = u"§c已失效: {}"
    InvalidRecipe = u"§c配方已失效: {}"
    RecipeLore = u"§7收藏配方"
    TreeLore = u"§7收藏的配方树"
    RecipeIngredient = u"§7配方原料"
    TabLabel = u"{}/{}"
    TabNew = u"新页签"
    TabFull = u"当前页签已满 {} 条"
    TooManyTabs = u"页签已到上限 {} 个"

class TooltipText(object):
    # tooltip 的标题行. Accepts 的 {} 是候选物品种数; AcceptsCut 再加一个实际显示的种数.
    Accepts = u"§7可用以下任一物品（{} 种）"
    AcceptsCut = u"§7可用以下任一物品（{} 种，只显示前 {} 种）"
    # 配方预览: {} 依次为类型名、主产物名.
    Recipe = u"{} §7· §r{}"
    # 多候选格的接受物品: 标题（当前候选完整的悬停文字）下面加的那一行灰色说明.
    AcceptsLore = u"§7接受以下物品: "


class MenuText(object):
    # 触屏二级菜单的按钮文字（两到五个字；「更多」里的按钮按字算宽，操作条上的按钮用 Bar 开头的短字，两三个字）
    Source = u"来源"
    Uses = u"用途"
    Bookmark = u"收藏"
    Unbookmark = u"取消收藏"
    Remove = u"移除"
    OpenRecipe = u"打开配方"
    Close = u"关闭"
    CountDown = u"-1"
    CountUp = u"+1"
    JoinGroup = u"并入上一组"
    LeaveGroup = u"移出分组"
    Fold = u"折叠"
    Unfold = u"展开"
    ExpandRecipe = u"展开"
    CollapseRecipe = u"收起"
    UnfoldGroup = u"展开分组"
    ToList = u"纵向排列"
    ToGrid = u"横向排列"
    RemoveGroup = u"删除整组"
    ConfirmRemoveGroup = u"§c确认删除？"
    MoveUp = u"上移"
    MoveDown = u"下移"
    MoveHead = u"移到组首"
    PrevCandidate = u"上一个"
    NextCandidate = u"下一个"
    RecipeTree = u"配方树"
    OpenTree = u"打开配方树"
    AddRecipe = u"添加配方"
    More = u"更多"
    # 操作条上的短字（按钮等宽、一排最多六个，放不下长字）
    BarOpen = u"打开"


class MenuSectionText(object):
    # 触屏菜单按用途分段，段名写在每段左边，灰字
    Query = u"查询"
    Recipe = u"配方"
    Count = u"数量"
    Multiple = u"倍数"  # 配方收藏的数量是倍数
    Sort = u"排序"
    Group = u"分组"
    View = u"显示"
    Delete = u"删除"
    Candidate = u"候选"
    # 步进器中间的数字：数量、第几个候选（{} 依次为当前、总数）
    CountValue = u"×{}"
    CandidateValue = u"{} / {}"


class MenuKindText(object):
    # 触屏菜单顶栏左边：这是哪种格子
    Item = u"物品"
    Candidates = u"可选物品"
    BookmarkItem = u"收藏 · 物品"
    BookmarkRecipe = u"收藏 · 配方"
    BookmarkTree = u"收藏 · 配方树"
    BookmarkInvalid = u"收藏 · 已失效"
    RecipePart = u"收藏 · 配方原料"  # 展开配方里的原料 / 工具格
    Counted = u"{}  §f{}"  # 收藏格的种类后面跟着数量（{} 依次为种类、「×2」），数量白字


class ModeText(object):
    # 收藏栏顶栏模式按钮的悬停文字（docs/architecture/modes.md）：模式名的颜色照按钮图标（工具金、作弊红），说明一行灰字
    Normal = u"§f默认模式"
    Tool = u"§6工具模式\n§7点击物品后可拖拽至支持的模组"
    Cheat = u"§c作弊模式\n§7点击直接获取物品"


class FilterText(object):
    # 物品栏的筛选与排序菜单（mei_ui/filters/，docs/architecture/modes.md §8）
    Title = u"筛选与排序"
    FilterSection = u"筛选（按下的都要满足）"
    SortSection = u"排序"
    NoSort = u"不排序"
    Ascending = u"升序"
    Descending = u"降序"
    Clear = u"清除"
    Done = u"确定"
    On = u"§b{}"  # 按下的那一项：名字染浅蓝（底图换成按下的样子）
    Mute = u"§7{}"  # 不能点的（不排序时的升 / 降）


class TreeText(object):
    # 配方树（mei_ui/recipe_tree/）。按钮两到四个字，和触屏菜单一样
    # 顶栏
    Minus = u"-"
    Plus = u"+"
    X64 = u"×64"
    Center = u"回到顶部"
    Unfold = u"全部展开"
    Fold2 = u"折叠2层"
    Back = u"返回"
    Save = u"收藏"
    Update = u"更新"  # 这个根已经收藏过：再存就是更新那一条
    Qty = u"×{}"
    # 顶栏图标按钮的悬停字（「回到顶部」「全部展开」「折叠2层」照上面的写法）
    TipBack = u"返回上一棵树"
    TipSave = u"收藏这棵树"
    TipUnsave = u"取消收藏"
    TipSideOpen = u"展开汇总"
    TipSideClose = u"收起汇总"
    TipClose = u"关闭"
    TipPrev = u"上一页"
    TipNext = u"下一页"
    # 汇总
    TabRaw = u"所需原料"
    TabByproduct = u"副产物"  # 合成多出来的 + 配方的其他产出（中间物不单列）
    TabTool = u"工具"
    TabLack = u"缺少材料"
    Refresh = u"刷新背包"
    Empty = u"暂无"
    EmptyLack = u"材料已集齐"
    # 汇总右上的说明：只在树太大没算完时写
    Partial = u"部分结果 (已到达计算上限)"
    Foot = u"原料 {} 种 · 背包已有 {} 种 · 缺少 {} 种"
    Page = u"{}/{}"
    # 汇总清单每一行的第二行（灰字；§ 颜色码只写在最后一段，免得要「恢复颜色」）：「需要 需求量/已有量 · 状态」
    RowNeedHave = u"需要 {}/{}"
    RowLack = u" · §c缺少{}"
    RowEnough = u" · §a已集齐"  # 背包里这一样本身就够
    RowCovered = u" · §a已有中间产物"  # 这一样不够，背包里的中间产物（或同一格的别的候选）把它全抵掉了
    RowPartly = u" · §6由中间产物抵扣"  # 抵掉了一部分、还缺（缺几个写在「缺少材料」页与点开的菜单里）
    RowExtra = u"多出 {}"
    RowChance = u" · §d含概率产出"
    RowLackOnly = u"有 {} · §c缺 {}"
    # 画布
    ZoomPct = u"{}%"
    Status = u"{} 格 · {} 层"
    Solving = u"计算中… {} 格"
    Summing = u"汇总中… {} 格"
    Laying = u"排版中… {}/{}"
    Drawing = u"绘制中… {}/{}"
    Broken = u"§c配方树出错了（日志里有原因）"
    # 菜单：顶栏的种类
    KindRoot = u"配方树 · 合成目标"
    KindNode = u"配方树 · 原料"
    KindWs = u"配方树 · 工作方块"
    KindSum = u"配方树 · 汇总"
    # 菜单：段名（两个字，和触屏菜单一样）
    SecRecipe = u"配方"
    SecChoose = u"选择"
    SecPick = u"候选"
    SecExpand = u"展开"
    SecOther = u"其他"
    SecType = u"类型"
    SecStation = u"显示"  # 工作方块格显示哪个工作站（只起显示作用）
    # 菜单：按钮
    Use = u"选择配方"
    UseRecursive = u"选择递归配方"  # 红字：这条在这一格是递归配方，选了就是「选这条 + 展开递归」
    CannotExpand = u"无法继续展开"  # 灰着的红字：这条路上方已经强制展开过这样物品，这一格展不开了
    CannotPick = u"无法选择"  # 灰着的红字：上方同一样物品用的是别的配方，选了改的是上面那一格（这一格照样能展开）
    InUse = u"已选择"
    SetDefault = u"设为首选"
    UnsetDefault = u"取消首选"
    Stop = u"在此截断"
    Resume = u"恢复展开"
    SetRaw = u"设为原料"
    UnsetRaw = u"取消原料"
    ExpandRecursive = u"展开递归"  # 红字：这棵树里这样物品的红格都强制展开一层（绕回的原料留成红格）
    CollapseRecursive = u"收起递归"
    Fold = u"隐藏子节点"
    UnfoldOne = u"显示子节点"
    AsRoot = u"打开配方树"
    Bookmark = u"收藏"
    Unbookmark = u"取消收藏"
    ViewRecipes = u"查看配方"
    AddRecipe = u"添加配方"  # 开 MEI 编辑器给这样物品记一条自制配方
    # 菜单：步进器中间的数字
    Value = u"{}/{}"
    TypeValue = u"{} {}/{}"
    # 菜单：信息行
    NeedInfo = u"需要 {} · 合成 {} 次"
    Surplus = u" · 剩余 {}"
    RecipeInfo = u"第 {}/{} 条"  # 类型名在标题那一行（TooltipText.Recipe「类型名 · 物品名」）
    Current = u" · 当前"
    Reverse = u" · 还原"
    Stuck = u" · 递归配方：{}"
    StuckUsed = u" · 配方已在路径中使用"  # 递归的原因是这条配方在上面（这条路上）已经用过
    Supplied = u"由上方 {} 的副产物供给"  # 格子的状态：路上那一格的配方顺带出这样东西
    Forced = u" · 已强制展开递归"  # 强制展开的格子：灰字第一行后面
    Pinned = u" · 置顶"
    NoRecipe = u"没有配方"
    NeedState = u"需要 {} · {}"  # 没往下展开的格子：要几个 · 为什么没展开（下面 States 里的一句，或 NoRecipe）
    Hidden = u"+{}"  # 折叠了的格子左下：下面藏了几格
    NameSep = u"、"  # 几个名字连在一起时的分隔（「会绕回：铁锭、铁块」）
    States = {
        "stop": u"该节点下不再展开",
        "raw": u"全局当原料",
        "cyclic": u"配方会无限递归",
        "supplied": u"由上方的副产物供给",
        "trunc": u"已达到上限，无法再往下展开",
        "nonitem": u"不是物品",
    }
    Crafts = u"{} · 合成 {} 次"
    StationInfo = u"显示：{}"
    SumRaw = u"需要 {} · 背包 {} · 还缺 {}"
    SumCovered = u" · 已有(包括中间产物) {}"  # 背包里有铁锭，粗铁就少缺几个
    SumByproduct = u"副产物 ×{}"
    SumChance = u" · 含概率产出：最多 {} 平均约 {}"  # 依次为最多几个、平均几个
    SumTool = u"工具：不消耗"
    StripItem = u"{} ×{}"
    # 提示
    Saved = u"已收藏"
    Unsaved = u"已取消收藏"
    SaveFailed = u"收藏页签已满，保存失败"
    DefaultSet = u"已设为首选，其他配方树也会优先使用"
    DefaultUnset = u"已取消首选"
    RawSet = u"已设为全局原料，其他配方树默认不会展开该材料"
    RawUnset = u"已取消全局原料"
    PrefsFull = u"记满了（首选、全局原料各最多 1024 个），先取消一些"
    Bookmarked = u"已收藏"
    Unbookmarked = u"已取消收藏"
    BookmarkFull = u"收藏页签满了"
    TypeUnusable = u"{}此处只有递归配方，无法继续展开"  # 工作方块菜单换类型：这条路上方已经强制展开过这样物品
    TypeUnpickable = u"{}此处只有递归配方，无法选择"  # 工作方块菜单换类型：上方同一样物品用的是别的类型
    TypeForced = u"{}此处只有递归配方，已展开递归"  # 工作方块菜单换类型：换过去就是展开递归
    NoRoot = u"无法识别该物品，打开配方树失败"


class UserText(object):
    # 玩家自制配方（MEI 编辑器做的页面）：配方页上的积木、行按钮
    Fields = {"energy": (u"能量", u"FE"), "time": (u"时间", u"秒"), "heat": (u"热量", u"HU")}  # 字段 Id -> (名字, 单位)
    RoleShort = {"in": u"原", "out": u"产", "cat": u"催"}  # 编辑器里空格子写的「原1」「产2」
    RoleName = {"in": u"原料", "out": u"产物", "cat": u"催化剂"}
    LoreAmount = u"数量 {}"
    LoreFluid = u"{} mB"
    LoreChance = u"概率 {}%"
    LoreTag = u"标签 #{}"
    LoreAlts = u"{} 种之一(轮换显示)"
    LoreCatalyst = u"不消耗"
    FieldLine = u"{}：{} {}"  # 能量：3200 FE
    Note = u"备注：{}"
    # 配方行右边的按钮
    Tree = u"配方树"
    Star = u"收藏这条配方"
    Unstar = u"取消收藏"
    Pin = u"置顶这条配方"
    Unpin = u"取消置顶"
    Unknown = u"(无法解析该种类积木：未安装其对应的模组？)"


class EditorText(object):
    # MEI 自定义配方中心（管理 / 排版 / 配方 合并版，mei_ui/editor/）。按钮两到四个字
    TabManage = u"管理"
    TabUi = u"排版"
    TabRecipe = u"配方"
    Preview = u"预览"
    EndPreview = u"退预览"
    Save = u"保存"
    SavePageBtn = u"保存页面"
    SaveRecipeBtn = u"保存配方"
    NewPage = u"新页面"
    Unnamed = u"未命名"
    Dirty = u"*"
    # 左栏：排版模式
    TabBlocks = u"积木"
    TabPage = u"页面"
    TabVars = u"变量"
    VarsHint = u"写 {键名} 或 {名称} 实时生效"
    VarLabel = u"名称"
    VarDefault = u"默认"
    VarAdd = u"+ 新增变量"
    VarInsert = u"插入文字"
    VarDelete = u"删除"
    VarAdded = u"已新增变量 {{{}}}"
    VarInserted = u"已插入 {}"
    VarsEmpty = u"暂无变量，点击上方新增"
    VarsFull = u"单页最多 {} 个变量"
    PaletteHint = u"点击放置，可拖动编辑"
    Name = u"名称"
    Station = u"工作站"
    Pick = u"选"
    Clear = u"清"
    PickStationHint = u"点击右侧物品加入工作站"
    AddStation = u"+ 工作站"
    Remove = u"删"
    Icon = u"图标"
    IconFirst = u"第一个工作站"
    PickIconHint = u"点击右侧物品作为这一页的图标（清掉就用第一个工作站）"
    IconSet = u"图标：{}"
    StationDup = u"已经有这个工作站了"
    StationFull = u"工作站最多 {} 个"
    Width = u"宽"
    Height = u"高"
    Fit = u"贴合积木"
    Fields = u"字段"
    Preset = u"预设"
    Apply = u"使用预设"
    DeletePage = u"删除页面"
    Confirm = u"再点一次确认"
    Position = u"位置"
    X = u"横"
    Y = u"纵"
    Role = u"角色"
    Copy = u"复制"
    Delete = u"删除"
    Done = u"完成"
    On = u"开"
    Off = u"关"
    NoField = u"无绑定"
    Presets = {"craft": u"工作台", "furnace": u"熔炉", "one": u"1→1", "two": u"2→1", "crush": u"1→4", "alloy": u"4→1"}
    PickItemHint = u"点击右侧物品展示"
    ItemSet = u"物品：{}"
    ItemMissing = u"物品表中不存在"
    PreviewHint = u"预览: 显示实际效果"
    # 左栏：配方模式
    RecipeOf = u"第 {}/{} 条"
    NewRecipe = u"新建配方"
    Add = u"新建"
    DeleteRecipe = u"删除"
    Count = u"数量"
    Chance = u"概率"
    Fill = u"填法"
    FillModes = {"one": u"单个", "alts": u"候选", "tag": u"标签"}
    Tag = u"标签"
    ClearCell = u"清空此格"
    HideCell = u"隐藏此格"
    UnhideCell = u"取消隐藏"
    HideEmpty = u"一键隐藏空格"
    ShowAll = u"全部显示"
    HiddenHint = u"已隐藏 {} 格（点预览看实际效果）"
    HiddenDone = u"已隐藏 {} 个空格子"
    ShownAll = u"已恢复显示全部格子"
    VarsSection = u"变量"
    RecipeTabProps = u"配方属性"
    RecipeTabCell = u"当前格子"
    BackRecipeProps = u"返回配方属性与变量"
    SaveBeforeRecipe = u"排版有未保存改动，请先点保存页面（再点一次丢弃）"
    RecipeStripTitle = u"配方"
    CellEmpty = u"(空)"
    CellHint = u"点击右侧物品填入"
    AltsHint = u"点击右侧物品候选({} 样)"
    NoCellHint = u"点击右侧画布格子可单独编辑物品与隐藏"
    Values = u"数值"
    Note = u"备注"
    # 选择 / 新建模板浮层与管理卡片
    PickerSwitchTitle = u"选择已有页面（点击直达）"
    PickerNewTitle = u"从预设新建页面（点击创建）"
    PickerEmpty = u"暂无页面，点 + 新建"
    PresetCreated = u"已基于「{}」创建页面"
    ManageCardsTab = u"页面与配方"
    ManageGroupTab = u"分组设置"
    ManageNewTpl = u"+ 新页面"
    ManageEditUi = u"编排版"
    ManageAddRecipe = u"+ 配方"
    ManageMove = u"移动"
    ManageRecipesTitle = u"「{}」已有配方 ({})"
    ManageNoRecipes = u"该页面还没有配方，点「+ 配方」新建"
    ManageHiddenBadge = u"隐藏{}格"
    ManageVarMeta = u"{}条 · {}变量"
    SummaryRecipes = u"{}条"
    SummaryVars = u"{}变量"
    SummaryNoSample = u"暂无配方"
    ManageEditBtn = u"编辑"
    # 提示
    SavedPage = u"页面已保存"
    SavedRecipe = u"配方已保存"
    Discard = u"有改动没保存 再按一次将会丢弃更改!"
    Limit = u"{}最多 {} 块"
    BlocksFull = u"一页最多 {} 块积木"
    NeedPage = u"至少需要在界面编辑器中完成一个页面！"
    PickInUi = u"当前没有需要使用物品栏的行为"
    StationSet = u"工作站：{}"
    Deleted = u"已删除"
    Errors = {"bad": u"保存失败：数据不完整", "name": u"先给页面起个名字", "output": u"至少要有一个产物格 / 一个产物",
              "pages": u"页面已满(最多 2048 个)", "recipes": u"配方已满(最多 32768 条)"}
    Problems = {"name": u"未命名!", "output": u"至少需要一个产物格", "unknown": u"{} 块积木的种类不受支持"}
    Status = u"{} 块积木 · {}×{}"
    StatusRecipe = u"{} · {}"
    Moved = u"{}：x {} y {}"


class ManagerText(object):
    """ 自定义配方管理器（mei_ui/manager/，docs/architecture/user_recipes.md §22）"""
    Editor = u"编辑器"
    Local = u"本地分组"
    DefaultName = u"默认"
    Unnamed = u"未命名分组"
    NewGroup = u"新建分组"
    NewName = u"新分组 {}"
    Import = u"导入"
    Export = u"导出"
    Disband = u"解散"
    Delete = u"删除"
    Confirm = u"再点一次"
    Name = u"名字"
    Desc = u"介绍"
    Enabled = u"已启用"
    Disabled = u"已停用"
    Pages = u"页面"
    Counts = u"{} 个页面 · {} 条配方"
    RecipeCount = u"{} 条"
    Move = u"移"
    Edit = u"改"
    UnnamedPage = u"未命名"
    PickGroup = u"选择左侧分组"
    DefaultHint = u"默认置于此分组"
    Empty = u"这个分组里暂无页面"
    MoveHint = u"点左侧分组移动{} (再点 移 取消)"
    Moved = u"已把 {} 移到 {}"
    Off = u"启用自定义配方功能被关闭：分组功能可用，但配方页不会显示"
    Exported = u"已复制到剪贴板 ({} 字)"
    Imported = u"已导入 {}：{} 个页面、{} 条配方"
    ClipboardFail = u"读写剪贴板失败(游戏版本太旧？)"
    Disbanded = u"已解散：{} 个页面回到默认分组"
    Deleted = u"已删除：{} 个页面、{} 条配方"
    Created = u"已新建分组"
    NeedEnable = u"先在设置里打开 启用自定义配方"
    EditorDirty = u"编辑器里还有没保存的改动，再次点击丢弃"
    Errors = {"none": u"剪贴板里没有 MEI 的配方分组", "newer": u"来自更新版本的 MEI 导出数据，请先升级 MEI",
              "broken": u"剪贴板里的数据不完整", "zlib": u"该设备不支持解析，静待后续适配",
              "empty": u"该包为空", "groups": u"分组已满 (最多 256 个)", "big": u"剪贴板里的这一包太大了",
              "pages": u"页面过多 (最多 2048 个)", "recipes": u"配方过多 (最多 32768 条)"}
    Server = u"服务器共享"
    Refresh = u"刷新"
    Asking = u"…"
    NoAnswer = u"服务器未响应，点刷新重试"
    Mine = u"我的"
    UnifiedTag = u"统一"
    GoneTag = u"已下架"
    Sharing = u"共享中"
    NotShared = u"不共享"
    Version = u"版本 {}"
    Owner = u"上传者：{}"
    You = u"(你)"
    NoDesc = u"(没有介绍)"
    ServerCounts = u"{} 个页面 · {} 条配方 · {} KB"
    Subscribe = u"订阅"
    Subscribed = u"已订阅"
    CopyToLocal = u"复制到本地"
    DeleteRemote = u"从服务器删除"
    Unify = u"统一配方"
    Unified = u"已启用统一"
    MineHint = u"该分组已被共享: 本地的修改都会自动再次上传"
    SubscribeHint = u"订阅后可以看到页面"
    Gone = u"服务器上无这个分组 (仅本地保留)"
    UnifiedHint = u"操作员统一了这个分组：该分组将以最高优先级替代你的自定义配方"
    OverrideOff = u"你已关闭 启用强制覆盖：统一的配方不会自动下载、覆盖"
    ShareHint = u"共享后，同一个存档里的玩家能在 服务器共享 里订阅它"
    ShareStatus = {"pending": u"等待上传…", "uploading": u"正在上传…", "done": u"已共享(版本 {})", "failed": u"上传失败：{}",
                   "offline": u"已离线，稍后再传"}
    Copied = u"已复制到本地：{}"
    SubscribedToast = u"已订阅 {}"
    UnsubscribedToast = u"已取消订阅"
    UnifiedToast = u"已启用统一：所有玩家默认使用"
    UnunifiedToast = u"已取消统一"
    RemoteDeleted = u"已从服务器删除"
    ShareErrors = {"trust": u"服务器无法确认分享者", "owner": u"您的权限不足，仅操作员与上传者可修改", "full": u"服务器上的共享分组满了(最多 128 个)",
                   "size": u"这个分组太大了(最多 1 MB)", "total": u"服务器上的分组已满(合起来最多 16 MB)",
                   "empty": u"这个分组里还没有页面", "order": u"上传顺序混乱，稍后再试", "gone": u"服务器上的该分组已被删除",
                   "op": u"只有操作员能统一配方", "timeout": u"服务器没有回应", "bad": u"数据不完整", "busy": u"服务器上该分组正在同步，请稍后再试",
                   "full_local": u"你无法再继续订阅分组了 (最多 128 个、合起来 32 MB)", "rate": u"请求太频繁，稍后自动重试",
                   "removed": u"被操作员从服务器撤下了 (已停止共享)", "quota": u"你共享的分组太多了(每人最多 16 个, 共 2 MB)",
                   "many": u"页面或配方太多 (一个共享分组最多 256 个页面 4096 条配方)"}
    Review = u"统一后的内容被修改: 等待操作员重新启用 (期间不强制覆盖)"
    Reunify = u"重新统一"
    RemovedHint = u"这个分组被操作员撤下，已停止共享，再次打开共享会作为新的分组上传"
