# -*- coding: utf-8 -*-
# TG交流群 https://t.me/hshsjk9
# 作者: 海豚佬

import base64
import json
import os
import random
import re
import time
import threading
import http.server
import socketserver
import urllib.parse

import requests

try:
    from base.spider import Spider as _Base
except Exception:
    _Base = object

NAME = "杏吧"
SITE = "https://m.sex8.cc"
BUNDLE = "com.xingba.web.online"
XB = "1, com.xingba.web.online"
UA = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
PS = 20

DEFAULT_LINES = {
    "center": ["https://center-server.uah8f.com", "https://center-server.u6tzv.com",
               "https://center-server.hah6w.com"],
    "social": ["https://social-server.uah8f.com", "https://social-server.u6tzv.com",
               "https://social-server.hah6w.com"],
    "search": ["https://search-server.uah8f.com", "https://search-server.u6tzv.com",
               "https://search-server.hah6w.com"],
    "media": ["https://media-server.h51y9i.com", "https://media-server.uenmdwv.com",
              "https://media-server.vusodtt.com"],
    "image": ["https://media-server.lsqxb.club"],
    "z-s3": ["https://photos.x5ewt.com"],
    "r-s3": ["https://m3u.l17pa.com"],
    "a-s3": ["https://www.weiixedbi.life/yzm_video"],
}

CATS = [
    ("180", "情爱三级"), ("307", "亚洲无码"), ("222", "亚洲有码"), ("27", "欧美性爱"),
    ("289", "卡通动漫"), ("904", "国产AV片商"), ("1196", "黑料吃瓜"), ("1199", "AI短剧"),
    ("1088", "华人短视频"), ("181", "华人网友自拍"), ("784", "专题视频"),
    ("834", "卡通动漫(转帖)"), ("142", "猎奇视频"), ("833", "欧美转帖"),
    ("1128", "亚洲有码(转帖)"), ("1127", "亚洲无码(转帖)"), ("1126", "国产AV片商(转帖)"),
    ("1125", "华人自拍(转帖)"), ("1200", "杏吧网红"), ("284", "杏吧原创视频"),
    ("1201", "国产精品AV"), ("790", "华人精品视频"), ("787", "亚洲精品有码"),
    ("785", "亚洲精品无码"), ("788", "欧美精品"), ("213", "超级资源"),
    ("462", "VR影片"), ("827", "影院热播"), ("826", "热门剧集"),
    ("1189", "原创乱伦大神"), ("1151", "玩偶姐姐"), ("1152", "刘玥"),
]

SORTS = [("new", "最新"), ("hot", "最热"), ("play", "最多播放"), ("read", "最多阅读")]

SORT_MAP = {
    "new": [{"field": "create_time", "order": "desc"}],
    "hot": [{"field": "trend.watch", "order": "desc"}],
    "play": [{"field": "trend.play", "order": "desc"}],
    "read": [{"field": "trend.read", "order": "desc"}],
}


_IMG_SRV = None
_IMG_PORT = 0


def _img_bytes(u):
    try:
        h = {"User-Agent": UA, "Referer": SITE + "/"}
        r = requests.get(u, headers=h, timeout=15)
        if r.status_code != 200 or len(r.content) < 100:
            sep = "&" if "?" in u else "?"
            r = requests.get(u + sep + "package_id=1&bundle_id=" + BUNDLE, headers=h, timeout=15)
        b = r.content
        ct = r.headers.get("Content-Type") or "image/webp"
        if len(b) > 64:
            inner = b[16:-16]
            if (inner[:4] == b"RIFF" or inner[:3] == b"\xff\xd8\xff"
                    or inner[:8] == b"\x89PNG\r\n\x1a\n"
                    or inner[:6] in (b"GIF87a", b"GIF89a")):
                return inner, ct
        return b, ct
    except Exception:
        return b"", "image/webp"


class _ImgHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            q = urllib.parse.urlparse(self.path).query
            p = urllib.parse.parse_qs(q)
            u = (p.get("u") or [""])[0]
            if not u.startswith("http"):
                self.send_response(400)
                self.end_headers()
                return
            b, ct = _img_bytes(u)
            if not b:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", ct)
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "max-age=3600")
            self.end_headers()
            self.wfile.write(b)
        except Exception:
            try:
                self.send_response(500)
                self.end_headers()
            except Exception:
                pass

    def log_message(self, fmt, *args):
        return


