# -*- coding: utf-8 -*-
# TG交流群 https://t.me/hshsjk9

import re, json, time
try:
    import requests as _requests
except Exception:
    _requests = None


class Spider:
    CATS = [
        ("j2kccf", "国产自拍"), ("195e9uu", "AI短剧"), ("nm349n", "日本无码"),
        ("1qja874", "欧美"), ("14zz2lx", "主播"),
    ]
    CAT_IDS = {c[0] for c in CATS}
    LIMIT = 24
    JUNK = re.compile("[\u034f\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff]")

    def __init__(self):
        self.site = "https://ekdr5.hqgav11.lat"
        self.name = "花千骨AV"
        self.header = {
            "User-Agent": "Mozilla/5.0 (Linux; Android 13; SM-S9080) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
            "Referer": self.site + "/",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
        self.s = self.session = self.sess = _requests.Session() if _requests else None
        self._extend = {}

    def getName(self):
        return self.name

    def init(self, extend=""):
        self._extend = {}
        if isinstance(extend, dict):
            self._extend = extend
        elif isinstance(extend, str) and extend.strip():
            try:
                e = json.loads(extend)
                if isinstance(e, dict):
                    self._extend = e
            except Exception:
                pass

    def getDependence(self):
        return []

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return {}

    def destroy(self):
        pass

    def isVideoFormat(self, url):
        if not url:
            return False
        u = str(url).lower()
        return u.endswith((".m3u8", ".mp4", ".flv", ".mkv", ".ts", ".avi")) or "m3u8" in u

    def _get(self, url, referer=None):
        h = dict(self.header)
        if referer:
            h["Referer"] = referer
        for _ in range(2):
            if self.s is not None:
                try:
                    r = self.s.get(url, headers=h, timeout=15, allow_redirects=True)
                    if r.status_code < 400:
                        return r.text
                except Exception:
                    pass
            try:
                import urllib.request
                req = urllib.request.Request(url, headers=h)
                with urllib.request.urlopen(req, timeout=15) as resp:
                    return resp.read().decode("utf-8", "ignore")
            except Exception:
                pass
            time.sleep(1)
        return ""

    def _u(self, u):
        if not u:
            return u
        u = u.strip()
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("http"):
            return u
        if u.startswith("/"):
            m = re.match(r"(https?://[^/]+)", self.site)
            return (m.group(1) if m else self.site) + u
        return self.site.rstrip("/") + "/" + u.lstrip("/")

    def _clean(self, s):
        s = re.sub(r"<zq-h[^>]*>[\s\S]*?</zq-h>", "", s or "")
        return self.JUNK.sub("", s)

    def _text(self, s):
        return self.JUNK.sub("", re.sub(r"<[^>]+>", "", self._clean(s))).strip()

    def _cats(self):
        return [{"type_id": tid, "type_name": name} for tid, name in self.CATS]

    def _items(self, html):
        out = []
        seen = set()
        for bm in re.finditer(r'<a class="card" href="(/shipin/[^"]+)"[^>]*>([\s\S]*?)</a>', html or ""):
            href, block = bm.group(1), bm.group(2)
            vid = href.split("/")[-1].split("?")[0]
            if vid in seen:
                continue
            seen.add(vid)
            tm = re.search(r'title="([^"]*)"', bm.group(0))
            title = self.JUNK.sub("", tm.group(1)).strip() if tm else ""
            if not title:
                tt = re.search(r'<div class="tt">([\s\S]*?)</div>', block)
                title = self._text(tt.group(1)) if tt else ""
            im = re.search(r'<img[^>]+src="([^"]+)"', block)
            pic = self._u(im.group(1)) if im else ""
            remarks = ""
            tg = re.search(r'<span class="tag">([\s\S]*?)</span>', block)
            if tg:
                remarks = self._text(tg.group(1))
            if not remarks:
                mt = re.search(r'<div class="mt">([\s\S]*?)</div>', block)
                if mt:
                    spans = re.findall(r"<span[^>]*>([\s\S]*?)</span>", mt.group(1))
                    if len(spans) >= 2:
                        remarks = self._text(spans[-1])
            out.append({
                "vod_id": self._u(href),
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": remarks,
            })
        return out

    def _total(self, html):
        m = re.search(r"共\s*(\d+)\s*部", self._clean(html or ""))
        return int(m.group(1)) if m else 0

    def _pagecount(self, html, total):
        if total:
            return -(-total // self.LIMIT)
        nums = [int(x) for x in re.findall(r"/channel/[^/\"]+/(\d+)", html or "")]
        nums += [int(x) for x in re.findall(r"[?&]pn=(\d+)", html or "")]
        return max(nums) if nums else 1

    def homeContent(self, filter=None):
        html = self._get(self.site)
        vod_list = self._items(html)[:30]
        return {"class": self._cats(), "filters": {}, "list": vod_list}

    def homeVideoContent(self):
        html = self._get(self.site)
        return {"list": self._items(html)[:30]}

    def categoryContent(self, tid, pg=1, filter=None, extend=None):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        tid = str(tid)
        if tid not in self.CAT_IDS:
            tid = "j2kccf"
        if pg <= 1:
            url = self.site + "/channel/" + tid
        else:
            url = self.site + "/channel/" + tid + "/" + str(pg)
        html = self._get(url)
        if not html:
            return {"list": [], "page": pg, "pagecount": pg, "limit": self.LIMIT, "total": 0}
        vod_list = self._items(html)
        total = self._total(html)
        pagecount = self._pagecount(html, total)
        if not total:
            total = pagecount * self.LIMIT
        if pagecount < pg:
            pagecount = pg
        return {"list": vod_list, "page": pg, "pagecount": pagecount, "limit": self.LIMIT, "total": total}

    def detailContent(self, ids):
        vid = ids
        if isinstance(ids, (list, tuple)):
            vid = ids[0] if ids else ""
        url = self._u(str(vid).strip())
        html = self._get(url)
        if not html:
            return {"list": []}
        title = ""
        hm = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html)
        if hm:
            seg = re.sub(r"<small[^>]*>[\s\S]*?</small>", "", hm.group(1))
            title = self._text(seg)
        pic = ""
        pm = re.search(r'<div class="info-pic">[\s\S]*?<img[^>]+src="([^"]+)"', html)
        if pm:
            pic = self._u(pm.group(1))
        if not pic:
            om = re.search(r'property="og:image" content="([^"]+)"', html)
            if om:
                pic = self._u(om.group(1))
        vtype = ""
        cm = re.search(r'<a class="meta-t" href="/channel/[^"]+">([\s\S]*?)</a>', html)
        if cm:
            vtype = self._text(cm.group(1))
        remarks = ""
        um = re.search(r"(更新至[^\s<]*)", self._clean(html))
        if um:
            remarks = um.group(1)
        year = ""
        ym = re.search(r"(\d{4})-\d{2}-\d{2}\s*更新", self._clean(html))
        if ym:
            year = ym.group(1)
        eps = []
        em = re.search(r'<div class="ep-list">([\s\S]*?)</div>', html)
        if em:
            for am in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>([\s\S]*?)</a>', em.group(1)):
                n = self._text(am.group(2))
                if n:
                    eps.append(n + "$" + self._u(am.group(1)))
        if not eps:
            eps = ["正片$" + url]
        return {"list": [{
            "vod_id": url,
            "vod_name": title,
            "vod_pic": pic,
            "vod_type": vtype,
            "vod_year": year,
            "vod_remarks": remarks,
            "vod_content": "",
            "vod_play_from": self.name,
            "vod_play_url": "#".join(eps),
        }]}

    def searchContent(self, key, quick=False, pg="1"):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        from urllib.parse import quote
        url = self.site + "/ss?q=" + quote(str(key))
        if pg > 1:
            url += "&pn=" + str(pg)
        html = self._get(url)
        if not html:
            return {"list": [], "page": pg, "pagecount": pg, "limit": self.LIMIT, "total": 0}
        vod_list = self._items(html)
        total = self._total(html)
        pagecount = self._pagecount(html, total)
        if not total:
            total = pagecount * self.LIMIT
        if pagecount < pg:
            pagecount = pg
        return {"list": vod_list, "page": pg, "pagecount": pagecount, "limit": self.LIMIT, "total": total}

    def playerContent(self, flag, ids, vipFlags=None):
        url = ids
        if isinstance(ids, (list, tuple)):
            url = ids[0] if ids else ""
        url = str(url or "").strip()
        if not url:
            return {"parse": 0, "url": "", "header": dict(self.header)}
        if not url.startswith("http"):
            url = self._u(url)
        if self.isVideoFormat(url):
            return {"parse": 0, "url": url, "header": dict(self.header)}
        html = self._get(url, referer=self.site + "/")
        if not html:
            return {"parse": 0, "url": "", "header": dict(self.header)}
        m = re.search(r'<video[^>]+data-src="([^"]+)"', html)
        if not m:
            m = re.search(r'(https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*)', html)
        found = m.group(1) if m else ""
        if not found:
            return {"parse": 0, "url": "", "header": dict(self.header)}
        return {"parse": 0, "url": self._u(found), "header": dict(self.header)}

    def localProxy(self, param):
        u = param.get("url", "") if isinstance(param, dict) else ""
        if not u:
            return [403, "text/plain", b"", None]
        if self.s is not None:
            try:
                r = self.s.get(u, headers=dict(self.header), timeout=15)
                return [200, r.headers.get("Content-Type", "application/octet-stream"), r.content, None]
            except Exception:
                pass
        try:
            import urllib.request
            req = urllib.request.Request(u, headers=dict(self.header))
            with urllib.request.urlopen(req, timeout=15) as resp:
                return [200, resp.headers.get("Content-Type", "application/octet-stream"), resp.read(), None]
        except Exception:
            return [403, "text/plain", b"", None]
