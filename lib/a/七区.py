# -*- coding: utf-8 -*-
# [618视频 · 七区 独立版  更新于:2026-12-23]
# 由「九区.py」中第七区（art 区 / tid=30 系列）单独提取而来
#
# 封面修复：
#   1) 七区封面图（new.biacea.cn）是 AES-CBC 加密后的二进制，Content-Type 还是
#      binary/octet-stream，播放器既解不开也认不出。现在统一走图片代理：
#      AES 解密 -> 嗅探真实 MIME -> 输出 image/jpeg。
#   2) 详情页封面原来取不到（vod_pic 为空），现在从详情页海报 data-original 里取。
#   3) 远程加载（GitHub / 网盘直链）时封面全空的问题：代理地址构造做了硬化，
#      优先用客户端给的 proxyUrl，其次 com.github.catvod.Proxy，
#      最后拼 proxy://do=py 并补上 siteKey（缺 siteKey 客户端会找不到实例 -> 404）。
#      若该客户端代理始终不生效，可在配置的 ext 里写 {"cover":"data"}，
#      封面会直接以 base64 内嵌返回，完全不走代理。
import json
import re
import time
import ssl
import gzip
import zlib
import base64
import html as _html
import urllib.request
import urllib.error
from urllib.parse import quote, unquote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def proxy(self, params):
            return [404, "text/plain", ""]

        def localProxy(self, params):
            return [404, "text/plain", ""]

NAME = "618视频七区"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
PAGE_SIZE = 16
CACHE_TTL = 300

# 七区线路
SITE_DOMAINS = ["https://618620.xyz", "https://618621.xyz", "https://618626.xyz",
                "https://618932.xyz", "https://618782.xyz"]

# 七区下的分类（art 区）
ART_TYPES = [("30", "AI成人视频"), ("31", "AI成人短剧"), ("51", "AI成人漫剧")]
TYPE_IDS = [t[0] for t in ART_TYPES]
TYPE_NAME = dict(ART_TYPES)

PROBE_PATH = "/index.php/art/type/id/30.html"

# 封面需要代理的域名（内容为 AES 加密图，且返回 binary/octet-stream）
COVER_HOSTS = ("biacea.cn",)

# 七区封面 AES-CBC 密钥 / IV（与站点前端一致）
COVER_AES_KEY = b"f5d965df75336270"
COVER_AES_IV = b"97b60394abc2fbe1"
COVER_DATA_MAX = 600 * 1024     # 内嵌模式的大小上限


