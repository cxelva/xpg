# -*- coding: utf-8 -*-
# 大米星球 (www.cbdsqw.com) OK壳子 py 源
# 分类: /list-{slug}/  播放: /4kplay/{id}s-{n}.html
# 分类 slug 与翻页格式运行时从页面解析，解析不到用内置兜底
# 注: 沙箱 IP 被站点 403，未能实测，靠手机端验证
import re
import json
import html as _html
from urllib.parse import urljoin, quote, unquote

try:
    import requests
except Exception:
    requests = None

from base.spider import Spider


class Spider(Spider):
    HOST = "https://www.cbdsqw.com"
    UA = ("Mozilla/5.0 (Linux; Android 12; FIN-AL60a) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36")
    FALLBACK = [
        ("AV短剧", "av"), ("清纯嫩模", "nenmo"), ("AV女星", "nvxing"),
        ("欧美系列", "euro"), ("撸撸精品", "lulu"), ("主播直播", "zhibo"),
        ("综合W码", "wma"), ("中文字幕", "zhongzi"), ("重口调教", "zhongkou"),
        ("精品专区", "jingpin"), ("互换交流", "huhuan"), ("吃瓜黑料", "chigua"),
        ("日韩系列", "rihan"), ("国产系列", "guochan"),
    ]

    def getName(self):
        return "💥大米星球💥"

    def init(self, extend=""):
        self.host = self.HOST
        if extend:
            for part in str(extend).split("&"):
                if part.startswith("host="):
                    self.host = part[5:].rstrip("/")
        self._classes = None
        self._page_tpl = {}

    def _headers(self):
        return {"User-Agent": self.UA, "Referer": self.host + "/",
                "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9"}

    def _txt(self, url, timeout=10):
        if requests is not None:
            try:
                r = requests.get(url, headers=self._headers(), timeout=timeout)
                if r.status_code == 200 and r.content:
                    return r.content.decode("utf-8", "ignore")
            except Exception:
                pass
        try:
            import urllib.request
            req = urllib.request.Request(url, headers=self._headers())
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "ignore")
        except Exception:
            return ""

    def _clean(self, s):
        s = _html.unescape(s or "")
        s = re.sub(r"<[^>]+>", "", s)
        return re.sub(r"\s+", " ", s).strip()

    def _discover_classes(self, page_html):
        found, seen = [], set()
        for m in re.finditer(r'href="[^"]*/list-([a-z0-9_-]+)/?"[^>]*>(.*?)</a>',
                             page_html, re.S | re.I):
            slug, name = m.group(1), self._clean(m.group(2))
            name = re.sub(r"^\d+\s*", "", name)
            if slug in seen or not name or len(name) > 12:
                continue
            seen.add(slug)
            found.append((name, slug))
        return found

    def _get_classes(self):
        if self._classes:
            return self._classes
        home = self._txt(self.host + "/")
        found = self._discover_classes(home) if home else []
        self._classes = found if len(found) >= 5 else self.FALLBACK
        return self._classes

    def _pic(self, inner, window):
        for src in (inner, window):
            for pat in (r'(?:data-original|data-src|data-echo|data-lazy|data-url)="([^"]+)"',
                        r'<img[^>]+src="([^"]+)"',
                        r'url\((?:&quot;|")?([^)"\']+)'):
                m = re.search(pat, src, re.I)
                if m:
                    u = _html.unescape(m.group(1)).strip()
                    if u and "placeholder" not in u and "loading" not in u:
                        return urljoin(self.host + "/", u)
        return ""

    def _parse_list(self, page_html):
        items, seen = [], set()
        # 详情/播放链接: /4kplay/{id}s-{n}.html 或 /4kdetail/{id}.html 等
        pat = re.compile(r'<a[^>]+href="([^"]*/(?:4kplay|4kdetail|play|detail|vod)/[^"]+)"([^>]*)>(.*?)</a>',
                         re.S | re.I)
        for m in pat.finditer(page_html):
            href, attrs, inner = m.group(1), m.group(2), m.group(3)
            vid = re.search(r"/(\d+)[a-z]?-\d+\.html|/(\d+)\.html", href)
            if not vid:
                continue
            key = vid.group(1) or vid.group(2)
            if key in seen:
                continue
            tm = re.search(r'title="([^"]+)"', attrs + inner)
            am = re.search(r'alt="([^"]+)"', inner)
            name = self._clean(tm.group(1) if tm else (am.group(1) if am else inner))
            if not name:
                continue
            seen.add(key)
            window = page_html[max(0, m.start() - 600):m.end() + 200]
            items.append({"vod_id": urljoin(self.host + "/", href),
                          "vod_name": name,
                          "vod_pic": self._pic(inner, window),
                          "vod_remarks": ""})
        return items

    def _page_url(self, slug, pg, page_html=None):
        if pg <= 1:
            return "%s/list-%s/" % (self.host, slug)
        tpl = self._page_tpl.get(slug)
        if tpl:
            return tpl.replace("{pg}", str(pg))
        # 从当前页分页链接里学格式
        if page_html:
            for m in re.finditer(r'href="([^"]*list-%s[^"]*)"' % re.escape(slug),
                                 page_html, re.I):
                u = m.group(1)
                mm = re.search(r"([-/=_])(\d+)(\.html|/)?$", u)
                if mm and int(mm.group(2)) >= 2:
                    tpl = urljoin(self.host + "/", u)
                    tpl = tpl[:tpl.rfind(mm.group(2))] + "{pg}" + tpl[tpl.rfind(mm.group(2)) + len(mm.group(2)):]
                    self._page_tpl[slug] = tpl
                    return tpl.replace("{pg}", str(pg))
        return "%s/list-%s-%d/" % (self.host, slug, pg)

    def _pagecount(self, page_html, pg):
        nums = [int(n) for n in re.findall(r"list-[a-z0-9_-]+[-/=_](\d+)", page_html, re.I)]
        if nums:
            return max(max(nums), pg)
        if re.search(r"下一页|next", page_html, re.I):
            return pg + 1
        return pg

    def homeContent(self, filter):
        home = self._txt(self.host + "/")
        found = self._discover_classes(home) if home else []
        classes = found if len(found) >= 5 else self.FALLBACK
        self._classes = classes
        return {"class": [{"type_id": s, "type_name": n} for n, s in classes],
                "list": self._parse_list(home) if home else []}

    def homeVideoContent(self):
        home = self._txt(self.host + "/")
        return {"list": self._parse_list(home) if home else []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        url = self._page_url(str(tid), pg)
        page = self._txt(url)
        if not page and pg > 1:
            # 翻页格式猜错时换常见格式重试
            for alt in ("%s/list-%s/%d/" % (self.host, tid, pg),
                        "%s/list-%s/?page=%d" % (self.host, tid, pg),
                        "%s/list-%s-%d.html" % (self.host, tid, pg)):
                page = self._txt(alt)
                if page:
                    break
        lst = self._parse_list(page) if page else []
        return {"list": lst, "page": pg,
                "pagecount": self._pagecount(page, pg) if page else pg,
                "limit": len(lst), "total": 0}

    def detailContent(self, ids):
        url = ids[0]
        page = self._txt(url)
        title = ""
        tm = re.search(r"<title>(.*?)</title>", page, re.S | re.I)
        if tm:
            title = self._clean(tm.group(1)).split("-")[0].split("_")[0].strip()
        pic = ""
        om = re.search(r'property="og:image"[^>]+content="([^"]+)"', page, re.I)
        if om:
            pic = urljoin(self.host + "/", _html.unescape(om.group(1)))
        # 选集: 页面里所有同 id 的播放链接
        eps, seen = [], set()
        base = re.search(r"/(\d+)[a-z]?-\d+\.html", url)
        for m in re.finditer(r'href="([^"]*/4kplay/(\d+)[a-z]?-(\d+)\.html)"[^>]*>(.*?)</a>',
                             page, re.S | re.I):
            if base and m.group(2) != base.group(1):
                continue
            n = int(m.group(3))
            if n in seen:
                continue
            seen.add(n)
            label = self._clean(m.group(4)) or ("第%d集" % n)
            eps.append((n, "%s$%s" % (label, urljoin(self.host + "/", m.group(1)))))
        if not eps:
            eps = [(1, "播放$" + url)]
        eps.sort()
        return {"list": [{"vod_id": url, "vod_name": title or "🔞久久",
                          "vod_pic": pic,
                          "vod_play_from": "🔞久久",
                          "vod_play_url": "#".join(e for _, e in eps)}]}

    def searchContent(self, key, quick, pg="1"):
        pg = int(pg or 1)
        kw = quote(key)
        for tpl in ("/search/%s-%d.html", "/search-%s-%d.html",
                    "/?s=%s", "/vod/search-%s-%d.html"):
            url = self.host + (tpl % ((kw, pg) if tpl.count("%") == 2 else (kw,)))
            page = self._txt(url)
            lst = self._parse_list(page) if page else []
            if lst:
                return {"list": lst, "page": pg,
                        "pagecount": pg + 1 if len(lst) >= 20 else pg}
        return {"list": [], "page": pg, "pagecount": pg}

    def _probe_media(self, url):
        try:
            head = self._txt(url, timeout=8)[:200]
            return "#EXTM3U" in head
        except Exception:
            return False

    def playerContent(self, flag, id, vipFlags):
        page = self._txt(id)
        stream = ""
        # 播放地址藏在 data-umbra-source 的 base64 里
        dm = re.search(r'data-[a-z-]*source="([A-Za-z0-9+/=]{20,})"', page)
        if dm:
            try:
                import base64
                dec = base64.b64decode(dm.group(1)).decode("utf-8", "ignore")
                if dec.startswith("http"):
                    stream = dec.strip()
            except Exception:
                pass
        pm = re.search(r"player_aaaa\s*=\s*(\{.*?\})\s*</script>", page, re.S)
        if pm:
            try:
                data = json.loads(pm.group(1))
                u = data.get("url", "")
                enc = data.get("encrypt", 0)
                if enc == 1:
                    u = unquote(u)
                elif enc == 2:
                    import base64
                    u = unquote(base64.b64decode(u).decode("utf-8", "ignore"))
                stream = u
            except Exception:
                pass
        if not stream:
            flat = page.replace("\\/", "/")
            m = re.search(r'https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*', flat)
            if m:
                stream = _html.unescape(m.group(0))
        if not stream:
            flat = page.replace("\\/", "/")
            m = re.search(r'https?://[^\s"\'<>]+\.mp4[^\s"\'<>]*', flat)
            if m:
                stream = _html.unescape(m.group(0))
        if not stream:
            # iframe 内嵌播放器: 跟进去再找
            im = re.search(r'<iframe[^>]+src="([^"]+)"', page, re.I)
            if im:
                inner = self._txt(urljoin(id, _html.unescape(im.group(1))))
                flat = inner.replace("\\/", "/")
                m = re.search(r'https?://[^\s"\'<>]+\.(?:m3u8|mp4)[^\s"\'<>]*', flat)
                if m:
                    stream = _html.unescape(m.group(0))
        if stream:
            return {"parse": 0, "url": stream,
                    "header": {"User-Agent": self.UA, "Referer": self.host + "/"}}
        return {"parse": 1, "url": id,
                "header": {"User-Agent": self.UA, "Referer": self.host + "/"}}