def _ensure_img_server():
    global _IMG_SRV, _IMG_PORT
    if _IMG_SRV is not None:
        return _IMG_PORT
    try:
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _ImgHandler)
    except Exception:
        try:
            class _TS(socketserver.ThreadingMixIn, http.server.HTTPServer):
                daemon_threads = True
            srv = _TS(("127.0.0.1", 0), _ImgHandler)
        except Exception:
            return 0
    _IMG_SRV = srv
    _IMG_PORT = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.daemon = True
    th.start()
    return _IMG_PORT


class Spider(_Base):
    def __init__(self):
        try:
            super().__init__()
        except Exception:
            pass
        self.name = NAME
        self.token = ""
        self.acc = {}
        self.lines = {k: list(v) for k, v in DEFAULT_LINES.items()}
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": UA})
        self._lines_loaded = False
        self._auth_done = False

    def getName(self):
        return self.name

    def init(self, extend=""):
        ext = str(extend or "")
        if "data" in ext:
            self._pic_mode = "data"
        self._ensure_auth()

    def isVideoFormat(self, url):
        u = str(url or "").lower()
        return ".m3u8" in u or ".mp4" in u or ".flv" in u

    def manualVideoCheck(self):
        return False

    # ---------------- 存储 ----------------
    def _acc_paths(self):
        base = os.path.dirname(os.path.abspath(__file__))
        return [os.path.join(base, "xingba_acc.json"),
                "/sdcard/Download/DSH-Go/xingba_acc.json",
                "/tmp/xingba_acc.json"]

    def _load_acc(self):
        for p in self._acc_paths():
            try:
                if os.path.exists(p):
                    with open(p, "r", encoding="utf-8") as f:
                        d = json.load(f)
                    if isinstance(d, dict):
                        self.acc = d
                        self.token = d.get("token") or ""
                        return
            except Exception:
                continue

    def _save_acc(self):
        data = dict(self.acc)
        data["token"] = self.token
        for p in self._acc_paths():
            try:
                d = os.path.dirname(p)
                if d and not os.path.isdir(d):
                    os.makedirs(d)
                with open(p, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False)
                return
            except Exception:
                continue

    # ---------------- 线路 ----------------
    def _lines_cache(self):
        base = os.path.dirname(os.path.abspath(__file__))
        return [os.path.join(base, "xingba_lines.json"),
                "/sdcard/Download/DSH-Go/xingba_lines.json",
                "/tmp/xingba_lines.json"]

    def _load_lines(self):
        if self._lines_loaded:
            return
        self._lines_loaded = True
        for p in self._lines_cache():
            try:
                if os.path.exists(p):
                    with open(p, "r", encoding="utf-8") as f:
                        d = json.load(f)
                    if d and time.time() - float(d.get("ts") or 0) < 21600:
                        self.lines.update(d.get("lines") or {})
                        return
                    break
            except Exception:
                continue

    def _fetch_bootstrap(self):
        try:
            r = self.s.get(SITE + "/api/bootstrap", timeout=20)
            j = r.json()
            dm = ((j.get("entry") or {}).get("domainModel") or {})
            for k, v in dm.items():
                if isinstance(v, list):
                    arr = []
                    for x in v:
                        x = str(x or "")
                        if x and not x.startswith("http"):
                            x = "https://" + x
                        if x:
                            arr.append(x.rstrip("/"))
                    if arr:
                        self.lines[k] = arr
            for p in self._lines_cache():
                try:
                    d = os.path.dirname(p)
                    if d and not os.path.isdir(d):
                        os.makedirs(d)
                    with open(p, "w", encoding="utf-8") as f:
                        json.dump({"ts": time.time(), "lines": self.lines}, f, ensure_ascii=False)
                    break
                except Exception:
                    continue
            return True
        except Exception:
            return False

    def _bases(self, kind):
        self._load_lines()
        return self.lines.get(kind) or DEFAULT_LINES.get(kind) or []

    def _dk(self, res, kind="media"):
        """按 storage_type + 线路拼资源地址"""
        if not isinstance(res, dict):
            return ""
        path = str(res.get("path") or "")
        name = str(res.get("name") or "")
        if not path:
            return ""
        st = res.get("storage_type", res.get("storageType", 1))
        try:
            st = int(st)
        except Exception:
            st = 1
        kinds = {1: kind, 2: "z-s3", 4: "z-s3", 5: "r-s3", 6: "a-s3"}
        base = ""
        arr = self._bases(kinds.get(st, kind)) if st != 1 else self._bases(kind)
        if arr:
            base = arr[0]
        if not base:
            base = (self._bases("z-s3") or [""])[0]
        if not base:
            return ""
        url = base.rstrip("/") + "/" + path.strip("/")
        if name:
            url += "/" + name
        return url

    # ---------------- 请求 ----------------
    def _headers(self, auth=True):
        h = {
            "User-Agent": UA,
            "Referer": SITE + "/",
            "Origin": SITE,
            "Accept": "application/json, text/plain, */*",
            "Content-Type": "application/json",
            "X-Bundle-Info": XB,
            "X-Request-ID": "%d-%d" % (int(time.time() * 1000), random.randint(0, 99999)),
        }
        if auth and self.token:
            h["Authorization"] = self.token
        return h

    def _set_token(self, tk):
        if tk and tk != self.token:
            self.token = tk
            self.acc["token"] = tk
            self._save_acc()

    def _jget(self, kind, path, method="POST", body=None, params=None, auth=True):
        for base in self._bases(kind):
            try:
                url = base + path
                if method.upper() == "POST":
                    r = self.s.post(url, json=(body if body is not None else {}),
                                    headers=self._headers(auth), timeout=20)
                else:
                    r = self.s.get(url, params=params, headers=self._headers(auth), timeout=20)
            except Exception:
                continue
            tk = r.headers.get("token") or r.headers.get("Token")
            if tk:
                self._set_token(tk)
            try:
                j = r.json()
            except Exception:
                j = None
            if isinstance(j, dict):
                code = j.get("code")
                if code == 200 or j.get("status") == "SUCCESS":
                    return j
                if code == 401:
                    return {"_auth": 1}
            if r.status_code == 401:
                return {"_auth": 1}
        if not getattr(self, "_boot_tried", False):
            self._boot_tried = True
            if self._fetch_bootstrap():
                return self._jget(kind, path, method, body, params, auth)
        return None

    def _call(self, kind, path, method="POST", body=None, params=None):
        j = self._jget(kind, path, method, body, params, True)
        if isinstance(j, dict) and j.get("_auth"):
            if self._auth(force=True):
                j = self._jget(kind, path, method, body, params, True)
        return j

    def _exp_ok(self, tk):
        try:
            p = tk.split(".")[1]
            p += "=" * (-len(p) % 4)
            d = json.loads(base64.urlsafe_b64decode(p))
            return int(d.get("exp", 0)) > time.time() + 300
        except Exception:
            return True

    def _ensure_auth(self):
        if self._auth_done and self.token and self._exp_ok(self.token):
            return
        self._load_acc()
        self._auth(force=False)
        self._auth_done = True

    def _auth(self, force=False):
        if not self.acc:
            self._load_acc()
        if (not force) and self.token and self._exp_ok(self.token) and self.acc.get("user_id"):
            return True
        uid = str(self.acc.get("user_id") or "")
        pw = str(self.acc.get("pass_word") or "")
        if uid and pw:
            j = self._jget("center", "/User/Account/Login", "POST",
                           {"user_id": uid, "pass_word": pw, "package_id": 1}, None, False)
            if j and j.get("code") == 200:
                return True
        # 游客
        self._jget("center", "/User/Account/Guest", "POST", {"package_id": 1}, None, False)
        if not self.token:
            return False
        # 一键注册
        pkg = self._jget("center", "/Entry/Common/GetPackage", "GET", None,
                         {"bundle_id": BUNDLE}, False)
        pid = ""
        try:
            pid = str(((pkg or {}).get("msg") or {}).get("user_id") or "")
        except Exception:
            pid = ""
        chars = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
        pw2 = "".join(random.choice(chars) for _ in range(12))
        j = self._jget("center", "/User/Account/AutoRegin", "POST", {
            "pid": pid, "package_id": 1, "pass_word": pw2,
            "source": 4, "domain": "m.sex8.cc",
        }, None, True)
        if j and j.get("code") == 200:
            try:
                u = (j.get("msg") or {}).get("user") or {}
                self.acc["user_id"] = str(u.get("id") or "")
                self.acc["user_name"] = str(u.get("user_name") or "")
                self.acc["pass_word"] = pw2
                self.acc["token"] = self.token
                self._save_acc()
            except Exception:
                pass
            return True
        return bool(self.token)

    # ---------------- 数据 ----------------
    def _vurl(self, v):
        res = v.get("resource") or v.get("preview") or {}
        if not res.get("path"):
            f = v.get("file") or {}
            if f.get("hash"):
                res = {"path": "/Resource/Video/" + str(f["hash"]),
                       "name": "master.m3u8", "storage_type": 1}
        if not res.get("path"):
            return ""
        name = str(res.get("name") or "master.m3u8")
        link = v.get("link") or {}
        if link.get("domain") and link.get("path"):
            return link["domain"].rstrip("/") + "/" + str(link["path"]).strip("/") + "/" + name
        return self._dk(res, "media")

    def _pic(self, u):
        if not u:
            return ""
        mode = getattr(self, "_pic_mode", "proxy")
        if mode == "data":
            try:
                b, _ct = _img_bytes(u)
                if b:
                    return "data:image/webp;base64," + base64.b64encode(b).decode()
            except Exception:
                pass
            return u
        try:
            port = _ensure_img_server()
            if port:
                return "http://127.0.0.1:%d/img?u=%s" % (port, urllib.parse.quote(u, safe=""))
        except Exception:
            pass
        return u

    def _item(self, p):
        vid = str(p.get("id") or "")
        title = str(p.get("title") or "")
        if not vid or not title:
            return None
        pic = ""
        covers = p.get("covers") or p.get("images") or []
        if covers and isinstance(covers[0], dict):
            c = covers[0]
            res = c.get("resource")
            if not res:
                f = c.get("file") or {}
                if f.get("hash"):
                    res = {"path": "/Resource/Image/" + str(f.get("hash")), "name": "origin.webp",
                           "storage_type": 1}
            pic = self._pic(self._dk(res, "image"))
        dur = 0
        vids = p.get("videos") or []
        if vids:
            try:
                dur = int(float(vids[0].get("info", {}).get("duration") or 0))
            except Exception:
                dur = 0
        remark = ""
        if dur:
            remark = "%d:%02d" % (dur // 60, dur % 60)
        elif (p.get("price") or {}).get("amount"):
            remark = str((p.get("price") or {}).get("amount"))
        return {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
            "vod_remarks": remark,
            "vod_content": str(p.get("description") or title),
        }

    def _page(self, j, pg):
        arr = []
        total = 0
        try:
            m = (j.get("msg") or [{}])[0]
            arr = m.get("list") or []
            total = int(m.get("count") or 0)
        except Exception:
            arr = []
        items = []
        for p in arr:
            it = self._item(p)
            if it:
                items.append(it)
        pc = (total + PS - 1) // PS if total else pg
        return {"list": items, "page": pg, "pagecount": max(pc, 1), "limit": PS, "total": total}

    def homeContent(self, filter=False):
        filters = {}
        for t, _ in CATS:
            filters[t] = [{"key": "sort", "name": "排序",
                           "value": [{"n": n, "v": v} for v, n in SORTS]}]
        return {"class": [{"type_id": t, "type_name": n} for t, n in CATS],
                "filters": filters, "list": []}

    def homeVideoContent(self):
        return {"list": self.categoryContent("307", 1, "new", {})["list"]}

    def categoryContent(self, tid, pg, filter, extend):
        if isinstance(tid, (list, tuple)):
            tid = tid[0] if tid else "307"
        tid = str(tid or "307")
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        sort = str(filter or "new")
        sort_list = SORT_MAP.get(sort) or SORT_MAP["new"]
        cat = tid if tid in [c[0] for c in CATS] else "307"
        body = [{
            "name": "social.post", "page": pg, "limit": PS,
            "and": [
                {"field": "categories_id", "op": "$in", "value": [cat]},
                {"field": "status", "op": "$in", "value": [1]},
                {"field": "type", "op": "$in", "value": [2, 16]},
            ],
            "sort": sort_list,
        }]
        j = self._call("search", "/Search/Social/Query", "POST", body)
        if not j:
            return {"list": [], "page": pg, "pagecount": pg, "limit": PS, "total": 0}
        return self._page(j, pg)

    def searchContent(self, key, quick=False, pg=1):
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        kw = str(key or "").strip()
        if not kw:
            return {"list": [], "page": pg, "pagecount": pg, "limit": PS, "total": 0}
        body = [{
            "name": "social.post", "page": pg, "limit": PS,
            "and": [
                {"field": "title", "op": "$like", "value": "%" + kw},
                {"field": "status", "op": "$in", "value": [1]},
                {"field": "type", "op": "$in", "value": [2, 16]},
            ],
            "sort": [{"field": "create_time", "order": "desc"}],
        }]
        j = self._call("search", "/Search/Social/Query", "POST", body)
        if not j:
            return {"list": [], "page": pg, "pagecount": pg, "limit": PS, "total": 0}
        return self._page(j, pg)

    def _post_detail(self, vid):
        hs = {
            "User-Agent": UA, "Referer": SITE + "/", "Origin": SITE,
            "X-Bundle-Info": XB,
        }
        if self.token:
            hs["Authorization"] = self.token
        for site in (SITE, "https://www.sex8.cc"):
            try:
                r = self.s.get(site + "/api/post-detail/" + vid, headers=hs, timeout=20)
                if r.status_code == 200:
                    j = r.json()
                    p = j.get("post") if isinstance(j, dict) else None
                    if isinstance(p, dict) and p.get("id"):
                        return p
            except Exception:
                continue
        return None

    def detailContent(self, ids):
        if isinstance(ids, (list, tuple)):
            vid = str(ids[0] if ids else "")
        else:
            vid = str(ids or "").split(",")[0].strip()
        vid = vid.split("$")[0].strip()
        if not vid:
            return {"list": []}
        post = self._post_detail(vid)
        read = self._call("social", "/Social/Trend/Read", "POST",
                          {"for_id": vid, "type": 1, "version": 2})
        msg = (read or {}).get("msg") or {}
        videos = msg.get("videos") or (post or {}).get("videos") or []

        urls = []
        for i, v in enumerate(videos[:50]):
            u = self._vurl(v)
            if u:
                label = "正片" if len(videos) == 1 else ("第%d集" % (i + 1))
                urls.append(label + "$" + u)

        title = ""
        pic = ""
        desc = ""
        if post:
            title = str(post.get("title") or "")
            covers = post.get("covers") or []
            if covers and isinstance(covers[0], dict):
                c = covers[0]
                res = c.get("resource") or {"path": "/Resource/Image/" + str((c.get("file") or {}).get("hash") or ""),
                                            "name": "origin.webp", "storage_type": 1}
                pic = self._pic(self._dk(res, "image"))
            txt = post.get("text")
            if isinstance(txt, list):
                txt = " ".join([str(t.get("content") or "") for t in txt if isinstance(t, dict)])
            desc = re.sub(r"<[^>]+>", "", str(txt or ""))
        if not title:
            title = vid
        if not desc:
            t2 = msg.get("text")
            if isinstance(t2, list):
                t2 = " ".join([str(t.get("content") or "") for t in t2 if isinstance(t, dict)])
            desc = re.sub(r"<[^>]+>", "", str(t2 or ""))
        desc = re.sub(r"<[^>]*$", "", desc)
        desc = desc.replace('"', " ")
        desc = re.sub(r"\s+", " ", desc).strip()[:400]

        if not desc:
            desc = title
        item = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
            "vod_content": desc,
            "vod_play_from": "杏吧HLS",
            "vod_play_url": "#".join(urls),
        }
        if not urls:
            item["vod_content"] = (desc + " （该帖无视频）").strip()
        return {"list": [item]}

    def playerContent(self, flag, ids, vipFlags=None):
        raw = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        url = str(raw or "").split("$")[-1].strip()
        return {
            "parse": 0,
            "url": url,
            "header": {"User-Agent": UA, "Referer": SITE + "/",
                        "X-Bundle-Info": XB},
        }
