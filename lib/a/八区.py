# -*- coding: utf-8 -*-
# [618视频 · 八区 独立版  更新于:2026-12-23]
# 由「九区.py」中第八区（vod 区 / tid=66）单独提取而来
# 封面修复：
#   1) 八区封面图在 zzzznnn.lkkwip.cn（部分在其他 cdn），内容是 XOR 加密图，
#      且服务器对「带 Referer 的请求」直接返回 403。原来直接原样丢给播放器，
#      既下不来也解不开，所以整块封面空白。
#      现在统一走本脚本图片代理：不带 Referer 抓取 -> 自动识别 XOR/Base64 加密
#      并还原 -> 嗅探真实 MIME -> 输出标准 JPEG。
#   2) 详情页原来 vod_pic 恒为空，现在用列表封面回填，并可从详情页/播放页兜底提取。
import json
import random
import re
import time
import ssl
import gzip
import zlib
import base64
import html as _html
import urllib.request
import urllib.error
from urllib.parse import quote, unquote, urljoin

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def proxy(self, params):
            return [404, "text/plain", ""]

        def localProxy(self, params):
            return [404, "text/plain", ""]

NAME = "618视频八区"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
PAGE_SIZE = 16
CACHE_TTL = 300

# 八区线路
SITE_DOMAINS = ["https://618706.xyz", "https://618698.xyz",
                "https://618703.xyz", "https://618353.xyz"]

ZONE_TID = "66"          # 八区主分类
PROBE_PATH = "/index.php/vod/type/id/66.html"

# 兜底分类（页面导航解析失败时使用）
FALLBACK_TYPES = [("66", "全部")]

# 封面加密还原用的密钥（站点前端 XOR 方案）
COVER_XOR_KEY = b"2019ysapp7527"
COVER_XOR_LEN = 100
COVER_XOR5A_LEN = 16

# m3u8 分流域名（站点前端同一套逻辑：v.slice(v.indexOf("/m3u8/"))）
SPLIT_HOSTS = ["6180011", "6180012", "6180013", "6180014", "6180015", "6180016", "6180017",
               "6180018", "6180019", "6180020", "6180021", "6180022", "6180023", "6180024",
               "6180025", "6180026", "6180027", "6180028", "6180029", "6180030", "6180031",
               "6180032", "6180033", "6180034", "6180035", "6180036", "6180037", "6180038", "6180039"]

