# -*- coding: utf-8 -*-
"""
18AV（mjv015.com）TVBox / 影视仓 / OK影视 蜘蛛源

站点形态：自研 CMS（非苹果CMS），路径规则
  列表  /zh/<cat>_list/all/<pg>.html
  标签  /zh/<cat>_category/<tid>/<name>/<pg>.html
  详情  /zh/<cat>_content/<id>/<slug>.html
  搜索  /zh/fc_search/all/<kw>/<pg>.html
  播放  /js/player/play.php?numresolution=<n>&lo=on&id=<pid>

播放地址是三层加密的：详情页内联 mvarr 里
  [0] iframe id / [1] 密文 / [2] iframe 开标签 / [3] 地址前缀 / [4] 后缀 / [5] iframe 闭标签
  [1] 先用「按 base 进制解析 + XOR」还原成 base64，再用 AES-128-CBC(页面内联 key/iv) 解出 pid，
  最终 iframe src = [3] + pid + [4] → play.php → 页面里 videoSources 给出真 m3u8。

播放必需 Referer（CDN 对 m3u8 / key / 分片全部校验，缺 Referer 一律 404）。
"""

import sys
import re
import time
import base64
import urllib.parse

try:
    import requests as _requests
except Exception:
    _requests = None

try:
    sys.path.append("..")
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        def getProxyUrl(self):
            return ""

        def localProxy(self, param=None, *args, **kwargs):
            return [404, "text/plain", b"", None]

        def init(self, extend=""):
            return self

        def destroy(self):
            return None


NAME = "18AV"
SITE = "https://mjv015.com"
# 同站镜像：www 会 302 回主域，其余为「换域名」留的后路，必须过内容指纹才采用
HOSTS = ["https://mjv015.com", "https://www.mjv015.com"]
CK = "YES_Eighteen=IamOverEighteenYearsOld"
GATE = SITE + "/zh/chinese_IamOverEighteenYearsOld/19/index.html"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
TIMEOUT = 10

_BASE = {"url": ""}
_DEAD = {}
_HRE = re.compile(r"^https?://[^/]+")

# ---------------- 分类 ----------------
# tid 就是站点的路由前缀：<tid>_list / <tid>_content / <tid>_random
CATS = [
    ("chinese", "中文字幕AV"),
    ("censored", "有碼AV"),
    ("uncensored", "無碼AV"),
    ("reducing-mosaic", "無碼破解"),
    ("amateurjav", "素人AV"),
    ("animation", "H動畫"),
    ("dt", "國產自拍"),
    ("news", "每日更新"),
]

# 标签维度（站点自有分类法，id 为站点 tid，name 为路径里那段中文）
TAGS_CN = [
    ("1", "企畫"), ("2", "女同性戀"), ("3", "獵豔、搭訕"), ("4", "野外・露出"),
    ("5", "偶像藝人"), ("6", "其他戀物癖"), ("7", "近親相姦"), ("8", "巨乳癖"),
    ("9", "情侶"), ("11", "花癡"), ("12", "偷窥"), ("13", "戀腿癖"),
    ("15", "癡漢"), ("16", "倒追"), ("17", "奴隷"), ("20", "姐妹"),
    ("21", "通姦"), ("22", "鬼畜"), ("23", "學校作品"), ("27", "處女"),
    ("31", "女同接吻"), ("32", "運動"), ("34", "出軌"), ("39", "觸手"),
    ("42", "人妻"), ("45", "熟女"), ("51", "巨根"), ("62", "偶像"),
    ("78", "美少女"), ("96", "中出"),
]

TAGS_UN = [
    ("1", "完全無修正"), ("3", "美女・美人"), ("5", "美脚・キレイな足"),
    ("6", "お姉さま"), ("7", "マダム"), ("9", "生姦・ゴム無し"),
    ("10", "生中出し"), ("11", "激エロオナニー"), ("12", "ぶっかけ・輪姦"),
    ("15", "痴女・淫乱"), ("22", "顔射"), ("25", "巨乳・爆乳・超乳"),
    ("26", "美乳・素敵なオッパイ"), ("27", "美尻・ケツがいい"),
    ("32", "美少女・カワイイ系"), ("33", "顔面騎乗"), ("36", "網タイツ"),
    ("38", "立ちバック"), ("39", "ドラマ・ストーリー"), ("40", "淫語責め"),
]

