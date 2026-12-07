"""拼音能力：优先用本地 pypinyin；缺失时回退到内置常用字兜底表。

两个后端都在本地运行，不访问网络，也不引入任何向境外发送数据的 SDK。
"""
from __future__ import annotations

import re
from typing import Dict, List

try:  # pragma: no cover - 取决于运行环境是否已安装 pypinyin
    from pypinyin import Style as _Style
    from pypinyin import lazy_pinyin as _lazy_pinyin

    HAVE_PYPINYIN = True
except Exception:  # pragma: no cover
    HAVE_PYPINYIN = False

HAN_RE = re.compile(r"^[\u4e00-\u9fff]+$")


class PinyinProvider:
    """拼音后端接口。"""

    name = "base"

    def to_syllables(self, text: str) -> List[str]:
        """返回逐字拼音音节（无调）；无法识别的字符不返回。"""
        raise NotImplementedError

    def covers(self, text: str) -> bool:
        """该后端能否完整覆盖文本中的每个字符。"""
        raise NotImplementedError


class PypinyinProvider:
    """本地 pypinyin 后端（可选依赖，纯 Python，不联网）。"""

    name = "pypinyin"

    def to_syllables(self, text: str) -> List[str]:
        if not HAVE_PYPINYIN or not text:
            return []
        syllables = _lazy_pinyin(text, style=_Style.NORMAL, errors=lambda item: list(item))
        return [str(s).lower() for s in syllables]

    def covers(self, text: str) -> bool:
        return bool(text) and bool(HAN_RE.match(text))


