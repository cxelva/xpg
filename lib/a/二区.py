# -*- coding: utf-8 -*-
# [618视频 · 二区 独立版  更新于:2026-12-23]
# 由「九区.py」单独拆出「二区」，只保留该区线路与解析逻辑。
# 封面修复：封面图多为 XOR / Base64 加密且部分服务器带 Referer 就 403，
#           统一由脚本内本机图片服务解码后直接给 http 地址
#           （OK影视 / FongMi 不认 proxy://do=py 封面）。
import json
import random
import re
import time
import ssl
import gzip
import zlib
import base64
import threading
import html as _html
import urllib.request
import urllib.error
from urllib.parse import quote, unquote, parse_qs, parse_qsl, urlparse, urljoin

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def proxy(self, params):
            return [404, "text/plain", ""]

        def localProxy(self, params):
            return [404, "text/plain", ""]

NAME = "618视频二区"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
PAGE_SIZE = 20
CACHE_TTL = 300

SITE_DOMAINS = [
    "https://618977.xyz",
    "https://618319.xyz",
    "https://618979.xyz",
    "https://618415.xyz",
    "https://618744.xyz",
    "https://618285.xyz"]
KIND = "vod"
MAIN_TID = "1"
PROBE_PATH = "/index.php/vod/type/id/1.html"
FIXED_CLASSES = []
DROP_IDS = []

COMIC_IMG_API = "https://b5.xn--ruqv1b57ck8l04i31ecvcfzs0tovoonv4bff6a.xn--fiqs8s/content/comic"

SPLIT_HOSTS = ["6180011", "6180012", "6180013", "6180014", "6180015", "6180016", "6180017",
               "6180018", "6180019", "6180020", "6180021", "6180022", "6180023", "6180024",
               "6180025", "6180026", "6180027", "6180028", "6180029", "6180030", "6180031",
               "6180032", "6180033", "6180034", "6180035", "6180036", "6180037", "6180038", "6180039"]

COVER_XOR_KEY = b"2019ysapp7527"
COVER_XOR_LEN = 100
COVER_XOR5A_LEN = 16

_IMG_SRV = {"srv": None, "base": ""}
_IMG_LOCK = threading.Lock()