TAGS_AM = [
    ("1", "素人"), ("2", "纪录片"), ("3", "花癡"), ("4", "獵豔、搭訕"),
    ("5", "人妻"), ("6", "女生"), ("8", "乳房"), ("9", "角色扮演"),
    ("10", "第一人稱攝影"), ("11", "苗條"), ("12", "體育服"), ("13", "高中女生"),
    ("14", "拘束"), ("15", "中出"), ("16", "自慰"), ("17", "熟女"),
    ("18", "打手槍"), ("19", "美容按摩"), ("20", "合集"), ("21", "情侶"),
    ("22", "玩具"), ("23", "痴女"), ("25", "顏射"), ("26", "OL"),
    ("27", "偷窥"), ("29", "女大學生"), ("30", "多人数"), ("33", "巨乳"),
    ("34", "潮吹"), ("40", "乳交"),
]

# H動畫的「子類」就是独立路由
ANIM_SUB = [
    ("animation", "全部動畫"),
    ("CensoredAnimation", "H有碼動畫"),
    ("UncensoredAnimation", "H無碼動畫"),
    ("tdAnimation", "H_3D動畫"),
]

# 國產自拍没有标签体系，只能按「最新 / 随机近作」区分
DT_SORT = [("", "最新"), ("random", "随机近作")]


def _days(n):
    out = []
    t = time.time()
    for i in range(n):
        out.append(time.strftime("%Y-%m-%d", time.localtime(t - i * 86400)))
    return out


def _mk(tags):
    return [{"n": "全部", "v": ""}] + [{"n": n, "v": "%s|%s" % (i, n)} for i, n in tags]


FILTERS = {
    "chinese": [{"key": "sub", "name": "类型", "value": _mk(TAGS_CN)}],
    "censored": [{"key": "sub", "name": "类型", "value": _mk(TAGS_CN)}],
    "reducing-mosaic": [{"key": "sub", "name": "类型", "value": _mk(TAGS_CN)}],
    "uncensored": [{"key": "sub", "name": "类型", "value": _mk(TAGS_UN)}],
    "amateurjav": [{"key": "sub", "name": "类型", "value": _mk(TAGS_AM)}],
    "animation": [{"key": "sub", "name": "类型",
                   "value": [{"n": n, "v": v} for v, n in ANIM_SUB]}],
    "dt": [{"key": "sub", "name": "排序",
            "value": [{"n": n, "v": v} for v, n in DT_SORT]}],
    "news": [{"key": "sub", "name": "日期",
              "value": [{"n": "今天", "v": ""}] +
                       [{"n": d, "v": d} for d in _days(12)]}],
}