class Spider(BaseSpider):

    def __init__(self):
        super().__init__()
        self.name = NAME
        self.options = {}
        self._cache = {}
        self._cache_time = {}
        self._img_cache = {}
        self._good = ""
        try:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            self._opener = urllib.request.build_opener(
                urllib.request.HTTPSHandler(context=ctx))
        except Exception:
            self._opener = None

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            try:
                cfg = json.loads(extend)
                if isinstance(cfg, dict):
                    self.options = cfg
            except Exception:
                pass

    def getDependence(self):
        return []

    def destroy(self):
        self._cache.clear()
        self._cache_time.clear()
        self._img_cache.clear()
        self.options = {}

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4|flv|mkv|ts)(\?|$)", str(url)))

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return {"msg": ""}

    # ---------------- 线路 ----------------

    def _bases(self):
        arr = []
        if self._good:
            arr.append(self._good)
        for u in SITE_DOMAINS:
            u = u.rstrip("/")
            if u not in arr:
                arr.append(u)
        return arr

    def _base(self):
        if self._good:
            return self._good
        for base in SITE_DOMAINS:
            base = base.rstrip("/")
            html = self._get_html(base + PROBE_PATH, timeout=6000)
            if html and len(html) > 2000:
                self._good = base
                return base
        return SITE_DOMAINS[0].rstrip("/")

    def _get_page(self, path, timeout=12000):
        for base in self._bases()[:4]:
            html = self._get_html(base + path, timeout=timeout)
            if html and len(html) > 1500:
                self._good = base
                return html
        return ""

    # ---------------- 首页 / 分类 ----------------

    def homeContent(self, filter):
        classes = [{"type_id": tid, "type_name": name} for tid, name in ART_TYPES]
        return {"class": classes, "list": []}

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        if pg < 1:
            pg = 1
        tid = str(tid or "30")
        if tid not in TYPE_NAME:
            tid = "30"
        html = self._get_page("/index.php/art/type/id/%s/page/%d.html" % (tid, pg))
        items = self._parse_list(html, tid)
        tp = self._parse_tp(html)
        if tp <= 0:
            tp = pg if len(items) < PAGE_SIZE else 9999
        return {"list": [self._vod(x) for x in items], "page": pg, "pagecount": tp,
                "limit": PAGE_SIZE, "total": 999999}

    def searchContent(self, key, quick, pg="1"):
        pg = self._int(pg, 1)
        if pg < 1:
            pg = 1
        key = str(key or "").strip()
        out = []
        if key:
            seen = set()
            kw = quote(key, safe="")
            for tid in TYPE_IDS:
                html = self._get_page("/index.php/art/type/id/%s/wd/%s/page/%d.html" % (tid, kw, pg),
                                      timeout=8000)
                for it in self._parse_list(html, tid):
                    if it["id"] in seen:
                        continue
                    seen.add(it["id"])
                    out.append(it)
        return {"list": [self._vod(x) for x in out], "page": pg,
                "pagecount": pg if len(out) < PAGE_SIZE else 9999,
                "limit": PAGE_SIZE, "total": 999999}

    # ---------------- 解析 ----------------

    def _int(self, x, d=0):
        try:
            return int(x)
        except Exception:
            return d

    def _text(self, s):
        s = re.sub(r"<[^>]+>", "", s or "")
        return _html.unescape(s).strip()

    def _first(self, pat, s):
        m = re.search(pat, s or "", re.S)
        return m.group(1) if m else ""

    def _parse_tp(self, html):
        m = re.search(r"totalPages\s*=\s*(?:parseInt\(\s*)?'(\d*)'", html or "")
        if m:
            return self._int(m.group(1), 0)
        return 0

    def _parse_list(self, html, tid="30"):
        items = []
        if not html:
            return items
        for m in re.finditer(r'<a[^>]+href="(/index\.php/art/detail/id/\d+\.html)"[^>]*>(.*?)</a>',
                             html, re.S):
            href, inner = m.group(1), m.group(2)
            title = self._text(self._first(r"<h3[^>]*>(.*?)</h3>", inner))
            if not title:
                title = self._text(self._first(r"<h1[^>]*>(.*?)</h1>", inner))
            if not title:
                continue
            pic = self._first(r'data-original="([^"]+)"', inner)
            if not pic:
                pic = self._first(r'data-src="([^"]+)"', inner)
            if not pic:
                pic = self._first(r'<img[^>]+src="(https?://[^"]+)"', inner)
            remarks = self._text(self._first(r'bottom-1 right-1[^>]*>([^<]*)<', inner))
            items.append({"id": href, "name": title, "pic": pic.strip(),
                          "remarks": remarks, "tid": tid})
        return items

    def _vod(self, item):
        item = item or {}
        href = item.get("id") or ""
        return {
            "vod_id": self._vod_id(href, item.get("pic") or ""),
            "vod_name": item.get("name") or href,
            "vod_pic": self._cover(item.get("pic") or ""),
            "vod_remarks": item.get("remarks") or "",
        }

    def _vod_id(self, href, pic=""):
        head = "art|%s" % href
        if pic:
            head += "|" + quote(str(pic), safe="")
        return head

    # ---------------- 详情 ----------------

    def detailContent(self, ids):
        out = []
        for v in ids or []:
            s = str(v or "")
            href, pic = "", ""
            if s.startswith("art|"):
                parts = s.split("|", 2)
                href = parts[1] if len(parts) > 1 else ""
                if len(parts) > 2:
                    pic = unquote(parts[2])
            elif s.startswith("/index.php/") or s.startswith("http"):
                href = s
            if not href:
                continue
            vod = self._detail(href, pic)
            if vod:
                out.append(vod)
        return {"list": out}

    def _detail(self, href, pic=""):
        if href.startswith("http"):
            html = self._get_html(href)
        else:
            html = ""
            for base in self._bases()[:4]:
                html = self._get_html(base + href)
                if html and len(html) > 1000:
                    self._good = base
                    break
        if not html:
            return None

        title = self._text(self._first(r"<h1[^>]*>(.*?)</h1>", html))
        if not title:
            title = self._text(self._first(r"<title>([^<]*)</title>", html))
        poster = self._first(r'<img[^>]+data-original="(https?://[^"]+)"', html)
        if not poster:
            poster = pic
        remarks = self._text(self._first(r'text-amber-300/80[^>]*>([^<]*)<', html))
        content = self._text(self._first(r'whitespace-pre-wrap[^>]*>(.*?)</p>', html))

        lines = []
        em = re.search(r"const episodes\s*=\s*(\[.*?\])\s*;", html, re.S)
        if em:
            try:
                eps = json.loads(re.sub(r",\s*]", "]", em.group(1)))
            except Exception:
                eps = []
            for i, ep in enumerate(eps):
                num = str(ep.get("number") or "").strip()
                if not num:
                    continue
                name = self._safe_label(ep.get("title") or ("第%d集" % (i + 1)))
                lines.append("%s$%s" % (name, self._play_url(num)))

        if remarks:
            remarks = re.sub(r"\s+", " ", remarks).strip()
        return {
            "vod_id": self._vod_id(href, poster),
            "vod_name": title or "视频",
            "vod_pic": self._cover(poster),
            "vod_remarks": remarks or ("共%d集" % len(lines)),
            "vod_content": content,
            "vod_play_from": "🔞甜片社",
            "vod_play_url": "#".join(lines),
        }

    def _safe_label(self, t):
        return str(t or "").replace("$", "＄").replace("#", "＃").strip()

    # ---------------- 播放 ----------------

    def playerContent(self, flag, id, vipFlags):
        url = self._play_url(str(id or ""))
        if not url:
            return {"parse": 0, "msg": "播放地址获取失败"}
        return {"parse": 0, "url": url, "header": {"User-Agent": UA}}

    def _play_url(self, u):
        u = str(u or "").strip()
        if not u:
            return ""
        if u.startswith("//"):
            u = "https:" + u
        elif u.startswith("/"):
            u = self._base() + u
        return u

    # ---------------- 封面 ----------------

    def _cover(self, url):
        url = str(url or "").strip()
        if not url:
            return ""
        if url.startswith("data:"):
            return url
        if url.startswith("//"):
            url = "https:" + url
        if not url.startswith("http"):
            return ""
        if self._cover_data():
            b = self._cover_bytes(url)
            if b and len(b) <= COVER_DATA_MAX:
                return "data:image/jpeg;base64," + base64.b64encode(b).decode("ascii")
        if any(h in url for h in COVER_HOSTS):
            return self._proxy_url({"type": "img", "url": quote(url, safe=""),
                                    "ref": self._base() + "/", "k": "aes"})
        return url

    def _cover_bytes(self, url):
        hit = self._img_cache.get(url)
        if hit:
            return hit[1]
        raw = self._get_bytes(url, referer=self._base() + "/")
        if not raw:
            raw = self._get_bytes(url)
        img = raw
        if not self._img_mime(img):
            img = self._aes_decrypt(raw)
        mime = self._img_mime(img)
        if img and mime:
            if len(self._img_cache) > 80:
                self._img_cache.clear()
            self._img_cache[url] = (mime, img)
            return img
        return b""

    def _aes_decrypt(self, raw):
        try:
            if not raw or len(raw) % 16 != 0 or len(raw) > 4 * 1024 * 1024:
                return b""
            out = aes_cbc_raw(raw, COVER_AES_KEY, COVER_AES_IV)
            if not out:
                return b""
            pad = out[-1]
            if 1 <= pad <= 16 and pad <= len(out):
                tail = out[-pad:]
                if all(x == pad for x in tail):
                    out = out[:-pad]
            return out
        except Exception:
            return b""

    # ---------------- 代理地址 ----------------

    def _proxy_url(self, params):
        """尽最大可能构造出客户端能识别的图片代理地址。

        远程加载（GitHub / 网盘直链）环境下各客户端能力不同：
        有的给 self.proxyUrl，有的只给 com.github.catvod.Proxy，
        有的都没有、只能拼 proxy://do=py —— 此时必须带 siteKey，
        否则客户端定位不到本实例，封面请求 404，封面就会整块空白。
        """
        net = getattr(self, "net", None)
        if net is not None and hasattr(self, "proxyUrl"):
            for args in ((params, True), (params,)):
                try:
                    u = self.proxyUrl(*args)
                    if u:
                        return str(u)
                except Exception:
                    pass
        sk = quote(self._site_key(), safe="")
        qs = "&".join("%s=%s" % (k, quote(str(v), safe="")) for k, v in params.items())
        try:
            from com.github.catvod import Proxy as _CP
            base = str(_CP.getUrl(True) or "")
            if base:
                if not base.endswith("/proxy"):
                    base = base.rstrip("/") + "/proxy"
                return base + "?do=py&siteKey=" + sk + "&" + qs
        except Exception:
            pass
        if sk:
            return "proxy://do=py&siteKey=" + sk + ("&" + qs if qs else "")
        return "proxy://do=py" + ("&" + qs if qs else "")

    def _site_key(self):
        for attr in ("siteKey", "site_key", "key"):
            v = getattr(self, attr, "")
            if v:
                return str(v)
        opt = self.options if isinstance(self.options, dict) else {}
        for k in ("siteKey", "key"):
            if opt.get(k):
                return str(opt[k])
        return ""

    def _cover_data(self):
        """ext 写 {"cover":"data"} 时封面直接 base64 内嵌，不走代理。"""
        opt = self.options if isinstance(self.options, dict) else {}
        return str(opt.get("cover") or "").lower() == "data"

    # ---------------- 代理 ----------------

    def proxy(self, params):
        return self._do_proxy(params)

    def localProxy(self, params):
        return self._do_proxy(params)

    def _do_proxy(self, params):
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except Exception:
                return [404, "text/plain", ""]
        if not isinstance(params, dict):
            return [404, "text/plain", ""]
        t = params.get("type")
        if t in ("img", "cover"):
            url = self._unwrap_url(params.get("url") or "")
            if not url:
                return [404, "text/plain", ""]
            img = self._cover_bytes(url)
            if not img:
                return [404, "text/plain", ""]
            mime = self._img_mime(img)
            if not mime:
                return [404, "text/plain", ""]
            return [200, mime, self._img_stream(img),
                    {"User-Agent": UA, "Cache-Control": "max-age=86400"}]
        return [404, "text/plain", ""]

    def _unwrap_url(self, u):
        u = str(u or "")
        for _ in range(3):
            if u.startswith("http://") or u.startswith("https://"):
                break
            n = unquote(u)
            if n == u:
                break
            u = n
        return u

    def _img_mime(self, data):
        if not data:
            return ""
        if data[:3] == b"\xff\xd8\xff":
            return "image/jpeg"
        if data[:4] == b"\x89PNG":
            return "image/png"
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return "image/webp"
        if data[:3] == b"GIF":
            return "image/gif"
        return ""

    def _img_stream(self, data):
        net = getattr(self, "net", None)
        if net is not None and hasattr(net, "stream"):
            try:
                def _gen():
                    yield data
                return net.stream(_gen())["stream"]
            except Exception:
                pass
        return data

    # ---------------- 网络 ----------------

    def _req(self, url, **kw):
        net = getattr(self, "net", None)
        if net is not None:
            try:
                opts = {"timeout": kw.get("timeout", 12000)}
                for k in ("params", "headers", "method", "postType", "data", "body",
                          "buffer", "redirect", "callTimeout", "cookie"):
                    if k in kw and kw[k] is not None:
                        opts[k] = kw[k]
                resp = net.req(url, opts)
                return resp or {}
            except Exception:
                return {}
        fetch = getattr(self, "fetch", None)
        if fetch is not None and callable(fetch):
            try:
                headers = dict(kw.get("headers") or {})
                timeout = (kw.get("timeout") or 12000) / 1000.0
                rsp = fetch(url, headers=headers, timeout=timeout)
                content = rsp.text if hasattr(rsp, "text") else rsp.content
                return {"code": getattr(rsp, "status_code", 200), "content": content,
                        "headers": dict(getattr(rsp, "headers", {}) or {}), "error": None}
            except Exception:
                pass
        return self._req_urllib(url, **kw)

    def _req_urllib(self, url, **kw):
        try:
            timeout = (kw.get("timeout") or 12000) / 1000.0
            headers = dict(kw.get("headers") or {})
            headers.setdefault("User-Agent", UA)
            req = urllib.request.Request(url, headers=headers)
            opener = self._opener or urllib.request
            with opener.open(req, timeout=timeout) as resp:
                raw = resp.read()
                enc = (resp.headers.get("Content-Encoding") or "").lower()
                if enc == "gzip" or raw[:2] == b"\x1f\x8b":
                    try:
                        raw = gzip.decompress(raw)
                    except Exception:
                        pass
                elif enc == "deflate":
                    try:
                        raw = zlib.decompress(raw)
                    except Exception:
                        pass
                return {"code": resp.getcode() or 0, "content": raw.decode("utf-8", "replace"),
                        "headers": dict(resp.headers), "error": None}
        except urllib.error.HTTPError as e:
            return {"code": getattr(e, "code", 0), "content": "", "headers": {}, "error": str(e)}
        except Exception as e:
            return {"code": 0, "content": "", "headers": {}, "error": str(e)}

    def _get_html(self, url, **kw):
        ck = "u:" + url
        hit = self._cache.get(ck)
        if hit and time.time() - self._cache_time.get(ck, 0) < CACHE_TTL:
            return hit
        resp = self._req(url, **kw)
        txt = ""
        if resp:
            code = resp.get("code") or 0
            if code != 404 and 200 <= code < 300:
                txt = resp.get("content", "") or ""
        if txt:
            self._cache[ck] = txt
            self._cache_time[ck] = time.time()
        return txt

    def _get_bytes(self, url, referer=None):
        if not url:
            return b""
        try:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            _op = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
            headers = {"User-Agent": UA,
                       "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
                       "Accept-Language": "zh-CN,zh;q=0.9"}
            if referer:
                headers["Referer"] = referer
            req = urllib.request.Request(url, headers=headers)
            with _op.open(req, timeout=15) as resp:
                return resp.read()
        except Exception:
            return b""