class Spider(BaseSpider):

    def __init__(self):
        super().__init__()
        self.name = NAME
        self.options = {}
        self._cache = {}
        self._cache_time = {}
        self._img_cache = {}
        self._good = ""
        self._aes_kv = None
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
            if html and len(html) > 1200:
                self._good = base
                return base
        return SITE_DOMAINS[0].rstrip("/")

    def _get_page(self, path, timeout=12000, minlen=800):
        for base in self._bases()[:4]:
            html = self._get_html(base + path, timeout=timeout)
            if html and len(html) > minlen:
                self._good = base
                return html
        return ""

    # ---------------- 首页 / 分类 ----------------

    def homeContent(self, filter):
        classes = []
        seen = set()
        for cid, nm in FIXED_CLASSES:
            if cid not in seen:
                seen.add(cid)
                classes.append({"type_id": cid, "type_name": nm})
        for cid, nm in self._parse_nav(self._get_page(PROBE_PATH, timeout=8000)):
            if cid in seen or cid in DROP_IDS:
                continue
            seen.add(cid)
            classes.append({"type_id": cid, "type_name": nm})
        return {"class": classes, "list": []}

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        if pg < 1:
            pg = 1
        tid = str(tid or MAIN_TID)
        items = self._fetch_list(tid, pg)
        tp = self._last_tp or (pg if len(items) < PAGE_SIZE else 9999)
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
            for tid in [MAIN_TID] + [c[0] for c in FIXED_CLASSES if c[0].isdigit()]:
                for kind in ("vod", "art"):
                    html = self._get_page("/index.php/%s/type/id/%s/wd/%s/page/%d.html"
                                          % (kind, tid, kw, pg), timeout=8000)
                    for it in self._parse_any_list(html, tid):
                        if it["id"] in seen:
                            continue
                        seen.add(it["id"])
                        out.append(it)
                    if out:
                        break
        return {"list": [self._vod(x) for x in out], "page": pg,
                "pagecount": pg if len(out) < PAGE_SIZE else 9999,
                "limit": PAGE_SIZE, "total": 999999}

    def _fetch_list(self, tid, pg):
        """取一页列表。三区这类混合区按分类号自动选 vod / art 通道。"""
        self._last_tp = 0
        arts = []
        if KIND == "comic":
            arts = ["art"]
        elif KIND == "kvkv":
            arts = ["art"]
        elif KIND == "mix":
            arts = ["vod", "art"]
            if str(tid) in ("17", "18"):
                arts = ["art"]
            elif str(tid) in ("40", "44", str(MAIN_TID)):
                arts = ["vod"]
        else:
            arts = ["vod", "art"]
        for kind in arts:
            if not str(tid).isdigit():
                # 演员名 -> 走 art 搜索
                path = "/index.php/art/type/id/5/wd/%s/page/%d.html" % (quote(tid, safe=""), pg)
            else:
                path = "/index.php/%s/type/id/%s/page/%d.html" % (kind, tid, pg)
            html = self._get_page(path)
            items = self._parse_any_list(html, tid)
            self._last_tp = self._parse_tp(html)
            if items:
                return items
        return []

    # ---------------- 解析公共 ----------------

    def _int(self, x, d=0):
        try:
            return int(x)
        except Exception:
            return d

    def _dec(self, t):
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
        return self._int(m.group(1), 0) if m else 0

    COMMON_CHARS = set("全部已完结连载中推荐热门国产欧美日韩字幕无码传媒网黄动漫韩国精品"
                       "中文黑料视频区制服诱惑自拍偷拍人妻熟女素人角色扮演少女辣妹女同"
                       "经典伦理剧情主播网红解说三级伦理片电影电视剧综艺动漫片")

    def _score(self, t):
        return sum(1 for ch in (t or "") if ch in self.COMMON_CHARS)

    def _best_text(self, raw, use_dec):
        return (self._dec(raw) if use_dec else raw).strip()

    def _parse_nav(self, html):
        html = html or ""
        rows = []
        for m in re.finditer(r'href="/index\.php/(?:vod|art)/type/id/(\d+)\.html"[^>]*>([^<]*)</a>', html):
            cid, raw = m.group(1), m.group(2)
            rows.append((cid, raw))
        actors = []
        for m in re.finditer(r'class="actor_name"[^>]*href="[^"]*?/wd/([^/"]+)/page/', html):
            nm = unquote(m.group(1)).strip()
            if nm:
                actors.append((nm, nm))
        use_dec = False
        if rows:
            raw_s = sum(self._score(r[1]) for r in rows)
            dec_s = sum(self._score(self._dec(r[1])) for r in rows)
            use_dec = dec_s > raw_s
        cats = []
        seen = set()
        for cid, raw in rows:
            name = self._best_text(raw, use_dec)
            if not name or cid in seen or cid in DROP_IDS:
                continue
            if re.match(r"^[一二三四五六七八九十]区$", name):
                continue
            seen.add(cid)
            cats.append((cid, name))
        for cid, nm in actors:
            if cid in seen:
                continue
            seen.add(cid)
            cats.append((cid, nm))
        main = str(MAIN_TID)
        cats.sort(key=lambda x: 0 if x[0] == main else 1)
        return cats

    def _parse_any_list(self, html, tid=""):
        for fn in (self._parse_vodbox, self._parse_figure, self._parse_kvkv, self._parse_comic):
            items = fn(html, tid)
            if items:
                return items
        return []

    def _parse_vodbox(self, html, tid=""):
        items = []
        for m in re.finditer(r'<a class="vodbox" href="([^"]+)"[^>]*>(.*?)</a>', html or "", re.S):
            href, inner = m.group(1), m.group(2)
            title = self._dec(self._first(r'<p class="km-script">([^<]*)</p>', inner)).strip()
            if not title:
                title = self._title_from_href(href)
            if not title:
                continue
            items.append({"id": href, "name": title, "pic": self._pic_of(inner),
                          "remarks": "", "tid": tid})
        return items

    def _parse_figure(self, html, tid=""):
        items = []
        for m in re.finditer(r'<a[^>]+href="(/html/[^"]+)"[^>]*>(.*?)</a>', html or "", re.S):
            href, inner = m.group(1), m.group(2)
            if "/html/kvkv/" in href:
                continue
            title = self._dec(self._first(r'class="km-script"[^>]*>([^<]*)<', inner)).strip()
            if not title:
                title = self._dec(self._first(r"<figcaption[^>]*>([^<]*)<", inner)).strip()
            if not title:
                title = self._title_from_href(href)
            if not title:
                continue
            items.append({"id": href, "name": title, "pic": self._pic_of(inner),
                          "remarks": "", "tid": tid})
        return items

    def _parse_kvkv(self, html, tid=""):
        items = []
        for m in re.finditer(r'<a href="(/html/kvkv/[^"]+)"[^>]*>(.*?)</a>', html or "", re.S):
            href, inner = m.group(1), m.group(2)
            title = self._dec(self._first(r'km-script[^>]*>([^<]*)<', inner)).strip()
            if not title:
                title = self._title_from_href(href)
            if not title:
                continue
            pic = self._first(r'data-cover="([^"]+)"', inner) or self._pic_of(inner)
            items.append({"id": href, "name": title, "pic": pic.strip(),
                          "remarks": "", "tid": tid, "kvkv": True})
        return items

    def _parse_comic(self, html, tid=""):
        items = []
        for m in re.finditer(r'<li><a href="(/index\.php/art/detail/id/\d+\.html)"[^>]*>(.*?)</a>',
                             html or "", re.S):
            href, inner = m.group(1), m.group(2)
            title = self._text(self._first(r'<div class="title">([^<]*)</div>', inner))
            if not title:
                title = self._text(self._first(r"<h3[^>]*>(.*?)</h3>", inner))
            if not title:
                continue
            items.append({"id": href, "name": title, "pic": self._pic_of(inner),
                          "remarks": "", "tid": tid, "comic": True})
        return items

    def _pic_of(self, inner):
        for pat in (r'data-original="([^"]+)"', r'data-cover="([^"]+)"',
                    r'data-src="([^"]+)"', r'<img[^>]+src="(https?://[^"]+)"'):
            v = self._first(pat, inner)
            if v:
                return v.strip()
        return ""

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
        head = "v|%s" % href
        if pic:
            head += "|" + quote(str(pic), safe="")
        return head

    # ---------------- 详情 ----------------

    def detailContent(self, ids):
        out = []
        for v in ids or []:
            s = str(v or "")
            href, pic = "", ""
            if s.startswith("v|"):
                parts = s.split("|", 2)
                href = parts[1] if len(parts) > 1 else ""
                if len(parts) > 2:
                    pic = unquote(parts[2])
            elif s.startswith("/") or s.startswith("http"):
                href = s
            if not href:
                continue
            vod = self._comic_detail(href, pic) if "/art/detail/" in href else self._video_detail(href, pic)
            if vod:
                out.append(vod)
        return {"list": out}

    def _page_html(self, href):
        if href.startswith("http"):
            return self._get_html(href)
        return self._get_page(href, timeout=10000)

    def _video_detail(self, href, pic=""):
        name = self._title_from_href(href)
        play = self._play_from_href(href)
        html = ""
        if not play or not pic:
            html = self._page_html(href)
        if not play:
            play = self._extract_play_from_html(html)
        if not pic:
            pic = self._cover_from_html(html)
        if not name:
            name = self._text(self._first(r"<title>([^<]*)</title>", html)) or "视频"
        return {
            "vod_id": self._vod_id(href, pic),
            "vod_name": name,
            "vod_pic": self._cover(pic),
            "vod_remarks": "",
            "vod_content": "",
            "vod_play_from": "🔞甜片社",
            "vod_play_url": ("正片$" + play) if play else "",
        }

    def _comic_detail(self, href, pic=""):
        html = self._page_html(href)
        title = self._text(self._first(r"<title>([^<]*)</title>", html))
        eps = []
        em = re.search(r"const episodes\s*=\s*(\[.*?\])\s*;", html, re.S)
        if em:
            try:
                eps = json.loads(re.sub(r",\s*]", "]", em.group(1)))
            except Exception:
                eps = []
        lines = []
        for i, ep in enumerate(eps):
            num = str(ep.get("number") or "").strip()
            if not num:
                continue
            nm = self._safe(ep.get("title") or ("第%d话" % (i + 1)))
            pages = self._int(ep.get("pages"), 0)
            lines.append("%s$%s||%d" % (nm, num, pages))
        if not pic:
            pic = self._first(r'const imageUrl = \'([^\']+)\'', html) or self._cover_from_html(html)
        return {
            "vod_id": self._vod_id(href, pic),
            "vod_name": title or "漫画",
            "vod_pic": self._cover(pic),
            "vod_remarks": "共%d话" % len(lines),
            "vod_content": "",
            "vod_play_from": "漫画",
            "vod_play_url": "#".join(lines),
        }

    def _safe(self, t):
        return str(t or "").replace("$", "＄").replace("#", "＃").strip()

    def _cover_from_html(self, html):
        if not html:
            return ""
        for pat in (r'<img[^>]+data-original="(https?://[^"]+)"',
                    r'<img[^>]+data-cover="(https?://[^"]+)"',
                    r'(?:src|href)="(https?://[^"]+\.(?:jpe?g|png|webp))"'):
            v = self._first(pat, html)
            if v:
                return v
        return ""

    def _play_from_href(self, href):
        m = re.search(r'\?(?:v|id|kd)=([^&"]+)', href or "")
        if m:
            return self._real_play(unquote(m.group(1)))
        m = re.search(r'\?m=([^&"]+)', href or "")
        if m:
            return self._fix_play(m.group(1))
        return ""

    def _extract_play_from_html(self, html):
        for p in (r"const\s+mk\s*=\s*'([^']*m3u8[^']*)'",
                  r'const\s+mk\s*=\s*"([^"]*m3u8[^"]*)"',
                  r'url\s*:\s*["\']([^"\']+\.m3u8[^"\']*)["\']',
                  r'(https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*)'):
            v = self._first(p, html)
            if v:
                return self._real_play(v)
        return ""

    def _real_play(self, u):
        u = str(u or "").strip()
        if not u:
            return ""
        if u.startswith("//"):
            u = "https:" + u
        if "cloudfront.net" in u and "/m3u8/" in u:
            return "https://%s.xyz%s" % (random.choice(SPLIT_HOSTS), u[u.index("/m3u8/"):])
        return u

    def _fix_play(self, u):
        u = str(u or "").strip()
        if not u:
            return ""
        if u.startswith("http"):
            return u
        if u.startswith("//"):
            return "https:" + u
        return "https://618791.xyz/web" + (u if u.startswith("/") else "/" + u)

    # ---------------- 播放 ----------------

    def playerContent(self, flag, id, vipFlags):
        raw = str(id or "")
        if "||" in raw:
            head, tail = raw.split("||", 1)
            m = re.search(r"(\d+)-(\d+)", head)
            pages = self._int(tail, 0)
            if m and pages > 0:
                return {"parse": 0,
                        "url": self._proxy_url({"type": "comicm3u8", "c": m.group(1),
                                                "e": m.group(2), "p": str(pages)}),
                        "header": {"User-Agent": UA}}
        url = raw
        if "reqplay" in url:
            real = self._resolve_reqplay(url)
            if not real:
                return {"parse": 0, "msg": "播放地址获取失败"}
            url = real
        elif url and not url.startswith("http"):
            url = self._fix_play(url)
        url = self._real_play(url)
        if not url:
            return {"parse": 0, "msg": "播放地址获取失败"}
        return {"parse": 0, "url": url, "header": {"User-Agent": UA}}

    def _resolve_reqplay(self, api):
        try:
            j = json.loads(self._get_html(api))
        except Exception:
            return ""
        d = j.get("data") or {}
        if j.get("retcode") == 3:
            u = d.get("httpurl_preview") or d.get("httpurl") or ""
        else:
            u = d.get("httpurl") or ""
        return str(u or "").replace("?300", "")

    # ---------------- 封面 ----------------

    def _cover(self, url):
        url = str(url or "").strip()
        if not url:
            return ""
        if url.startswith("data:"):
            return url
        if url.startswith("//"):
            url = "https:" + url
        if url.startswith("/"):
            url = self._base() + url
        if not url.startswith("http"):
            return ""
        base = self._ensure_img_server()
        if base:
            return base + "/img?url=" + quote(url, safe="")
        return self._proxy_url({"type": "img", "url": quote(url, safe="")})

    def _cover_bytes(self, url):
        hit = self._img_cache.get(url)
        if hit:
            return hit[1]
        img = self._fetch_img(url)
        mime = self._img_mime(img)
        if img and mime:
            if len(self._img_cache) > 80:
                self._img_cache.clear()
            self._img_cache[url] = (mime, img)
            return img
        return b""

    def _fetch_img(self, url):
        ref = self._base() + "/"
        net = getattr(self, "net", None)
        if net is not None:
            for hdr in ({"User-Agent": UA, "Referer": ref}, {"User-Agent": UA}):
                try:
                    r = net.req(url, {"headers": hdr, "buffer": 3, "timeout": 15000}) or {}
                    c = r.get("content")
                    if isinstance(c, (bytes, bytearray)) and len(c) > 200:
                        img = self._decode_img(bytes(c))
                        if img:
                            return img
                except Exception:
                    pass
        return self._decode_img(self._get_bytes(url, referer=ref))

    def _decode_img(self, raw):
        if not raw:
            return b""
        if self._img_mime(raw):
            return raw
        cands = [self._xor(raw, COVER_XOR_LEN, COVER_XOR_KEY),
                 self._xor(raw, COVER_XOR5A_LEN, b"\x5a")]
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

    def _ensure_img_server(self):
        if _IMG_SRV["base"]:
            return _IMG_SRV["base"]
        with _IMG_LOCK:
            if _IMG_SRV["base"]:
                return _IMG_SRV["base"]
            try:
                from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
                spider = self

                class _ImgHandler(BaseHTTPRequestHandler):
                    def do_GET(self):
                        try:
                            qs = parse_qs(urlparse(self.path).query)
                            u = (qs.get("url") or [""])[0]
                            if not u:
                                self.send_error(400)
                                return
                            res = spider._do_proxy({"type": qs.get("t", ["img"])[0], "url": u,
                                                    "c": qs.get("c", [""])[0],
                                                    "e": qs.get("e", [""])[0],
                                                    "n": qs.get("n", ["1"])[0],
                                                    "p": qs.get("p", ["0"])[0]})
                            if isinstance(res, (list, tuple)) and len(res) >= 3:
                                code, ctype, body = res[0], res[1], res[2]
                            else:
                                code, ctype, body = 404, "text/plain", b""
                            if hasattr(body, "read"):
                                body = body.read()
                            if isinstance(body, str):
                                body = body.encode("utf-8")
                            body = body or b""
                            self.send_response(int(code or 200))
                            self.send_header("Content-Type", ctype or "application/octet-stream")
                            self.send_header("Content-Length", str(len(body)))
                            self.send_header("Cache-Control", "max-age=1800")
                            self.end_headers()
                            if self.command != "HEAD":
                                self.wfile.write(body)
                        except Exception:
                            try:
                                self.send_error(500)
                            except Exception:
                                pass

                    def log_message(self, *args):
                        pass

                srv = ThreadingHTTPServer(("127.0.0.1", 0), _ImgHandler)
                srv.daemon_threads = True
                threading.Thread(target=srv.serve_forever, daemon=True).start()
                _IMG_SRV["srv"] = srv
                _IMG_SRV["base"] = "http://127.0.0.1:%d" % srv.server_address[1]
            except Exception:
                _IMG_SRV["base"] = ""
        return _IMG_SRV["base"]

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

    def _proxy_url(self, params):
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

    # ---------------- 代理 ----------------

    def proxy(self, params):
        return self._do_proxy(params)

    def localProxy(self, params):
        return self._do_proxy(params)

    def _do_proxy(self, params):
        if isinstance(params, str):
            s = params.strip()
            try:
                params = json.loads(s) if s.startswith("{") else dict(parse_qsl(s.lstrip("?")))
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
                return [404, "text/plain", "", {"Cache-Control": "no-store"}]
            return [200, self._img_mime(img), self._img_stream(img),
                    {"User-Agent": UA, "Cache-Control": "max-age=86400"}]
        if t == "comicm3u8":
            c, e = params.get("c") or "", params.get("e") or ""
            pages = self._int(params.get("p"), 0)
            lines = ["#EXTM3U", "#EXT-X-VERSION:3", "#EXT-X-TARGETDURATION:9",
                     "#EXT-X-MEDIA-SEQUENCE:0"]
            for n in range(1, pages + 1):
                lines.append("#EXTINF:9.000,")
                lines.append(self._proxy_url({"type": "comicimg", "c": c, "e": e, "n": str(n)}))
            lines.append("#EXT-X-ENDLIST")
            return [200, "application/vnd.apple.mpegurl", "\n".join(lines) + "\n",
                    {"User-Agent": UA}]
        if t == "comicimg":
            c, e, n = params.get("c") or "", params.get("e") or "", params.get("n") or "1"
            txt = self._get_raw("%s/%s/%s/%s" % (COMIC_IMG_API, c, e, n))
            if not txt:
                return [404, "text/plain", ""]
            try:
                raw = base64.b64decode(txt.strip())
            except Exception:
                return [404, "text/plain", ""]
            mime = self._img_mime(raw)
            if not mime:
                return [404, "text/plain", ""]
            return [200, mime, self._img_stream(raw), {"User-Agent": UA}]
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
                return net.req(url, opts) or {}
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

    def _get_raw(self, url):
        resp = self._req(url, buffer=3, timeout=12000)
        if resp and (200 <= (resp.get("code") or 0) < 300):
            c = resp.get("content")
            if isinstance(c, bytes):
                return c.decode("utf-8", "replace")
            return c or ""
        return ""

    def _get_bytes(self, url, referer=None):
        if not url:
            return b""
        ua_mobile = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
                     "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
        alt = url.replace("https://", "http://", 1) if url.startswith("https://") else ""
        tries = [(url, UA, referer), (url, UA, None)]
        if alt:
            tries.append((alt, UA, None))
        tries.append((url, ua_mobile, referer))
        deadline = time.time() + 40
        for u, ua, ref in tries:
            left = deadline - time.time()
            if left < 3:
                break
            try:
                ctx = ssl.create_default_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                _op = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
                headers = {"User-Agent": ua,
                           "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
                           "Accept-Language": "zh-CN,zh;q=0.9"}
                if ref:
                    headers["Referer"] = ref
                req = urllib.request.Request(u, headers=headers)
                with _op.open(req, timeout=min(15, left)) as resp:
                    b = resp.read()
                    if b and len(b) > 200:
                        return b
            except Exception:
                continue
        return b""