# ---------------- 纯 Python AES-128-CBC ----------------
_SBOX = (
    0x63, 0x7c, 0x77, 0x7b, 0xf2, 0x6b, 0x6f, 0xc5, 0x30, 0x01, 0x67, 0x2b, 0xfe, 0xd7, 0xab, 0x76,
    0xca, 0x82, 0xc9, 0x7d, 0xfa, 0x59, 0x47, 0xf0, 0xad, 0xd4, 0xa2, 0xaf, 0x9c, 0xa4, 0x72, 0xc0,
    0xb7, 0xfd, 0x93, 0x26, 0x36, 0x3f, 0xf7, 0xcc, 0x34, 0xa5, 0xe5, 0xf1, 0x71, 0xd8, 0x31, 0x15,
    0x04, 0xc7, 0x23, 0xc3, 0x18, 0x96, 0x05, 0x9a, 0x07, 0x12, 0x80, 0xe2, 0xeb, 0x27, 0xb2, 0x75,
    0x09, 0x83, 0x2c, 0x1a, 0x1b, 0x6e, 0x5a, 0xa0, 0x52, 0x3b, 0xd6, 0xb3, 0x29, 0xe3, 0x2f, 0x84,
    0x53, 0xd1, 0x00, 0xed, 0x20, 0xfc, 0xb1, 0x5b, 0x6a, 0xcb, 0xbe, 0x39, 0x4a, 0x4c, 0x58, 0xcf,
    0xd0, 0xef, 0xaa, 0xfb, 0x43, 0x4d, 0x33, 0x85, 0x45, 0xf9, 0x02, 0x7f, 0x50, 0x3c, 0x9f, 0xa8,
    0x51, 0xa3, 0x40, 0x8f, 0x92, 0x9d, 0x38, 0xf5, 0xbc, 0xb6, 0xda, 0x21, 0x10, 0xff, 0xf3, 0xd2,
    0xcd, 0x0c, 0x13, 0xec, 0x5f, 0x97, 0x44, 0x17, 0xc4, 0xa7, 0x7e, 0x3d, 0x64, 0x5d, 0x19, 0x73,
    0x60, 0x81, 0x4f, 0xdc, 0x22, 0x2a, 0x90, 0x88, 0x46, 0xee, 0xb8, 0x14, 0xde, 0x5e, 0x0b, 0xdb,
    0xe0, 0x32, 0x3a, 0x0a, 0x49, 0x06, 0x24, 0x5c, 0xc2, 0xd3, 0xac, 0x62, 0x91, 0x95, 0xe4, 0x79,
    0xe7, 0xc8, 0x37, 0x6d, 0x8d, 0xd5, 0x4e, 0xa9, 0x6c, 0x56, 0xf4, 0xea, 0x65, 0x7a, 0xae, 0x08,
    0xba, 0x78, 0x25, 0x2e, 0x1c, 0xa6, 0xb4, 0xc6, 0xe8, 0xdd, 0x74, 0x1f, 0x4b, 0xbd, 0x8b, 0x8a,
    0x70, 0x3e, 0xb5, 0x66, 0x48, 0x03, 0xf6, 0x0e, 0x61, 0x35, 0x57, 0xb9, 0x86, 0xc1, 0x1d, 0x9e,
    0xe1, 0xf8, 0x98, 0x11, 0x69, 0xd9, 0x8e, 0x94, 0x9b, 0x1e, 0x87, 0xe9, 0xce, 0x55, 0x28, 0xdf,
    0x8c, 0xa1, 0x89, 0x0d, 0xbf, 0xe6, 0x42, 0x68, 0x41, 0x99, 0x2d, 0x0f, 0xb0, 0x54, 0xbb, 0x16,
)
_INV = [0] * 256
for _i, _v in enumerate(_SBOX):
    _INV[_v] = _i
_RCON = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36)


def _xtime(a):
    a <<= 1
    if a & 0x100:
        a ^= 0x11b
    return a & 0xff


def _mul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _xtime(a)
        b >>= 1
    return r


def _expand(key):
    """AES-128 密钥扩展 → 176 字节轮密钥"""
    w = list(key)
    for i in range(4, 44):
        t = w[(i - 1) * 4:i * 4]
        if i % 4 == 0:
            t = t[1:] + t[:1]
            t = [_SBOX[b] for b in t]
            t[0] ^= _RCON[i // 4 - 1]
        for j in range(4):
            w.append(w[(i - 4) * 4 + j] ^ t[j])
    return w


def _dec_block(blk, w):
    s = [blk[i] ^ w[160 + i] for i in range(16)]
    for rnd in range(9, -1, -1):
        # InvShiftRows
        s = [s[0], s[13], s[10], s[7], s[4], s[1], s[14], s[11],
             s[8], s[5], s[2], s[15], s[12], s[9], s[6], s[3]]
        # InvSubBytes
        s = [_INV[b] for b in s]
        # AddRoundKey
        s = [s[i] ^ w[rnd * 16 + i] for i in range(16)]
        if rnd:
            # InvMixColumns
            o = []
            for c in range(4):
                a0, a1, a2, a3 = s[c * 4:c * 4 + 4]
                o += [
                    _mul(a0, 14) ^ _mul(a1, 11) ^ _mul(a2, 13) ^ _mul(a3, 9),
                    _mul(a0, 9) ^ _mul(a1, 14) ^ _mul(a2, 11) ^ _mul(a3, 13),
                    _mul(a0, 13) ^ _mul(a1, 9) ^ _mul(a2, 14) ^ _mul(a3, 11),
                    _mul(a0, 11) ^ _mul(a1, 13) ^ _mul(a2, 9) ^ _mul(a3, 14),
                ]
            s = o
    return bytes(s)


def _cbc_dec(data, key, iv):
    w = _expand(key)
    out = bytearray()
    prev = list(iv)
    for i in range(0, len(data) - len(data) % 16, 16):
        blk = list(data[i:i + 16])
        dec = _dec_block(blk, w)
        out += bytes([dec[j] ^ prev[j] for j in range(16)])
        prev = blk
    if out and 1 <= out[-1] <= 16:
        out = out[:-out[-1]]
    return bytes(out)


def _aes_dec(b64txt, key, iv):
    raw = base64.b64decode(b64txt + "=" * (-len(b64txt) % 4))
    try:                                    # 有 pycryptodome 就走快路径
        from Crypto.Cipher import AES
        from Crypto.Util.Padding import unpad
        return unpad(AES.new(key.encode(), AES.MODE_CBC, iv.encode()).decrypt(raw), 16)
    except Exception:
        pass
    try:                                    # 有 cryptography 也可以
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        d = Cipher(algorithms.AES(key.encode()), modes.CBC(iv.encode())).decryptor()
        out = d.update(raw) + d.finalize()
        if out and 1 <= out[-1] <= 16:      # 手工去 PKCS7
            out = out[:-out[-1]]
        return out
    except Exception:
        pass
    return _cbc_dec(raw, key.encode(), iv.encode())


def _decrypto(txt, base, xor):
    """站点自定义一层：按 base 进制解析每段 → XOR → chr"""
    sep = chr(base + 97)
    out = []
    for p in txt.split(sep):
        if not p:
            continue
        try:
            out.append(chr(int(p, base) ^ xor))
        except Exception:
            return ""
    return "".join(out)


def _unesc(s):
    if not s:
        return ""
    return (s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
             .replace("&quot;", '"').replace("&#39;", "'").replace("&nbsp;", " "))


def _is_site(url):
    m = _HRE.match(url or "")
    if not m:
        return False
    return "mjv015" in m.group(0).lower()


def _swap(url, base):
    return _HRE.sub(base, url, count=1)


def _is_ours(txt):
    """内容指纹：换域名后靠页面特征认亲，不看域名后缀"""
    if not txt or len(txt) < 2000:
        return False
    for k in ("18AV", "_content/", "mvspan_2", "archive-title"):
        if k in txt:
            return True
    return False


class Spider(_BaseSpider):

    def __init__(self, *args, **kwargs):
        try:
            _BaseSpider.__init__(self)
        except Exception:
            pass
        self.name = NAME
        self.header = {
            "User-Agent": UA,
            "Referer": SITE + "/zh/",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Accept": "*/*",
            "Cookie": CK,
        }
        self.headers = self.header
        try:
            _sess = _requests.Session() if _requests is not None else None
        except Exception:
            _sess = None
        self.s = self.session = self.sess = _sess
        self._home = None
        self._np = {}
        self._gate_ok = 0
        self.use_proxy = False
        self._host = ""

    def init(self, extend=""):
        ext = {}
        try:
            if isinstance(extend, str) and extend.strip().startswith("{"):
                import json
                ext = json.loads(extend)
            elif isinstance(extend, dict):
                ext = extend
        except Exception:
            ext = {}
        self.use_proxy = str(ext.get("m3u8") or "") == "proxy"
        h = str(ext.get("host") or "").strip().rstrip("/")
        if h.startswith("http"):
            self._host = h
            _BASE["url"] = h
        return self

    def action(self, action):
        return ""

    def destroy(self):
        return None

    def getName(self):
        return NAME

    def getProxyUrl(self):
        try:
            return _BaseSpider.getProxyUrl(self)
        except Exception:
            return ""

    def isVideoFormat(self, url):
        u = str(url or "").lower()
        return u.endswith((".m3u8", ".mp4", ".flv", ".mkv", ".ts", ".avi")) or ".m3u8" in u

    def manualVideoCheck(self):
        return False

    # ---------------- 网络 ----------------
    def _raw(self, url, h, timeout=None):
        t = timeout or TIMEOUT
        if self.s is not None:
            try:
                r = self.s.get(url, headers=h, timeout=t, allow_redirects=True)
                if r.status_code < 400 and r.text:
                    return r.text
            except Exception:
                pass
        try:
            import urllib.request
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=t) as resp:
                return resp.read().decode("utf-8", "ignore")
        except Exception:
            return ""

    def _gate(self, url):
        """年龄确认：只认 YES_Eighteen cookie，命中拦截页时补抓一次确认页"""
        h = dict(self.header)
        h["Cookie"] = CK
        txt = self._raw(url, h)
        if txt and "Eighteen_declaration" in txt and "_content/" not in txt:
            if time.time() - self._gate_ok > 600:
                self._raw(GATE, h)
                self._gate_ok = time.time()
            txt = self._raw(url, h)
        return txt

    def _get(self, url, referer=None, fp=True):
        """fp=False 用于 play.php 这类「同站但无列表指纹」的页面：
        只排除年龄确认页/空体，不套内容指纹，否则会被判成失败并拖累域名轮换"""
        if url and not url.startswith("http"):
            url = self._u(url)
        h = dict(self.header)
        if referer:
            h["Referer"] = referer
        if not _is_site(url):
            return self._raw(url, h)

        now = time.time()
        cur = _BASE.get("url") or self._host or SITE
        order = [cur] + [b for b in HOSTS if b != cur]
        spare = 0
        for b in order:
            if _DEAD.get(b, 0) > now:
                continue
            txt = self._gate(_swap(url, b))
            ok = bool(txt) and "Eighteen_declaration" not in txt and (
                _is_ours(txt) if fp else len(txt) > 200)
            if ok:
                if b != cur:
                    _BASE["url"] = b
                return txt
            if b != cur:
                _DEAD[b] = now + 600
                spare += 1
                if spare >= 3:
                    break
        return ""

    def _u(self, u):
        if not u:
            return u
        u = str(u).strip()
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("http"):
            return u
        base = _BASE.get("url") or self._host or SITE
        if u.startswith("/"):
            return base + u
        return base + "/" + u.lstrip("/")

    # ---------------- 列表 ----------------
    def _items(self, html):
        out = []
        seen = set()
        if not html:
            return out
        for blk in html.split("<div class='post'>")[1:]:
            blk = blk[:1400]
            hm = re.search(r'<a[^>]+href="([^"]*_content/[^"]+?\.html)"', blk)
            if not hm:
                continue
            href = hm.group(1)
            if href in seen:
                continue
            nm = re.search(r"<h3[^>]*>[\s\S]{0,240}?<a[^>]*>([^<]{1,200})</a>", blk)
            title = _unesc(nm.group(1)).strip() if nm else ""
            if not title:
                tm = re.search(r'<img[^>]+alt="([^"]{1,120})"', blk)
                title = _unesc(tm.group(1)).strip() if tm else ""
            if not title:
                continue
            seen.add(href)
            pic = ""
            pm = re.search(r"<img[^>]+(?:data-src|data-original|src)='([^']+)'", blk)
            if pm:
                pic = self._u(pm.group(1))
            dm = re.search(r"class='meta'>([^<]*)<", blk)
            out.append({
                "vod_id": _HRE.sub("", href) if href.startswith("http") else href,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": _unesc(dm.group(1)).strip() if dm else "",
            })
        return out

    def _cats(self):
        return [{"type_id": t, "type_name": n} for t, n in CATS]

    def homeContent(self, filter=None):
        if self._home is None:
            self._home = self._get(SITE + "/zh/")
        lst = self._items(self._home)
        cats = self._cats()
        filters = {}
        for c in cats:
            filters[c["type_id"]] = FILTERS.get(c["type_id"]) or []
        return {"class": cats, "filters": filters, "list": lst}

    def homeVideoContent(self):
        if self._home is None:
            self._home = self._get(SITE + "/zh/")
        return {"list": self._items(self._home)}

    def _sub_of(self, tid, extend):
        if not isinstance(extend, dict):
            return ""
        v = str(extend.get("sub") or "").strip()
        if not v:
            return ""
        ok = set()
        for g in FILTERS.get(str(tid), []):
            for it in g.get("value", []):
                ok.add(it.get("v"))
        return v if v in ok else ""

    def _cat_url(self, tid, pg, sub):
        if tid == "news":
            d = sub or time.strftime("%Y-%m-%d")
            return "%s/zh/content_news/all/%s.html" % (SITE, d)
        if tid == "dt" and sub == "random":
            return SITE + "/zh/dt_random/all/index.html"
        if tid == "animation" and sub:
            return "%s/zh/%s_list/all/%d.html" % (SITE, sub, pg)
        if sub and "|" in sub:
            i, n = sub.split("|", 1)
            return "%s/zh/%s_category/%s/%s/%d.html" % (
                SITE, tid, i, urllib.parse.quote(n), pg)
        return "%s/zh/%s_list/all/%d.html" % (SITE, tid, pg)

    def _pages(self, html, tid, sub):
        if tid in ("news",) or (tid == "dt" and sub == "random"):
            return 1
        pat = r"%s_list/all/(\d+)\.html" % re.escape(tid)
        if sub and "|" in sub:
            pat = r"%s_category/%s/[^/'\"]+/(\d+)\.html" % (
                re.escape(tid), re.escape(sub.split("|", 1)[0]))
        elif tid == "animation" and sub:
            pat = r"%s_list/all/(\d+)\.html" % re.escape(sub)
        nums = [int(x) for x in re.findall(pat, html or "")]
        if not nums:
            return 1
        return max(nums)

    def categoryContent(self, tid, pg=1, filter=None, extend=None):
        tid = str(tid or "").strip()
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        sub = self._sub_of(tid, extend)
        url = self._cat_url(tid, pg, sub)
        html = self._get(url)
        lst = self._items(html)
        pc = self._pages(html, tid, sub)
        paged = not (tid == "news" or (tid == "dt" and sub == "random"))
        if paged and len(lst) >= 20 and pc <= pg:
            pc = pg + 1
        if pc < pg:
            pc = pg
        return {"list": lst, "page": pg, "pagecount": pc, "limit": 24, "total": pc * 24}

    # ---------------- 详情 ----------------
    def detailContent(self, ids, *args, **kwargs):
        raw = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        vid = str(raw or "").strip()
        if not vid:
            return {"list": []}
        url = self._u(vid)
        html = self._get(url)
        if not html:
            return {"list": []}

        name = ""
        nm = re.search(r"<h1><b>([\s\S]{1,200}?)</b></h1>", html)
        if nm:
            name = _unesc(re.sub(r"<[^>]+>", "", nm.group(1))).strip()
        if not name:
            nm = re.search(r"<title>([^<|]{1,200})</title>", html)
            name = _unesc(nm.group(1)).strip() if nm else ""

        pic = ""
        pm = re.search(r'id="player-wrap"[\s\S]{0,300}?<img[^>]+src="([^"]+)"', html)
        if pm:
            pic = self._u(pm.group(1))
        if not pic:
            pm = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', html)
            pic = self._u(pm.group(1)) if pm else ""

        desc = ""
        dm = re.search(r'<meta name="description" content="([^"]*)"', html)
        if dm:
            desc = _unesc(dm.group(1)).strip()
        kw = ""
        km = re.search(r'<meta name="keywords" content="([^"]*)"', html)
        if km:
            kw = _unesc(km.group(1)).strip()

        year = ""
        ym = re.search(r'"uploadDate":"(\d{4})', html)
        if ym:
            year = ym.group(1)
        if not year:
            ym = re.search(r"(\d{4})/\d{2}/\d{2}", html)
            year = ym.group(1) if ym else ""

        lines = self._lines(html, url)
        if not lines:
            return {"list": []}

        content = desc or name
        if kw:
            content += "\n\n标签：" + kw.replace(",", " / ")
        content += ("\n\n播放说明：本站 CDN 强制校验 Referer，已随播放请求下发；"
                    "线路1/线路2 为同一片源的不同码率。")
        return {"list": [{
            "vod_id": vid,
            "vod_name": name,
            "vod_pic": pic,
            "vod_year": year,
            "vod_content": content,
            "vod_play_from": "$$$".join(x[0] for x in lines),
            "vod_play_url": "$$$".join(x[1] for x in lines),
        }]}

    def _lines(self, html, page_url):
        """解密 mvarr → play.php → videoSources，返回 [(线路名, 播放串)]"""
        b = re.search(r"hcdeedg252\s*=\s*(\d+)", html)
        x = re.search(r"hadeedg252\s*=\s*(\d+)", html)
        k = re.search(r"argdeqweqweqwe\s*=\s*'([^']+)'", html)
        v = re.search(r"hdddedg252\s*=\s*'([^']+)'", html)
        if not (b and x and k and v):
            return []
        base, xor, key, iv = int(b.group(1)), int(x.group(1)), k.group(1), v.group(1)
        if base < 2 or base > 36 or len(key) != 16 or len(iv) != 16:
            return []

        pages = []
        seen = set()
        for m in re.finditer(r"mvarr\['([\d_]+)'\]=([\s\S]*?);", html):
            parts = re.findall(r"'([^']*)'", m.group(2))
            if len(parts) < 5:
                continue
            s1 = _decrypto(parts[1], base, xor)
            if not s1:
                continue
            try:
                pid = _aes_dec(s1, key, iv).decode("utf-8", "ignore")
            except Exception:
                continue
            if not pid:
                continue
            mid = parts[3]
            if mid.startswith("//"):
                mid = "https:" + mid
            elif not mid.startswith("http"):
                continue
            if "play.php" not in mid:
                continue
            u = mid + pid + (parts[4] or "")
            # 10_1 / 11_1 只是 numresolution 不同、pid 相同，取一次即可
            if pid in seen:
                continue
            seen.add(pid)
            pages.append(u)

        out = []
        used = set()
        for pu in pages:
            ph = self._get(pu, referer=page_url, fp=False)
            if not ph:
                continue
            srcs = re.findall(r"\{src:\s*'([^']+)'[^}]*?size:\s*(\d+)\}", ph)
            if not srcs:
                srcs = [(s, "0") for s in re.findall(r"src:\s*'(https?://[^']+?\.m3u8[^']*)'", ph)]
            try:
                srcs.sort(key=lambda t: -int(t[1] or 0))
            except Exception:
                pass
            for s, _sz in srcs:
                # 同一片源会挂在多个镜像 CDN 上（cdnfb/cdnha…），按媒体目录名去重
                key = "/".join(s.split("/")[-3:-1]) or s
                if key in used:
                    continue
                used.add(key)
                out.append(s)
            if len(out) >= 2:
                break

        if not out:
            # 拿不到 m3u8 时保留播放页链接，交给 playerContent 二次解析（绝不编造）
            if pages:
                return [("线路1", "正片$" + pages[0])]
            return []

        res = []
        for i, s in enumerate(out[:2]):
            res.append(("线路%d" % (i + 1), "正片$" + s))
        return res

    # ---------------- 播放 ----------------
    def _play_hdr(self):
        # 本站 CDN 对 m3u8 / key / 分片全部校验 Referer，缺了直接 404，故必须带
        return {"User-Agent": UA, "Referer": SITE + "/"}

    def playerContent(self, flag, ids, vipFlags=None, *args, **kwargs):
        raw = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        url = str(raw or "").strip()
        if "$" in url:
            url = url.split("$")[-1].strip()
        if not url:
            return {"parse": 0, "url": "", "header": self._play_hdr()}
        if not url.startswith("http"):
            url = self._u(url)

        if "play.php" in url:
            ph = self._get(url, fp=False)
            m = re.search(r"src:\s*'(https?://[^']+?\.m3u8[^']*)'", ph or "")
            url = m.group(1) if m else ""

        if not url:
            return {"parse": 0, "url": "", "header": self._play_hdr()}
        return {"parse": 0, "url": url, "header": self._play_hdr()}

    # ---------------- 搜索 ----------------
    def searchContent(self, key, quick=False, pg="1"):
        kw = str(key or "").strip()
        if not kw:
            return {"list": [], "page": 1, "pagecount": 1, "limit": 24, "total": 0}
        if " " in kw:
            kw = kw.split()[0]
        try:
            p = int(pg)
        except Exception:
            p = 1
        if p < 1:
            p = 1
        url = "%s/zh/fc_search/all/%s/%d.html" % (SITE, urllib.parse.quote(kw), p)
        html = self._get(url, referer=SITE + "/zh/")
        lst = self._items(html)
        nums = [int(x) for x in re.findall(r"fc_search/all/[^/'\"]+/(\d+)\.html", html or "")]
        pc = max(nums) if nums else 1
        if len(lst) >= 20 and pc <= p:
            pc = p + 1
        if pc < p:
            pc = p
        return {"list": lst, "page": p, "pagecount": pc, "limit": 24, "total": pc * 24}

    # ---------------- 代理（可选） ----------------
    def localProxy(self, param=None, *args, **kwargs):
        q = {}
        try:
            if isinstance(param, dict):
                for kk, vv in param.items():
                    q[kk] = vv[0] if isinstance(vv, (list, tuple)) and vv else vv
            elif isinstance(param, str):
                q = dict(urllib.parse.parse_qsl(param.lstrip("?")))
        except Exception:
            q = {}
        do = str(q.get("do") or q.get("type") or "")
        u = str(q.get("url") or "")
        if u:
            u = urllib.parse.unquote(u)
        if not u:
            return [404, "text/plain", b"", None]
        if not self.use_proxy and do in ("m3u8", "ts"):
            return [403, "text/plain", b"", None]

        h = {"User-Agent": UA, "Referer": SITE + "/"}
        blob = b""
        try:
            import urllib.request
            req = urllib.request.Request(u, headers=h)
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                blob = resp.read()
        except Exception:
            blob = b""
        if not blob:
            return [403, "text/plain", b"", None]

        if do == "m3u8" or blob[:7] == b"#EXTM3U" or b"#EXT-X-" in blob[:512]:
            txt = blob.decode("utf-8", "ignore")
            lines = []
            for ln in txt.splitlines():
                s = ln.strip()
                if s.startswith("#EXT-X-KEY") or s.startswith("#EXT-X-MAP"):
                    mm = re.search(r'URI="([^"]+)"', s)
                    if mm and not mm.group(1).startswith(("http://", "https://", "data:")):
                        s = s.replace(mm.group(1), urllib.parse.urljoin(u, mm.group(1)))
                elif s and not s.startswith("#") and not s.startswith("http"):
                    s = urllib.parse.urljoin(u, s)
                lines.append(s)
            return [200, "application/vnd.apple.mpegurl",
                    "\n".join(lines).encode("utf-8"), None]

        mime = "application/octet-stream"
        if blob[:3] == b"\xff\xd8\xff":
            mime = "image/jpeg"
        elif blob[:8] == b"\x89PNG\r\n\x1a\n":
            mime = "image/png"
        elif blob[:4] == b"GIF8":
            mime = "image/gif"
        elif blob[:4] == b"RIFF" and blob[8:12] == b"WEBP":
            mime = "image/webp"
        elif blob[:1] == b"\x47":
            mime = "video/mp2t"
        return [200, mime, blob, None]