# ==================== AES-128-CBC 解密（封面用） ====================

_SBOX = [
    0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
    0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
    0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
    0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
    0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
    0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
    0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
    0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
    0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
    0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
    0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
    0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
    0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
    0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
    0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16]
_RSBOX = [
    0x52,0x09,0x6a,0xd5,0x30,0x36,0xa5,0x38,0xbf,0x40,0xa3,0x9e,0x81,0xf3,0xd7,0xfb,
    0x7c,0xe3,0x39,0x82,0x9b,0x2f,0xff,0x87,0x34,0x8e,0x43,0x44,0xc4,0xde,0xe9,0xcb,
    0x54,0x7b,0x94,0x32,0xa6,0xc2,0x23,0x3d,0xee,0x4c,0x95,0x0b,0x42,0xfa,0xc3,0x4e,
    0x08,0x2e,0xa1,0x66,0x28,0xd9,0x24,0xb2,0x76,0x5b,0xa2,0x49,0x6d,0x8b,0xd1,0x25,
    0x72,0xf8,0xf6,0x64,0x86,0x68,0x98,0x16,0xd4,0xa4,0x5c,0xcc,0x5d,0x65,0xb6,0x92,
    0x6c,0x70,0x48,0x50,0xfd,0xed,0xb9,0xda,0x5e,0x15,0x46,0x57,0xa7,0x8d,0x9d,0x84,
    0x90,0xd8,0xab,0x00,0x8c,0xbc,0xd3,0x0a,0xf7,0xe4,0x58,0x05,0xb8,0xb3,0x45,0x06,
    0xd0,0x2c,0x1e,0x8f,0xca,0x3f,0x0f,0x02,0xc1,0xaf,0xbd,0x03,0x01,0x13,0x8a,0x6b,
    0x3a,0x91,0x11,0x41,0x4f,0x67,0xdc,0xea,0x97,0xf2,0xcf,0xce,0xf0,0xb4,0xe6,0x73,
    0x96,0xac,0x74,0x22,0xe7,0xad,0x35,0x85,0xe2,0xf9,0x37,0xe8,0x1c,0x75,0xdf,0x6e,
    0x47,0xf1,0x1a,0x71,0x1d,0x29,0xc5,0x89,0x6f,0xb7,0x62,0x0e,0xaa,0x18,0xbe,0x1b,
    0xfc,0x56,0x3e,0x4b,0xc6,0xd2,0x79,0x20,0x9a,0xdb,0xc0,0xfe,0x78,0xcd,0x5a,0xf4,
    0x1f,0xdd,0xa8,0x33,0x88,0x07,0xc7,0x31,0xb1,0x12,0x10,0x59,0x27,0x80,0xec,0x5f,
    0x60,0x51,0x7f,0xa9,0x19,0xb5,0x4a,0x0d,0x2d,0xe5,0x7a,0x9f,0x93,0xc9,0x9c,0xef,
    0xa0,0xe0,0x3b,0x4d,0xae,0x2a,0xf5,0xb0,0xc8,0xeb,0xbb,0x3c,0x83,0x53,0x99,0x61,
    0x17,0x2b,0x04,0x7e,0xba,0x77,0xd6,0x26,0xe1,0x69,0x14,0x63,0x55,0x21,0x0c,0x7d]