class BuiltinPinyinProvider:
    """内置常用字兜底表后端：没有任何第三方依赖时使用。

    覆盖范围有限：只有表内的汉字才会产生音节。表外字符会让 covers 返回 False，
    对应的候选词不会被误纠正（宁可漏改，不可错改）。
    """

    name = "builtin"

    TABLE: Dict[str, str] = {
        "一": "yi",
        "二": "er",
        "三": "san",
        "四": "si",
        "五": "wu",
        "六": "liu",
        "七": "qi",
        "八": "ba",
        "九": "jiu",
        "十": "shi",
        "百": "bai",
        "千": "qian",
        "万": "wan",
        "亿": "yi",
        "零": "ling",
        "两": "liang",
        "点": "dian",
        "年": "nian",
        "月": "yue",
        "日": "ri",
        "号": "hao",
        "元": "yuan",
        "块": "kuai",
        "分": "fen",
        "人": "ren",
        "大": "da",
        "小": "xiao",
        "中": "zhong",
        "上": "shang",
        "下": "xia",
        "天": "tian",
        "地": "di",
        "时": "shi",
        "秒": "miao",
        "好": "hao",
        "是": "shi",
        "不": "bu",
        "有": "you",
        "无": "wu",
        "在": "zai",
        "和": "he",
        "也": "ye",
        "就": "jiu",
        "都": "dou",
        "很": "hen",
        "最": "zui",
        "更": "geng",
        "我": "wo",
        "你": "ni",
        "他": "ta",
        "们": "men",
        "的": "de",
        "了": "le",
        "着": "zhe",
        "过": "guo",
        "这": "zhe",
        "那": "na",
        "哪": "na",
        "谁": "shui",
        "什": "shen",
        "么": "me",
        "怎": "zen",
        "样": "yang",
        "如": "ru",
        "何": "he",
        "说": "shuo",
        "话": "hua",
        "问": "wen",
        "答": "da",
        "看": "kan",
        "听": "ting",
        "做": "zuo",
        "用": "yong",
        "想": "xiang",
        "要": "yao",
        "能": "neng",
        "可": "ke",
        "以": "yi",
        "公": "gong",
        "司": "si",
        "企": "qi",
        "业": "ye",
        "集": "ji",
        "团": "tuan",
        "科": "ke",
        "技": "ji",
        "产": "chan",
        "品": "pin",
        "服": "fu",
        "务": "wu",
        "客": "ke",
        "户": "hu",
        "商": "shang",
        "示": "shi",
        "例": "li",
        "级": "ji",
        "列": "lie",
        "限": "xian",
        "星": "xing",
        "链": "lian",
        "会": "hui",
        "员": "yuan",
        "空": "kong",
        "间": "jian",
        "平": "ping",
        "台": "tai",
        "云": "yun",
        "图": "tu",
        "智": "zhi",
        "仓": "cang",
        "储": "chu",
        "增": "zeng",
        "长": "zhang",
        "率": "lv",
        "比": "bi",
        "额": "e",
        "度": "du",
        "预": "yu",
        "算": "suan",
        "投": "tou",
        "资": "zi",
        "金": "jin",
        "银": "yin",
        "议": "yi",
        "活": "huo",
        "动": "dong",
        "沙": "sha",
        "龙": "long",
        "招": "zhao",
        "对": "dui",
        "接": "jie",
        "流": "liu",
        "转": "zhuan",
        "落": "luo",
        "项": "xiang",
        "目": "mu",
        "需": "xu",
        "求": "qiu",
        "数": "shu",
        "据": "ju",
        "析": "xi",
        "模": "mo",
        "型": "xing",
        "慧": "hui",
        "队": "dui",
        "伙": "huo",
        "伴": "ban",
        "合": "he",
        "作": "zuo",
        "个": "ge",
        "些": "xie",
        "总": "zong",
        "之": "zhi",
        "然": "ran",
        "后": "hou",
        "嗯": "en",
        "啊": "a",
        "呃": "e",
        "哦": "o",
        "来": "lai",
        "继": "ji",
        "续": "xu",
        "举": "ju",
        "办": "ban",
        "果": "guo",
        "所": "suo",
        "因": "yin",
        "为": "wei",
        "由": "you",
        "于": "yu",
        "同": "tong",
        "加": "jia",
        "第": "di",
        "份": "fen",
        "午": "wu",
        "半": "ban",
        "稳": "wen",
        "降": "jiang",
        "提": "ti",
        "升": "sheng",
        "完": "wan",
        "成": "cheng",
        "进": "jin",
        "步": "bu",
        "方": "fang",
        "向": "xiang",
        "优": "you",
        "势": "shi",
        "劣": "lie",
        "机": "ji",
        "挑": "tiao",
        "战": "zhan",
        "规": "gui",
        "则": "ze",
        "程": "cheng",
        "段": "duan",
        "实": "shi",
        "验": "yan",
        "测": "ce",
        "试": "shi",
        "配": "pei",
        "置": "zhi",
        "权": "quan",
        "角": "jiao",
        "色": "se",
        "库": "ku",
        "表": "biao",
        "字": "zi",
        "语": "yu",
        "言": "yan",
        "识": "shi",
        "别": "bie",
        "热": "re",
        "词": "ci",
        "纠": "jiu",
        "错": "cuo",
        "标": "biao",
        "口": "kou",
        "填": "tian",
        "充": "chong",
        "删": "shan",
        "除": "chu",
        "范": "fan",
        "恢": "hui",
        "复": "fu",
        "改": "gai",
        "写": "xie",
        "入": "ru",
        "草": "cao",
        "稿": "gao",
        "核": "he",
        "修": "xiu",
        "编": "bian",
        "辑": "ji",
        "导": "dao",
        "出": "chu",
        "版": "ban",
        "佳": "jia",
        "静": "jing",
        "观": "guan",
        "记": "ji",
        "录": "lu",
        "题": "ti",
        "摘": "zhai",
        "制": "zhi",
        "价": "jia",
        "值": "zhi",
        "高": "gao",
        "低": "di",
        "费": "fei",
        "单": "dan",
        "件": "jian",
        "账": "zhang",
        "审": "shen",
        "批": "pi",
        "柱": "zhu",
        "再": "zai",
        "还": "hai",
        "非": "fei",
        "常": "chang",
        "简": "jian",
        "杂": "za",
        "清": "qing",
        "楚": "chu",
        "精": "jing",
        "准": "zhun",
        "快": "kuai",
        "慢": "man",
    }

    def to_syllables(self, text: str) -> List[str]:
        return [self.TABLE[ch] for ch in text if ch in self.TABLE]

    def covers(self, text: str) -> bool:
        return bool(text) and all(ch in self.TABLE for ch in text)


def make_pinyin_provider(backend: str = "auto") -> PinyinProvider:
    """按配置创建拼音后端。auto：优先 pypinyin，缺失时回退内置表。"""
    backend = (backend or "auto").strip().lower()
    if backend == "pypinyin":
        if not HAVE_PYPINYIN:
            raise RuntimeError(
            "配置要求使用 pypinyin，但当前环境未安装该库；请安装 pypinyin，"
            " 或把 hotword.pinyin_backend 改为 auto / builtin。"
            )
        return PypinyinProvider()
    if backend == "builtin":
        return BuiltinPinyinProvider()
    return PypinyinProvider() if HAVE_PYPINYIN else BuiltinPinyinProvider()
