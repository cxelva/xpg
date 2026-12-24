# -*- coding: utf-8 -*-

import sys
import re
import json
import base64
from urllib.parse import quote, parse_qs

try:
    import requests
except Exception:
    requests = None

AUTHOR = "融融"

# 双壳兼容基类（OK影视/影视仓严格按 base.spider 反射检查，纯独立类判无数据）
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


class Spider(_BaseSpider):
    # 全部域名：导航入口 / 主站 / 备用(永久) / 导航接口线路域名
    HOSTS = [
        "https://91nb4.shop",
        "https://glhifj9.xn--42coaf0dt4cvgm6e.xyz",
        "https://91dscg.com",
        "https://jump-a.keepmovingforward.top",
        "https://grandeleite.shop:4323",
        "https://xn--21bv6a4b2aycg.com:4323",
        "https://www.91ggl.com",
        "https://jugesax.kutazes.cc",
    ]
    # (一级id, 名称, [(二级id, 二级名), ...]) 二级为空则一级id直接查
    CATS = [
        (14, "每日大赛", []),
        (16, "热搜吃瓜", []),
        (15, "主题专场", []),
        (17, "必撸大赛", [(18, "网黄专区"), (21, "寸止极限")]),
        (57, "刮乐剧场", []),
        (23, "反差现场", [(24, "校园禁区"), (25, "星光私密"), (26, "领导干部")]),
        (28, "AV放映厅", [(29, "AV专场"), (31, "探花实录"), (32, "综艺二创")]),
        (34, "二元禁区", [(35, "禁漫天堂"), (38, "COS禁区")]),
        (39, "GAY圣地", []),
    ]
    header = {
        "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                      "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
                      "Mobile/15E148 Safari/604.1",
        "Content-Type": "application/json",
        "X-Platform": "H5",
    }

    def __init__(self, *args, **kwargs):
        try:
            _BaseSpider.__init__(self)
        except Exception:
            pass
        self.name = "🔞甜片社"
        self.headers = self.header
        self.hosts = list(self.HOSTS)
        self.host = self.hosts[0]
        self._sess = requests.Session() if requests else None

    def init(self, extend=""):
        try:
            ext = json.loads(extend) if isinstance(extend, str) and extend else extend
            if isinstance(ext, dict) and ext.get("host"):
                h = str(ext["host"]).rstrip("/")
                if h not in self.hosts:
                    self.hosts.insert(0, h)
                self.host = h
        except Exception:
            pass
        return self

    def destroy(self):
        return None

    def action(self, action):
        return ""

    def getName(self):
        return "🔞甜片社"

    # ---------- 请求 ----------
    def _post(self, path, data):
        """逐个域名试，成功记住；全挂时现拉导航接口刷新域名再试一轮。"""
        for round_ in range(2):
            for h in list(self.hosts):
                try:
                    hd = dict(self.header)
                    hd["Referer"] = h + "/"
                    if self._sess:
                        r = self._sess.post(h + path, json=data, headers=hd, timeout=20)
                        j = r.json()
                    else:
                        import urllib.request
                        req = urllib.request.Request(
                            h + path, data=json.dumps(data).encode("utf-8"),
                            headers=hd, method="POST")
                        with urllib.request.urlopen(req, timeout=20) as resp:
                            j = json.loads(resp.read().decode("utf-8", "ignore"))
                    if isinstance(j, dict) and j.get("code") == 0:
                        self.host = h
                        return j.get("data")
                except Exception:
                    continue
            if round_ == 0:
                self._refresh_domains()
        return None

    def _get(self, path):
        for h in list(self.hosts):
            try:
                hd = dict(self.header)
                hd["Referer"] = h + "/"
                if self._sess:
                    r = self._sess.get(h + path, headers=hd, timeout=20)
                    j = r.json()
                else:
                    import urllib.request
                    req = urllib.request.Request(h + path, headers=hd)
                    with urllib.request.urlopen(req, timeout=20) as resp:
                        j = json.loads(resp.read().decode("utf-8", "ignore"))
                if isinstance(j, dict) and j.get("code") == 0:
                    self.host = h
                    return j.get("data")
            except Exception:
                continue
        return None

    def _refresh_domains(self):
        """现拉导航接口的线路域名并入 HOSTS（去参数，只留域名）。"""
        try:
            data = self._get("/app-api/system/app-base/navigation-domain")
            for u in (data or {}).get("domains") or []:
                m = re.match(r"(https?://[^/?#]+)", str(u))
                if m and m.group(1) not in self.hosts:
                    self.hosts.append(m.group(1))
        except Exception:
            pass

    # ---------- 数据 ----------
    @staticmethod
    def _pic(url):
        # minio2 域名回 text/plain 加密文本，壳不认；换 img.picgo.cc 同路径回真图片。
        # 原图近 1MB PNG 加载慢，但壳不支持 localProxy 代理图片（真机已验），只能用原图。
        u = str(url or "").replace("minio2.hdxtjj.com", "img.picgo.cc")
        return u.split("?encrypt=")[0]

    def _items(self, data):
        out = []
        for x in (data or {}).get("list") or []:
            p = x.get("post") if isinstance(x, dict) else None
            if not p or not p.get("id"):
                continue
            out.append({
                "vod_id": str(p["id"]),
                "vod_name": p.get("title") or "",
                "vod_pic": self._pic(p.get("coverUrl")),
                "vod_remarks": " ".join(p.get("categoryNames") or []),
            })
        return out

    def _page(self, pg, **kw):
        data = {"pageNo": int(pg), "pageSize": 24}
        data.update(kw)
        d = self._post("/app-api/community/post/app/page-with-advert", data) or {}
        total = int(d.get("total") or 0)
        lst = self._items(d)
        return {"list": lst, "page": int(pg),
                "pagecount": max(1, (total + 39) // 40),
                "limit": 40, "total": total}

    # ---------- 入口 ----------
    def homeContent(self, filter=None, *args, **kwargs):
        cats, filters = [], {}
        for cid, name, subs in self.CATS:
            cats.append({"type_id": str(cid), "type_name": name,
                         "land": 1, "ratio": 1.78})
            if subs:
                filters[str(cid)] = [{
                    "key": "sub", "name": "分类",
                    "value": [{"n": n, "v": str(i)} for i, n in subs],
                }]
        return {"class": cats, "filters": filters,
                "list": self.homeVideoContent()["list"]}

    def homeVideoContent(self, *args, **kwargs):
        return self._page(1, scene=2, essence=1)

    def categoryContent(self, tid, pg=1, filter=None, extend=None, *args, **kwargs):
        ext = extend if isinstance(extend, dict) else {}
        cid = int(tid)
        sub = ext.get("sub")
        if sub:
            cid = int(sub)
        else:
            for c, _n, subs in self.CATS:
                if c == cid and subs:
                    cid = subs[0][0]  # 父级id查不到帖子，默认第一个二级
                    break
        return self._page(pg, scene=1, categoryId=cid)

    def detailContent(self, ids, *args, **kwargs):
        pid = ids[0] if isinstance(ids, (list, tuple)) else str(ids)
        d = self._post("/app-api/community/post/app/detail",
                       {"id": int(pid)}) or {}
        vids = sorted(d.get("videoUrls") or [],
                      key=lambda v: v.get("videoSort") or 0)
        eps = []
        for i, v in enumerate(vids, 1):
            if v.get("videoUrl"):
                eps.append("第%d集$%s|%d" % (i, pid, i - 1))
        content = re.sub(r"<[^>]+>", "", d.get("content") or "").strip()
        vod = {
            "vod_id": str(pid),
            "vod_name": d.get("title") or "",
            "vod_pic": self._pic(d.get("coverUrl")),
            "vod_remarks": " ".join(d.get("categoryNames") or []),
            "vod_content": content[:500],
            "vod_play_from": "瓜刮乐",
            "vod_play_url": "#".join(eps),
        }
        return {"list": [vod]}

    def searchContent(self, key, quick=False, pg="1", *args, **kwargs):
        return self._page(pg, scene=5, keyword=key)

    def playerContent(self, flag, id, vipFlags=None, *args, **kwargs):
        pid, _, idx = str(id).partition("|")
        d = self._post("/app-api/community/post/app/detail",
                       {"id": int(pid)}) or {}
        vids = sorted(d.get("videoUrls") or [],
                      key=lambda v: v.get("videoSort") or 0)
        i = int(idx) if idx.isdigit() else 0
        if 0 <= i < len(vids) and vids[i].get("videoUrl"):
            return {"parse": 0, "url": vids[i]["videoUrl"],
                    "header": {"User-Agent": self.header["User-Agent"]}}
        return {"parse": 1, "url": self.host + "/archives/" + str(pid),
                "header": {"User-Agent": self.header["User-Agent"]}}

    def localProxy(self, param=None, *args, **kwargs):
        p = param
        if isinstance(p, str):
            q = parse_qs(p[len("proxy://"):] if p.startswith("proxy://") else p)
            p = {k: v[0] for k, v in q.items() if v}
        if not isinstance(p, dict) or p.get("do") != "img":
            return [404, "text/plain", b"", None]
        u = str(p.get("url") or "")
        if not u.startswith("http"):
            return [404, "text/plain", b"", None]
        try:
            hd = {"User-Agent": self.header["User-Agent"]}
            if self._sess:
                r = self._sess.get(u, headers=hd, timeout=15)
                body = r.content
            else:
                import urllib.request
                req = urllib.request.Request(u, headers=hd)
                with urllib.request.urlopen(req, timeout=15) as resp:
                    body = resp.read()
            if body.startswith(b"data:image/"):
                head, _, b64 = body.partition(b",")
                mime = head[5:].split(b";")[0].decode() or "image/webp"
                # encrypt=2 的 data URI 里 base64 是倒序的，反转后再解
                return [200, mime, base64.b64decode(b64[::-1]), None]
            return [200, "image/jpeg", body, None]
        except Exception:
            return [404, "text/plain", b"", None]