def _aes_xtime(a):
    a <<= 1
    if a & 0x100:
        a ^= 0x11b
    return a & 0xff


def _aes_mul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _aes_xtime(a)
        b >>= 1
    return r & 0xff


def _aes_key_expansion(key):
    rcon = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36]
    w = [list(key[4 * i:4 * i + 4]) for i in range(4)]
    for i in range(4, 44):
        temp = list(w[i - 1])
        if i % 4 == 0:
            temp = temp[1:] + temp[:1]
            temp = [_SBOX[b] for b in temp]
            temp[0] ^= rcon[i // 4 - 1]
        w.append([w[i - 4][j] ^ temp[j] for j in range(4)])
    return w


def _aes_decrypt_block(block, w):
    state = [[block[r + 4 * c] for c in range(4)] for r in range(4)]

    def add_round_key(s, rnd):
        for c in range(4):
            for r in range(4):
                s[r][c] ^= w[rnd * 4 + c][r]

    def inv_shift_rows(s):
        row = list(s[1]); s[1][0], s[1][1], s[1][2], s[1][3] = row[3], row[0], row[1], row[2]
        row = list(s[2]); s[2][0], s[2][1], s[2][2], s[2][3] = row[2], row[3], row[0], row[1]
        row = list(s[3]); s[3][0], s[3][1], s[3][2], s[3][3] = row[1], row[2], row[3], row[0]

    def inv_sub_bytes(s):
        for r in range(4):
            for c in range(4):
                s[r][c] = _RSBOX[s[r][c]]

    def inv_mix_columns(s):
        for c in range(4):
            a0, a1, a2, a3 = s[0][c], s[1][c], s[2][c], s[3][c]
            s[0][c] = _aes_mul(a0, 0x0e) ^ _aes_mul(a1, 0x0b) ^ _aes_mul(a2, 0x0d) ^ _aes_mul(a3, 0x09)
            s[1][c] = _aes_mul(a0, 0x09) ^ _aes_mul(a1, 0x0e) ^ _aes_mul(a2, 0x0b) ^ _aes_mul(a3, 0x0d)
            s[2][c] = _aes_mul(a0, 0x0d) ^ _aes_mul(a1, 0x09) ^ _aes_mul(a2, 0x0e) ^ _aes_mul(a3, 0x0b)
            s[3][c] = _aes_mul(a0, 0x0b) ^ _aes_mul(a1, 0x0d) ^ _aes_mul(a2, 0x09) ^ _aes_mul(a3, 0x0e)

    add_round_key(state, 10)
    for rnd in range(9, 0, -1):
        inv_shift_rows(state)
        inv_sub_bytes(state)
        add_round_key(state, rnd)
        inv_mix_columns(state)
    inv_shift_rows(state)
    inv_sub_bytes(state)
    add_round_key(state, 0)
    return bytes(state[r][c] for c in range(4) for r in range(4))


_HAVE_CRYPTO = False
try:
    from Crypto.Cipher import AES as _PyCryptoAES
    _HAVE_CRYPTO = True
except Exception:
    _PyCryptoAES = None


def aes_cbc_raw(data, key, iv):
    """AES-128-CBC 解密，保留 PKCS7 填充（由调用方去除）。"""
    if not data or len(data) % 16 != 0:
        return b""
    if isinstance(key, str):
        key = key.encode("utf-8")
    if isinstance(iv, str):
        iv = iv.encode("utf-8")
    if _HAVE_CRYPTO:
        try:
            return _PyCryptoAES.new(key, _PyCryptoAES.MODE_CBC, iv).decrypt(data)
        except Exception:
            pass
    w = _aes_key_expansion(key)
    prev = list(iv)
    out = bytearray()
    for i in range(0, len(data), 16):
        blk = data[i:i + 16]
        dec = _aes_decrypt_block(blk, w)
        out.extend(bytes(dec[j] ^ prev[j] for j in range(16)))
        prev = list(blk)
    return bytes(out)