PLACEHOLDER_PIC = "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIxMDAiIGhlaWdodD0iMTQwIiB2aWV3Qm94PSIwIDAgMTAwIDE0MCI+PHJlY3Qgd2lkdGg9IjEwMCIgaGVpZ2h0PSIxNDAiIGZpbGw9IiMzYTMzYTMiLz48L3N2Zz4="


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
            if html and len(html) > 1500:
                self._good = base
                return base
        return SITE_DOMAINS[0].rstrip("/")

    def _get_page(self, path, timeout=12000):
        for base in self._bases()[:4]:
            html = self._get_html(base + path, timeout=timeout)
            if html and len(html) > 800:
                self._good = base
                return html
        return ""

    # ---------------- 首页 / 分类 ----------------

    def homeContent(self, filter):
        classes = []
        seen = set()
        html = self._get_page(PROBE_PATH, timeout=8000)
        for cid, name in self._parse_nav(html):
            if cid in seen:
                continue
            seen.add(cid)
            classes.append({"type_id": cid, "type_name": name})
        if not classes:
            classes = [{"type_id": tid, "type_name": nm} for tid, nm in FALLBACK_TYPES]
        return {"class": classes, "list": []}

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        if pg < 1:
            pg = 1
        tid = str(tid or ZONE_TID)
        if not tid.isdigit():
            tid = ZONE_TID
        html = self._get_page("/index.php/vod/type/id/%s/page/%d.html" % (tid, pg))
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
            for tid in (ZONE_TID, "1"):
                html = self._get_page("/index.php/vod/type/id/%s/wd/%s/page/%d.html" % (tid, kw, pg),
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

    def _dec(self, t):
        """站点片名混淆：每个字符 ^ 128。"""
        if not t:
            return ""
        try:
            return "".join(chr(128 ^ ord(c)) for c in t)
        except Exception:
            return t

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

    def _parse_nav(self, html):
        cats = []
        seen = set()
        for m in re.finditer(r'href="/index\.php/vod/type/id/(\d+)\.html"[^>]*>([^<]*)</a>', html or ""):
            cid, raw = m.group(1), m.group(2)
            if cid in seen:
                continue
            if cid == "1":      # 站点导航里夹带的“二区”入口，八区独立版不收录
                continue
            name = self._dec(raw).strip()
            if not name:
                continue
            seen.add(cid)
            cats.append((cid, name))
        # 主分类排前面
        cats.sort(key=lambda x: 0 if x[0] == ZONE_TID else 1)
        return cats

    def _parse_list(self, html, tid=ZONE_TID):
        items = []
        if not html:
            return items
        for m in re.finditer(r'<a class="vodbox" href="([^"]+)"[^>]*>(.*?)</a>', html, re.S):
            href, inner = m.group(1), m.group(2)
            title = self._dec(self._first(r'<p class="km-script">([^<]*)</p>', inner)).strip()
            if not title:
                title = self._title_from_href(href)
            if not title:
                continue
            pic = self._first(r'data-original="([^"]+)"', inner)
            if not pic:
                pic = self._first(r'data-src="([^"]+)"', inner)
            if not pic:
                pic = self._first(r'<img[^>]+src="(https?://[^"]+)"', inner)
            items.append({"id": href, "name": title, "pic": pic.strip(),
                          "remarks": "", "tid": tid})
        return items

    def _title_from_href(self, href):
        m = re.search(r'/html/[a-z]+/([^?"]+)\.html', href or "")
        if not m:
            return ""
        return self._dec(m.group(1)).strip()

    def _vod(self, item):
        item = item or {}
        href = item.get("id") or ""
        return {
            "vod_id": self._vod_id(href, item.get("pic") or ""),
            "vod_name": item.get("name") or self._title_from_href(href) or "视频",
            "vod_pic": self._cover(item.get("pic") or ""),
            "vod_remarks": item.get("remarks") or "",
        }

    def _vod_id(self, href, pic=""):
        head = "vod|%s" % href
        if pic:
            head += "|" + quote(str(pic), safe="")
        return head

    # ---------------- 详情 ----------------

    def detailContent(self, ids):
        out = []
        for v in ids or []:
            s = str(v or "")
            href, pic = "", ""
            if s.startswith("vod|"):
                parts = s.split("|", 2)
                href = parts[1] if len(parts) > 1 else ""
                if len(parts) > 2:
                    pic = unquote(parts[2])
            elif s.startswith("/html/") or s.startswith("http"):
                href = s
            if not href:
                continue
            out.append(self._detail(href, pic))
        return {"list": out}

    def _detail(self, href, pic=""):
        name = self._title_from_href(href)
        play = self._play_from_href(href)
        html = ""
        if not play or not pic:
            try:
                if href.startswith("http"):
                    html = self._get_html(href)
                else:
                    html = self._get_page(href, timeout=10000)
            except Exception:
                html = ""
        if not play:
            play = self._extract_play_from_html(html)
        if not pic:
            pic = self._cover_from_html(html)
        if not name:
            name = self._text(self._first(r"<title>([^<]*)</title>", html)) or "视频"
        vod = {
            "vod_id": self._vod_id(href, pic),
            "vod_name": name,
            "vod_pic": self._cover(pic),
            "vod_remarks": "",
            "vod_content": "",
            "vod_play_from": "甜片社",
            "vod_play_url": ("正片$" + play) if play else "",
        }
        return vod

    def _cover_from_html(self, html):
        if not html:
            return ""
        for pat in (r'<img[^>]+data-original="(https?://[^"]+)"',
                    r'(?:src|href)="(https?://[^"]+\.(?:jpe?g|png|webp))"'):
            v = self._first(pat, html)
            if v:
                return v
        return ""

    def _play_from_href(self, href):
        m = re.search(r'\?(?:v|id|kd|m)=([^&"]+)', href or "")
        if not m:
            return ""
        return self._real_play(unquote(m.group(1)))

    def _extract_play_from_html(self, html):
        if not html:
            return ""
        pats = [
            r"const\s+mk\s*=\s*'([^']*m3u8[^']*)'",
            r'const\s+mk\s*=\s*"([^"]*m3u8[^"]*)"',
            r'url\s*:\s*["\']([^"\']+\.m3u8[^"\']*)["\']',
            r'(https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*)',
        ]
        for p in pats:
            v = self._first(p, html)
            if v:
                return self._real_play(v)
        return ""

    def _real_play(self, u):
        """站点前端逻辑：取 /m3u8/ 之后的路径，拼到 61800xx.xyz 上。"""
        u = str(u or "").strip()
        if not u:
            return ""
        if u.startswith("//"):
            u = "https:" + u
        if "cloudfront.net" in u and "/m3u8/" in u:
            i = u.index("/m3u8/")
            return "https://%s.xyz%s" % (random.choice(SPLIT_HOSTS), u[i:])
        return u

    # ---------------- 播放 ----------------

    def playerContent(self, flag, id, vipFlags):
        url = self._real_play(str(id or ""))
        if not url:
            return {"parse": 0, "msg": "播放地址获取失败"}
        return {"parse": 0, "url": url, "header": {"User-Agent": UA}}

    # ---------------- 封面（修复） ----------------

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
        return self._proxy_url({"type": "img", "url": quote(url, safe="")})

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
            hit = self._img_cache.get(url)
            if hit:
                return [200, hit[0], self._img_stream(hit[1]),
                        {"User-Agent": UA, "Cache-Control": "max-age=86400"}]
            # 关键：先不带 Referer（lkkwip 带 Referer 会 403），失败再带 Referer 重试
            raw = self._get_bytes(url)
            if not raw:
                raw = self._get_bytes(url, referer=SITE_DOMAINS[0] + "/")
            if not raw:
                return [404, "text/plain", ""]
            img = self._decode_img(raw)
            if not img:
                return [404, "text/plain", ""]
            mime = self._img_mime(img)
            if not mime:
                return [404, "text/plain", ""]
            if len(self._img_cache) > 80:
                self._img_cache.clear()
            self._img_cache[url] = (mime, img)
            return [200, mime, self._img_stream(img),
                    {"User-Agent": UA, "Cache-Control": "max-age=86400"}]
        return [404, "text/plain", ""]

    def _decode_img(self, raw):
        """把站点各种封面加密方式还原成原始图片二进制。"""
        if not raw:
            return b""
        if self._img_mime(raw):
            return raw
        cands = []
        # XOR：前 N 字节与固定 key 异或
        cands.append(self._xor(raw, COVER_XOR_LEN, COVER_XOR_KEY))
        cands.append(self._xor(raw, COVER_XOR5A_LEN, b"\x5a"))
        # Base64 包裹
        try:
            cands.append(base64.b64decode(re.sub(rb"\s", b"", raw)))
        except Exception:
            pass
        for c in cands:
            if c and self._img_mime(c):
                return c
        return b""

    def _xor(self, raw, n, key):
        if not raw or not key:
            return b""
        b = bytearray(raw)
        for i in range(min(n, len(b))):
            b[i] ^= key[i % len(key)]
        return bytes(b)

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

    def _proxy_url(self, params):
        net = getattr(self, "net", None)
        if net is not None and hasattr(self, "proxyUrl"):
            try:
                return self.proxyUrl(params, True)
            except Exception:
                pass
        if params.get("type") == "img":
            try:
                from com.github.catvod import Proxy as _CP
                base = str(_CP.getUrl(True))
                if not base.endswith("/proxy"):
                    base = base.rstrip("/") + "/proxy"
                sk = quote(str(getattr(self, "siteKey", "")), safe="")
                qs = "&".join("%s=%s" % (k, quote(str(v), safe="")) for k, v in params.items())
                return base + "?do=py&siteKey=" + sk + "&" + qs
            except Exception:
                pass
        qs = "&".join("%s=%s" % (k, quote(str(v), safe="")) for k, v in params.items())
        return "proxy://do=py" + ("&" + qs if qs else "")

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
