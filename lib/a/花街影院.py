# -*- coding: utf-8 -*-
import ssl
import time
import json
import re
import base64
import urllib.request
import urllib.parse
from http.cookiejar import CookieJar
import html as html_mod

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

class Spider(BaseSpider):

    def __init__(self):
        self.site_url = "https://jx2huajy55.a6.yachts"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Linux; U; Android 10; zh-CN; GM1910 Build/QKQ1.190716.003) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/100.0.4896.58 Quark/6.9.0.481 Mobile Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Connection": "keep-alive"
        }
        self.cookie_jar = CookieJar()
        self.opener = self._build_opener()
        self.cats = [("3", "黑料吃瓜"), ("4", "厂牌原创"), ("5", "国产精选"), ("6", "明星换脸"), ("7", "av解说"), ("8", "3D动漫"), ("10", "父女"), ("11", "母子"), ("12", "兄妹"), ("13", "学生"), ("14", "儿媳"), ("15", "嫂子"), ("16", "小姨"), ("17", "全家"), ("79", "缅北禁区"), ("80", "暗网"), ("81", "战争灵异"), ("82", "恶心恐怖"), ("84", "人兽乱交"), ("83", "猎奇百科"), ("85", "小朋友"), ("86", "n号房"), ("28", "国产大片"), ("87", "日韩精品"), ("31", "欧美劲爆"), ("32", "直播裸聊"), ("33", "反差母狗"), ("88", "萝莉开苞"), ("34", "三级伦理"), ("35", "探花约炮"), ("69", "AI短剧"), ("68", "ts人妖"), ("70", "制服系列"), ("76", "SM调教"), ("77", "野战车震"), ("78", "撸管必看"), ("72", "国产主播"), ("74", "同性恋"), ("66", "有声小说"), ("9", "乱伦"), ("18", "猎奇")]
        self._img_key = b"OzoTeoS7D>6Y^@z39JmD"
        self._enc_domains = (
            "cdn.bcebos.com", "vfile.meituan.net", "huaweicloudobs.ahjxjy.cn",
            "file.zhuyitai.com", "oss.zhuyitai.com", "ucloudqn.unipus.cn"
        )

    def _build_opener(self):
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        https_handler = urllib.request.HTTPSHandler(context=ctx)
        cookie_handler = urllib.request.HTTPCookieProcessor(self.cookie_jar)
        return urllib.request.build_opener(https_handler, cookie_handler)

    def _fetch(self, url, retry=1, referer=None, extra_headers=None):
        headers = dict(self.headers)
        if referer:
            headers["Referer"] = referer
        if extra_headers:
            headers.update(extra_headers)
        for i in range(retry + 1):
            try:
                req = urllib.request.Request(url, headers=headers)
                with self.opener.open(req, timeout=10) as resp:
                    raw = resp.read()
                    try:
                        html = raw.decode("utf-8", errors="ignore")
                    except Exception:
                        html = ""
                    return {"success": True, "html": html}
            except Exception:
                if i < retry:
                    time.sleep(0.3)
        return {"success": False, "html": ""}

    @staticmethod
    def _aes256_cbc_decrypt(key, iv, ct):
        try:
            from Crypto.Cipher import AES
            return AES.new(key, AES.MODE_CBC, iv).decrypt(ct)
        except Exception:
            pass
        # 纯 Python AES-256 解密兜底（宿主无 Crypto 时）
        cached = getattr(Spider, '_aes_tables', None)
        if cached:
            sbox, inv = cached
            return Spider._aes_dec_with_tables(sbox, inv, key, iv, ct)
        def _gm0(a, b):
            r = 0
            for _ in range(8):
                if b & 1:
                    r ^= a
                h = a & 0x80
                a = (a << 1) & 0xFF
                if h:
                    a ^= 0x1B
                b >>= 1
            return r
        sbox = []
        for i in range(256):
            inv_i = 0
            if i:
                for j in range(1, 256):
                    if _gm0(i, j) == 1:
                        inv_i = j
                        break
            x = inv_i
            for _ in range(4):
                x = ((x << 1) | (x >> 7)) & 0xFF
                inv_i ^= x
            sbox.append((inv_i ^ 0x63) & 0xFF)
        inv = [0] * 256
        for i, v in enumerate(sbox):
            inv[v] = i
        Spider._aes_tables = (sbox, inv)
        return Spider._aes_dec_with_tables(sbox, inv, key, iv, ct)

    @staticmethod
    def _aes_dec_with_tables(sbox, inv, key, iv, ct):
        def gm(a, b):
            r = 0
            for _ in range(8):
                if b & 1:
                    r ^= a
                h = a & 0x80
                a = (a << 1) & 0xFF
                if h:
                    a ^= 0x1B
                b >>= 1
            return r
        w = [list(key[i * 4:i * 4 + 4]) for i in range(8)]
        rc = [1, 2, 4, 8, 16, 32, 64]
        for i in range(8, 60):
            t = list(w[i - 1]); r = i % 8
            if r == 0:
                t = [sbox[t[1]] ^ rc[i // 8 - 1], sbox[t[2]], sbox[t[3]], sbox[t[0]]]
            elif r == 4:
                t = [sbox[x] for x in t]
            w.append([w[i - 8][j] ^ t[j] for j in range(4)])
        def dec_block(b):
            st = list(b)
            def ark(n):
                for i in range(16):
                    st[i] ^= w[n * 4 + (i >> 2)][i & 3]
            ark(14)
            for rnd in range(13, 0, -1):
                st[1], st[5], st[9], st[13] = st[13], st[1], st[5], st[9]
                st[2], st[6], st[10], st[14] = st[10], st[14], st[2], st[6]
                st[3], st[7], st[11], st[15] = st[7], st[11], st[15], st[3]
                for i in range(16):
                    st[i] = inv[st[i]]
                ark(rnd)
                for c in range(4):
                    a, b1, c1, d = st[4 * c:4 * c + 4]
                    st[4 * c] = gm(a, 14) ^ gm(b1, 11) ^ gm(c1, 13) ^ gm(d, 9)
                    st[4 * c + 1] = gm(a, 9) ^ gm(b1, 14) ^ gm(c1, 11) ^ gm(d, 13)
                    st[4 * c + 2] = gm(a, 13) ^ gm(b1, 9) ^ gm(c1, 14) ^ gm(d, 11)
                    st[4 * c + 3] = gm(a, 11) ^ gm(b1, 13) ^ gm(c1, 9) ^ gm(d, 14)
            st[1], st[5], st[9], st[13] = st[13], st[1], st[5], st[9]
            st[2], st[6], st[10], st[14] = st[10], st[14], st[2], st[6]
            st[3], st[7], st[11], st[15] = st[7], st[11], st[15], st[3]
            for i in range(16):
                st[i] = inv[st[i]]
            ark(0)
            return st
        out = bytearray(); prev = list(iv)
        for o in range(0, len(ct), 16):
            blk = dec_block(ct[o:o + 16])
            out += bytes(blk[i] ^ prev[i] for i in range(16))
            prev = list(ct[o:o + 16])
        return bytes(out)

    def _decode_page(self, html_data):
        if not html_data:
            return ""
        # 新版整页 AES 加密：var html=run("<base64>",[key bytes])
        m = re.search(r'var html=run\("([A-Za-z0-9+/=]+)",\[([0-9,]+)\]\)', html_data)
        if m:
            try:
                raw = base64.b64decode(m.group(1))
                key = bytes(int(x) for x in m.group(2).split(","))
                pt = self._aes256_cbc_decrypt(key, raw[:16], raw[16:])
                if pt and 1 <= pt[-1] <= 16:
                    pt = pt[:-pt[-1]]
                dec = pt.decode("utf-8", errors="ignore")
                if len(dec) > 1000:
                    return dec
            except Exception:
                pass
            return html_data
        m = re.search(r"var str = '([^']+)'", html_data)
        if not m:
            return html_data
        try:
            d1 = base64.b64decode(m.group(1)).decode("utf-8", errors="ignore")
            d2 = base64.b64decode(d1.strip()).decode("utf-8", errors="ignore")
            return d2 if len(d2) > 1000 else html_data
        except Exception:
            return html_data

    def _fetch_html(self, url, must_contain=None, referer=None):
        html_data = ""
        for _ in range(2):
            res = self._fetch(url, referer=referer)
            raw = res.get("html", "")
            html_data = self._decode_page(raw)
            if res.get("success") and (not must_contain or must_contain in html_data):
                return html_data
        return html_data

    @staticmethod
    def _clean(text):
        if not text:
            return ""
        text = html_mod.unescape(text)
        return re.sub(r"<[^>]+>", "", text).strip()

    def _abs_url(self, url):
        if not url:
            return ""
        url = url.strip().replace("://jipinvipimage.com/", "://www.jipinvipimage.com/")
        if url.startswith("http"):
            return url
        if url.startswith("//"):
            return "https:" + url
        return urllib.parse.urljoin(self.site_url, url)

    def _is_enc_pic(self, url):
        u = (url or "").lower()
        return any(d in u for d in self._enc_domains) or u.endswith(".txt")

    def _proxy_pic(self, url):
        url = self._abs_url(url)
        if not url:
            return ""
        if not self._is_enc_pic(url):
            return url
        try:
            base = self.getProxyUrl()
        except Exception:
            base = ""
        if not base:
            return url
        sep = "&" if "?" in base else "?"
        return "%s%surl=%s" % (base, sep, urllib.parse.quote(url, safe=""))

    def _proxy_play(self, url):
        try:
            base = self.getProxyUrl()
        except Exception:
            base = ""
        if not base:
            return url
        sep = "&" if "?" in base else "?"
        out = "%smode=play&url=%s" % (base + sep, urllib.parse.quote(url, safe=""))
        sk = getattr(self, "siteKey", "") or getattr(self, "site_key", "")
        if sk and "siteKey=" not in out:
            out += "&siteKey=" + urllib.parse.quote(str(sk), safe="")
        out += "&format=.m3u8"
        return out

    def _extract_cover(self, inner):
        if not inner:
            return ""
        cands = []
        for im in re.finditer(r"<img[^>]+>", inner, re.I):
            tag = im.group(0)
            for attr in ("data-original", "data-src", "data-lazy-src", "data-echo", "srcset", "src"):
                am = re.search(r'%s\s*=\s*["\']([^"\']+)["\']' % attr, tag, re.I)
                if not am:
                    continue
                cand = am.group(1).strip().split()[0]
                if not cand or cand.startswith("data:"):
                    continue
                low = cand.lower()
                if any(k in low for k in ("loading.gif", "placeholder", "blank.", "pixel.", "spinner", "faiusr.com")):
                    continue
                cands.append(cand)
        for cand in cands:
            if self._is_enc_pic(cand):
                return self._proxy_pic(cand)
        for cand in cands:
            low = cand.lower()
            if any(low.endswith(ext) or ext in low for ext in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".txt")):
                return self._proxy_pic(cand) if self._is_enc_pic(cand) else self._abs_url(cand)
        return self._proxy_pic(cands[0]) if cands else ""

    def _parse_vod_list(self, html_data):
        cards, seen = [], set()
        if not html_data:
            return cards
        for m in re.finditer(r'<li[^>]*class="[^"]*content-item[^"]*"[^>]*>(.*?)</li>', html_data, re.S | re.I):
            inner = m.group(1)
            am = re.search(r'href="(/index\.php/vod/detail/id/(\d+)\.html)"', inner)
            if not am:
                continue
            vid = am.group(2)
            if vid in seen:
                continue
            seen.add(vid)
            title = ""
            tm = re.search(r'title="([^"]{2,120})"', inner)
            if tm:
                title = tm.group(1).strip()
            title = self._clean(title)
            if not title:
                continue
            pic = self._extract_cover(inner)

            rm_match = re.search(r'<span[^>]+class=[\'"][^\'"]*remarks[^\'"]*[\'"][^>]*>([^<]+)</span>', inner, re.I)
            raw_rm = rm_match.group(1).strip() if rm_match else ""
            remarks = "🔞甜片社 | %s" % raw_rm if raw_rm else "🔞甜片社"

            cards.append({
                "vod_id": "hj@@" + vid + "@@" + urllib.parse.quote(title[:60], safe=""),
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": remarks,
                "style": {"type": "rect", "ratio": 1.78}
            })

        if not cards:
            for m in re.finditer(r'href="(/index\.php/vod/detail/id/(\d+)\.html)"[^>]*title="([^"]{2,120})"', html_data):
                vid = m.group(2)
                if vid in seen:
                    continue
                seen.add(vid)
                seg = html_data[max(0, m.start() - 500):m.end() + 1500]
                cards.append({
                    "vod_id": "hj@@" + vid + "@@" + urllib.parse.quote(self._clean(m.group(3))[:60], safe=""),
                    "vod_name": self._clean(m.group(3)),
                    "vod_pic": self._extract_cover(seg),
                    "vod_remarks": "🔞甜片社",
                    "style": {"type": "rect", "ratio": 1.78}
                })
        return cards

    def _extract_play_url(self, html_data):
        if not html_data:
            return ""
        m = re.search(r'var player_aaaa\s*=\s*(\{.*?\})\s*</script>', html_data, re.S)
        if not m:
            m = re.search(r'var player_aaaa\s*=\s*(\{.*?\});', html_data, re.S)
        if m:
            try:
                um = re.search(r'"url"\s*:\s*"((?:[^"\\]|\\.)*)"', m.group(1))
                if um:
                    url = um.group(1).replace("\\/", "/").strip()
                    if url and self.isVideoFormat(url) and not self._is_sample(url):
                        return url
            except Exception:
                pass
        for pat in [r'"(https?://[^"]+\.m3u8[^"]*)"', r"'(https?://[^']+\.m3u8[^']*)'"]:
            for mm in re.findall(pat, html_data, re.I):
                u = mm.replace("\\/", "/")
                if self.isVideoFormat(u) and not self._is_sample(u):
                    return u
        for mm in re.findall(r'https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*', html_data, re.I):
            u = mm.replace("\\/", "/")
            if self.isVideoFormat(u) and not self._is_sample(u):
                return u
        # 新版播放器：atob 配置 -> player_config 接口 -> src 中的 m3u8
        try:
            cm = re.search(r'var C = (\{.*?\});', html_data)
            if not cm:
                am = re.search(r"atob\('([A-Za-z0-9+/=]+)'\)", html_data)
                if am:
                    dec = base64.b64decode(am.group(1)).decode("utf-8", errors="ignore")
                    cm = re.search(r'var C = (\{.*?\});', dec)
            if True:
                if cm:
                    cfg = json.loads(cm.group(1))
                    res = self._fetch(self.site_url + cfg.get("api", ""), referer=self.site_url + "/",
                                      extra_headers={"Accept": "application/json",
                                                     "X-Requested-With": "XMLHttpRequest",
                                                     "X-Mac-Player-Token": cfg.get("token", "")})
                    data = json.loads(res.get("html", "") or "{}")
                    src = data.get("src") or data.get("url") or ""
                    qm = re.search(r'[?&]url=([^&]+)', src)
                    cand = urllib.parse.unquote(qm.group(1)) if qm else src
                    if cand and self.isVideoFormat(cand):
                        return cand
                    mm = re.search(r'https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*', src)
                    if mm:
                        return mm.group(0)
        except Exception:
            pass
        return ""

    @staticmethod
    def _is_sample(url):
        low = (url or "").lower()
        return any(k in low for k in ("sample", "test", "preview", "trailer", "advert"))

    def init(self, extend=""):
        pass

    def getName(self):
        return "花街影院"

    def homeContent(self, filter):
        cats = self.cats
        try:
            html_data = self._fetch_html(self.site_url + "/")
            seen = {}
            for m in re.finditer(r'href="/index\.php/vod/type/id/(\d+)\.html"[^>]*>(.*?)</a>', html_data, re.S):
                name = self._clean(m.group(2))
                if name and len(name) <= 12:
                    seen[m.group(1)] = name
            if len(seen) >= 10:
                cats = list(seen.items())
                self.cats = cats
        except Exception:
            pass
        return {
            "class": [{"type_id": tid, "type_name": name} for tid, name in cats],
            "filters": {}
        }

    def homeVideoContent(self):
        return {"list": []}

    def _max_page(self, html_data, tid, pg):
        max_pg = pg
        for pm in re.finditer(r"/index\.php/vod/type/id/%s/page/(\d+)\.html" % tid, html_data):
            try:
                max_pg = max(max_pg, int(pm.group(1)))
            except Exception:
                pass
        return max_pg

    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        if pg <= 1:
            url = "%s/index.php/vod/type/id/%s.html" % (self.site_url, tid)
        else:
            url = "%s/index.php/vod/type/id/%s/page/%d.html" % (self.site_url, tid, pg)
        html_data = self._fetch_html(url, must_contain="vod/detail")
        cards = self._parse_vod_list(html_data)
        max_pg = self._max_page(html_data, tid, pg)
        pagecount = max_pg if max_pg > pg else (pg + 1 if cards else pg)
        return {
            "list": cards,
            "page": pg,
            "pagecount": pagecount,
            "limit": len(cards),
            "total": 0
        }

    def detailContent(self, ids):
        raw_id = str(ids[0]).strip() if ids else ""
        parts = raw_id.split("@@")
        vid = parts[1] if len(parts) > 1 else raw_id
        saved_title = urllib.parse.unquote(parts[2]) if len(parts) > 2 else ""
        if not vid:
            return {"list": []}
        vod = {
            "vod_id": raw_id if raw_id else vid,
            "vod_name": vid,
            "vod_pic": "",
            "vod_remarks": "🔞甜片社",
            "vod_actor": "🔞 不要上当受骗!",
            "vod_director": "🔞 甜片社",
            "vod_content": "🔞不要上当受骗!\n\n影片ID: %s" % vid,
            "vod_play_from": "🔞甜片社",
            "vod_play_url": "正片$%s/index.php/vod/play/id/%s/sid/1/nid/1.html" % (self.site_url, vid)
        }
        try:
            play_url = "%s/index.php/vod/play/id/%s/sid/1/nid/1.html" % (self.site_url, vid)
            ph = self._fetch_html(play_url, referer=self.site_url + "/")
            start = ph.find("var player_aaaa")
            if start >= 0:
                js = ph.find("{", start)
                if js >= 0:
                    depth, i = 0, js
                    while i < len(ph):
                        if ph[i] == "{":
                            depth += 1
                        elif ph[i] == "}":
                            depth -= 1
                            if depth == 0:
                                break
                        i += 1
                    try:
                        cfg = json.loads(ph[js:i + 1])
                        vd = cfg.get("vod_data", {})
                        if vd.get("vod_name"):
                            vod["vod_name"] = self._clean(str(vd["vod_name"]))
                    except Exception:
                        pass
            if vod["vod_name"] == vid:
                tm = re.search(r'<title>([^<]+)</title>', ph)
                if tm:
                    name = self._clean(tm.group(1)).split(" - ")[0].strip()
                    if name:
                        vod["vod_name"] = name
            m3u8 = self._extract_play_url(ph)
            if m3u8:
                vod["vod_play_url"] = "正片$%s" % m3u8
        except Exception:
            pass
        if (vod["vod_name"] in ("404", vid) or "vod/play/id/" in vod["vod_play_url"]) and saved_title:
            try:
                sr = self.searchContent(saved_title[:30], False, "1")
                for item in sr.get("list", []):
                    if item.get("vod_name", "")[:20] == saved_title[:20]:
                        new_id = item["vod_id"].split("@@")[1]
                        if new_id != vid:
                            return self.detailContent([item["vod_id"]])
            except Exception:
                pass
        return {"list": [vod]}

    def playerContent(self, flag, id, vipFlags):
        raw_id = str(id).strip()
        header = {
            "User-Agent": self.headers["User-Agent"],
            "Referer": self.site_url + "/"
        }
        if raw_id.startswith("http") and self.isVideoFormat(raw_id):
            return {"parse": 0, "url": self._proxy_play(raw_id), "header": header}
        try:
            vid = re.sub(r"\D", "", raw_id)
            if vid:
                d = self.detailContent([vid])
                ep = d["list"][0]["vod_play_url"]
                if "$" in ep:
                    u = ep.split("$", 1)[1]
                    if u.startswith("http") and self.isVideoFormat(u):
                        return {"parse": 0, "url": self._proxy_play(u), "header": header}
        except Exception:
            pass
        return {"parse": 1, "url": raw_id, "header": header}

    def searchContent(self, key, quick, pg="1"):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        kw = urllib.parse.quote(str(key).strip())
        if pg <= 1:
            url = "%s/index.php/vod/search.html?wd=%s" % (self.site_url, kw)
        else:
            url = "%s/index.php/vod/search/page/%d/wd/%s.html" % (self.site_url, pg, kw)
        html_data = self._fetch_html(url, must_contain="vod/detail")
        cards = self._parse_vod_list(html_data)
        return {
            "list": cards,
            "page": pg,
            "pagecount": pg + 1 if cards else pg,
            "limit": len(cards),
            "total": 0
        }

    def action(self, action):
        return None

    def liveContent(self):
        return {}

    def localProxy(self, params):
        # 1x1 像素透明 GIF 兜底，确保坏图时既不崩 App 也不反复重试
        blank_pixel = b"GIF89a\x01\x00\x01\x00\x80\x00\x00\xff\xff\xff\x00\x00\x00!\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
        try:
            if not isinstance(params, dict):
                params = {}
            url = (params.get("url") or params.get("pic") or "").strip()
            if not url.startswith("http"):
                return [200, "image/gif", blank_pixel]
            if params.get("mode") == "play":
                variants = [url, url + "?x=1", url.replace(".m3u8", "%2em3u8"),
                            url.replace("https://", "http://", 1)]
                for v in variants:
                    for ref in (self.site_url + "/", None):
                        res = self._fetch(v, retry=0, referer=ref)
                        text = res.get("html", "") if res.get("success") else ""
                        if "#EXTM3U" in text:
                            return [200, "application/vnd.apple.mpegurl", text.encode("utf-8")]
                return [403, "text/plain", b"playlist fetch failed"]

            req = urllib.request.Request(url, headers={
                "User-Agent": self.headers["User-Agent"],
                "Referer": self.site_url + "/",
                "Accept": "*/*"
            })
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE

            # 缩短超时时间到 3 秒，坏图快速跳过，不阻塞其他海报加载
            with urllib.request.urlopen(req, context=ctx, timeout=10) as resp:
                raw = resp.read()

            if not raw:
                return [200, "image/gif", blank_pixel]

            try:
                text = raw.decode("utf-8", errors="ignore").strip()
            except Exception:
                text = ""

            text = re.sub(r"\s+", "", text)
            try:
                binary = base64.b64decode(text) if text else raw
            except Exception:
                binary = raw

            if not binary:
                return [200, "image/gif", blank_pixel]
            if binary[:3] == b"\xff\xd8\xff":
                return [200, "image/jpeg", binary]
            if binary[:4] == b"\x89PNG":
                return [200, "image/png", binary]

            key = self._img_key
            kl = len(key)
            out = bytearray(len(binary))
            for i, b in enumerate(binary):
                out[i] = b ^ key[i % kl]

            if out[:3] == b"\xff\xd8\xff":
                mime = "image/jpeg"
            elif out[:4] == b"\x89PNG":
                mime = "image/png"
            elif out[:3] == b"GIF":
                mime = "image/gif"
            elif out[:4] == b"RIFF":
                mime = "image/webp"
            else:
                mime = "image/jpeg"

            return [200, mime, bytes(out)]
        except Exception:
            # 遇到任何 404、网络断开、超时或坏图片，直接安全返回占位图
            return [200, "image/gif", blank_pixel]

    def proxy(self, params):
        return self.localProxy(params)

    def isVideoFormat(self, url):
        u = (url or "").lower()
        return u.endswith(".m3u8") or ".m3u8?" in u

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass