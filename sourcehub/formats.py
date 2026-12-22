"""Pure data transformations. Third-party plug-ins are never loaded."""

import ipaddress, json, re, unicodedata, hashlib
from urllib.parse import urlsplit, unquote
import json5


def sha(value):
    return hashlib.sha256(
        value if isinstance(value, bytes) else value.encode()
    ).hexdigest()


def load(text):
    text = text.lstrip("\ufeff")
    try:
        return json.loads(text)
    except ValueError:
        return json5.loads(text, allow_duplicate_keys=False)


def decode(buf):
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return buf.decode(enc)
        except UnicodeError:
            pass
    raise ValueError("无法识别编码")


def public(url):
    if (
        not isinstance(url, str)
        or not url
        or len(url) > 1800
        or re.search(r'[\s<>\x00-\x1f"\\]', url)
    ):
        return False
    try:
        p = urlsplit(url)
        if (
            p.scheme not in ("https", "http")
            or not p.hostname
            or p.username is not None
            or p.fragment
            or p.port == 0
        ):
            return False
        if re.search(
            r"(?i)[?&](?:access_token|token|passwd|password|sign|signature|auth\w*|key|livekey|\w*secret|session|cookie|wsTime|txTime)=",
            unquote(url),
        ):
            return False
        h = p.hostname.rstrip(".")
        try:
            return ipaddress.ip_address(h).is_global
        except ValueError:
            return (
                "." in h
                and not h.endswith((".local", ".internal", ".localhost"))
                and not re.fullmatch(r"[0-9.]+", h)
            )
    except ValueError:
        return False


def unsafe(obj):
    s = json.dumps(obj, ensure_ascii=False)
    return bool(
        re.search(
            r'(?i)(?:@js:|<js>|javascript:|\b(?:eval|java)\.|\.(?:jar|py|js)\b|"(?:cookie|authorization|password|token|jsLib|loginUrl|spider|jar|script)"\s*:|[?&](?:token|access_token|secret|password|sign)=)',
            s,
        )
    )


def check_vod(d):
    if (
        not isinstance(d, dict)
        or not isinstance(d.get("sites"), list)
        or not d["sites"]
    ):
        raise ValueError("非单仓或空仓")
    if unsafe(d):
        raise ValueError("外部依赖或敏感字段，需复核")
    keys = set()
    for s in d["sites"]:
        if (
            not isinstance(s, dict)
            or type(s.get("type")) != int
            or s["type"] not in (0, 1)
            or not public(s.get("api"))
        ):
            raise ValueError("仅自动接收 HTTP XML/JSON 站点")
        if (
            not all(isinstance(s.get(k), str) and s[k].strip() for k in ["key", "name"])
            or s["key"] in keys
        ):
            raise ValueError("缺少名称或站点 key 冲突")
        keys.add(s["key"])
    return len(keys)


def check_book(b):
    if (
        not isinstance(b, dict)
        or not public(b.get("bookSourceUrl"))
        or not b.get("bookSourceName")
    ):
        raise ValueError("书源身份缺失")
    if (
        unsafe(b)
        or not b.get("searchUrl")
        or not all(
            isinstance(b.get(k), dict) and b[k]
            for k in ("ruleSearch", "ruleBookInfo", "ruleToc", "ruleContent")
        )
    ):
        raise ValueError("规则缺失或脚本待审")


def check_gkd(d):
    if (
        not isinstance(d, dict)
        or not d.get("name")
        or any(type(d.get(k)) != int or d[k] < 1 for k in ("id", "version"))
    ):
        raise ValueError("GKD 身份或版本错误")
    if not isinstance(d.get("apps", []), list) or not isinstance(
        d.get("globalGroups", []), list
    ):
        raise ValueError("规则列表错误")
    seen = set()
    for app in d.get("apps", []):
        if not app.get("id") or app["id"] in seen:
            raise ValueError("应用 ID 无效或重复")
        seen.add(app["id"])
        keys = [g.get("key") for g in app.get("groups", [])]
        if None in keys or len(keys) != len(set(keys)):
            raise ValueError("规则组 key 缺失或重复")
    if unsafe(d):
        raise ValueError("敏感字段或脚本待审")


PROV = "北京 上海 天津 重庆 浙江 湖南 湖北 河南 河北 山东 山西 陕西 甘肃 青海 江苏 安徽 福建 江西 广东 广西 海南 黑龙江 吉林 辽宁 四川 贵州 云南 内蒙古 西藏 宁夏 新疆".split()
MAP = {
    "东方": "上海",
    "东南": "福建",
    "厦门": "福建",
    "深圳": "广东",
    "大湾区": "广东",
    "延边": "吉林",
    "兵团": "新疆",
    "海峡": "福建",
    "农林": "陕西",
    "南方": "广东",
    "三沙": "海南",
    "珠江": "广东",
    "大湾区": "广东",
}
GROUP = {"cctv": "央视频道", "satellite": "省级卫视", "local": "地方频道"}


def channel(n, group="", strict=False):
    n = (
        unicodedata.normalize("NFKC", n)
        .strip()
        .replace("衛視", "卫视")
        .replace("臺", "台")
    )
    n = re.sub(r"\s*(?:\(\d+[pi]\)|\[.*|\s+HD$|高清$|超清$)", "", n).strip()
    n = n.replace("BRTV 北京卫视", "北京卫视").replace(
        "Shenzhen Satellite TV", "深圳卫视"
    )
    m = re.match(r"^(?:CCTV|央视)[- ]?(\d{1,2})(\+|PLUS|K)?(?=\D|$)", n, re.I)
    if m and 1 <= int(m[1]) <= 17:
        return (
            "CCTV-"
            + str(int(m[1]))
            + ("+" if (m[2] or "").upper() == "PLUS" else (m[2] or "").upper()),
            "cctv",
            "全国",
        )
    if n in ("CGTN", "CGTN英语", "CGTN记录", "CGTN纪录"):
        return ("CGTN" if n in ("CGTN", "CGTN英语") else "CGTN纪录"), "cctv", "全国"
    if strict and re.match("东森|RT News|朝阳新闻|人间卫视", n):
        return None
    n = n.replace(" I ", "·")
    prov = next((p for p in PROV if n.startswith(p)), None) or next(
        (p for p in PROV if p in group or p in n), ""
    )
    if "卫视" in n:
        prov = prov or MAP.get(n.split("卫视")[0], "")
        if strict and not prov:
            return None
        return n, "satellite", prov or "其他"
    if strict and (
        not re.search(
            "综合|新闻|民生|公共|都市|经济|生活|科教|教科|少儿|钱江|国际|文旅|影视剧", n
        )
        or not prov
        or not re.search("[\u4e00-\u9fff]", n)
    ):
        return None
    if not n or re.search(r'[\n\r<>"]', n) or n.startswith("#"):
        return None
    return n[:70], "local", prov or "其他"


def playlist(text, source, strict=False):
    name = ""
    group = ""
    area = ""
    rows = []
    bad = 0
    if "#EXT-X-TARGETDURATION" in text or "#EXT-X-STREAM-INF" in text:
        raise ValueError("媒体清单请提供原始播放 URL")
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("#EXTINF:"):
            name = s.rsplit(",", 1)[-1].strip()
            m = re.search(r'group-title="([^"]+)"', s)
            area = m[1] if m else ""
        elif s.startswith("#"):
            continue
        else:
            if not name and "," in s:
                name, s = map(str.strip, s.split(",", 1))
                if s == "#genre#":
                    group = name
                    name = ""
                    continue
                area = group
            if not name:
                name = "未命名-" + sha(s)[:6] if not strict else ""
            ch = channel(name, area, strict)
            name = ""
            if not public(s) or not ch:
                bad += 1
                continue
            if strict and (
                not s.isascii()
                or len(s) > 210
                or re.search(
                    r"(?i)metshop|nn_live|\.mp4|/upic/|[?&]url=|/rtp/|[?&]playseek|\.php|\$|/PLTV/.*\.ts$",
                    s,
                )
            ):
                continue
            if (
                strict
                and ch[1] == "local"
                and not (".m3u8" in s and (s.startswith("https:") or "?" not in s))
            ):
                continue
            rows.append(
                dict(name=ch[0], kind=ch[1], region=ch[2], url=s, origin=source)
            )
    return rows, bad


def m3u(items):
    out = ["#EXTM3U"]
    for t in items:
        g = GROUP[t["kind"]] + (" · " + t["region"] if t["kind"] == "local" else "")
        n = t["name"]
        out.extend([f'#EXTINF:-1 tvg-name="{n}" group-title="{g}",{n}', t["url"]])
    return "\n".join(out) + "\n"
