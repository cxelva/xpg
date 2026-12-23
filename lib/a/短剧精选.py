# -*- coding: utf-8 -*-
"""
短剧精选（ugtvhjjysc1.com / smmm.bahfn.cn）
只保留站点的「短剧」板块：
  - 分类：/hg/fenglei_ai/hjm.ojbk
  - 列表：/movie/fengleidataShow/{分类id}/{页码}/15/zx
  - 随机：/hg/rand/{数量}?flid={分类id}
  - 详情：/movie/data/v2/1/{影片id}/hjm.ojbk（返回 movie + juji 选集）
  - 搜索：POST /movie/searchv2/{页码}/15/zx  {"name": base64(关键词)}
"""
import json
import re
import sys
import base64
import urllib.parse

from requests import Session, adapters
from urllib3.util.retry import Retry
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

sys.path.append('..')
from base.spider import Spider as BaseSpider


class Spider(BaseSpider):
    def init(self, extend=""):
        self.host = "https://smmm.bahfn.cn/jbapi/"
        self.site = "https://ugtvhjjysc1.com/"
        self.token = ""
        self.cats = []

        self.session = Session()
        retry = Retry(total=3, backoff_factor=0.5, status_forcelist=[429, 500, 502, 503, 504])
        adapter = adapters.HTTPAdapter(max_retries=retry, pool_connections=20, pool_maxsize=50)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

        self.headers = {
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
                          "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148",
            "Referer": self.site,
            "Origin": self.site.rstrip('/'),
            "Accept": "application/json, text/plain, */*",
        }
        self.ensure_token()

    def getName(self):
        return "短剧精选"

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    # ---------------- 基础请求 ----------------
    def pad_b64(self, b64_str):
        b64_str = b64_str.strip()
        padding = 4 - (len(b64_str) % 4)
        if padding < 4:
            b64_str += '=' * padding
        return b64_str

    def decode_api_data(self, data_str):
        """接口数据：base64 -> 反转 -> base64 -> json"""
        try:
            step1 = base64.b64decode(self.pad_b64(data_str)).decode('latin1')
            step2 = step1[::-1]
            return json.loads(base64.b64decode(self.pad_b64(step2)).decode('utf-8'))
        except Exception:
            return {}

    def ensure_token(self, force=False):
        if not force and self.token:
            return True
        try:
            res = self.session.get(self.host + "user/autoUser/null/td/null",
                                   headers=self.headers, timeout=8, verify=False).json()
            if res.get('enc') is True and isinstance(res.get('data'), str):
                data = self.decode_api_data(res['data'])
            else:
                data = res.get('data') or {}
            self.token = data.get('token', '') if isinstance(data, dict) else ''
            return bool(self.token)
        except Exception:
            return False

    def api_req(self, path, data=None, retry=False):
        self.ensure_token()
        url = self.host + path
        h = dict(self.headers)
        if self.token:
            h['token'] = self.token
        try:
            if data is not None:
                res = self.session.post(url, json=data, headers=h, timeout=15, verify=False).json()
            else:
                res = self.session.get(url, headers=h, timeout=15, verify=False).json()

            if str(res.get('code')) == '401' and not retry:
                self.ensure_token(force=True)
                return self.api_req(path, data, retry=True)

            if res.get('enc') is True and isinstance(res.get('data'), str):
                return self.decode_api_data(res['data'])

            return res.get('data', res)
        except Exception:
            return {}

    # ---------------- 图片 ----------------
    # 该站图床 cdnr2.bahfn.cn 所有封面（含 .jpg/.jpeg/.html）返回的都是 base64 文本，
    # 只是响应头伪装成 image/jpeg，直连必然黑图 → 全部走 localProxy 解码
    def img_url(self, url, img_type=1):
        if not url:
            return ''
        url = str(url).strip()
        if url.startswith('//'):
            url = 'https:' + url
        elif not url.startswith('http'):
            url = 'https://cdnr2.bahfn.cn/' + url.lstrip('/')
        if img_type == 2 and '/image/' not in url:
            url = url.replace('https://cdnr2.bahfn.cn/', 'https://cdnr2.bahfn.cn/image/')
        return self.proxy_image(url)

    def proxy_image(self, url):
        try:
            base = self.getProxyUrl()
        except Exception:
            base = ''
        if not base:
            return url
        enc = base64.b64encode(url.encode('utf-8')).decode('utf-8')
        return base + "&action=image&url=" + enc + "&ext=.jpg"

    # ---------------- 分类 ----------------
    FALLBACK_CATS = [
        {"type_name": "精选推荐", "type_id": "162"},
        {"type_name": "最近上新", "type_id": "163"},
        {"type_name": "AI短剧", "type_id": "158"},
        {"type_name": "AI漫剧", "type_id": "159"},
        {"type_name": "AI换脸", "type_id": "160"},
        {"type_name": "AI魔改", "type_id": "161"},
        {"type_name": "現代", "type_id": "151"},
        {"type_name": "都市", "type_id": "152"},
        {"type_name": "古風", "type_id": "153"},
        {"type_name": "校園", "type_id": "155"},
        {"type_name": "奇幻", "type_id": "157"},
    ]

    def get_cats(self):
        if self.cats:
            return self.cats
        data = self.api_req("hg/fenglei_ai/hjm.ojbk")
        cats = []
        if isinstance(data, list):
            # sort 越大越靠前，保持接口顺序
            for i in data:
                if not isinstance(i, dict):
                    continue
                name, cid = i.get('name'), i.get('id')
                if name and cid:
                    cats.append({"type_name": name, "type_id": str(cid)})
        self.cats = cats or list(self.FALLBACK_CATS)
        return self.cats

    def homeContent(self, filter):
        classes = self.get_cats()
        # 随机推荐放在最前，首页展示更有内容
        classes = [{"type_name": "随机推荐", "type_id": "rand"}] + classes
        return {'class': classes, 'filters': {}}

    def homeVideoContent(self):
        return self.categoryContent("162", "1", None, {})

    # ---------------- 列表 ----------------
    @staticmethod
    def _clean(text):
        return str(text or '').replace('#', ' ').replace('$', ' ')

    def _to_videos(self, items, plays_ready=False):
        videos = []
        for item in items or []:
            if not isinstance(item, dict):
                continue
            movie = item.get('movie', item)
            mid = movie.get('id')
            if not mid:
                continue
            juji = item.get('jujiNum') or movie.get('jujiNum') or 0
            duration = movie.get('duration') or ''
            remarks = duration
            if juji:
                remarks = (f"{juji}集·{duration}" if duration else f"{juji}集")
            videos.append({
                'vod_id': f"hg${mid}",
                'vod_name': self._clean(movie.get('title', '')),
                'vod_pic': self.img_url(movie.get('imgurl', ''), movie.get('imgurlType', 1)),
                'vod_remarks': remarks,
                'vod_content': movie.get('miaoshu') or '',
                'style': {'type': 'rect', 'ratio': 0.75},
            })
        return videos

    def categoryContent(self, tid, pg, filter, extend):
        pg_int = int(pg) if str(pg).isdigit() else 1
        tid = str(tid)

        # 随机推荐：接口本身是随机流，没有真实分页
        if tid == 'rand':
            data = self.api_req("hg/rand/15")
            items = data.get('movieList', []) if isinstance(data, dict) else []
            videos = self._to_videos(items)
            return {'list': videos, 'page': pg_int,
                    'pagecount': pg_int + 1 if videos else pg_int,
                    'limit': 15, 'total': 9999}

        data = self.api_req(f"movie/fengleidataShow/{tid}/{pg_int}/15/zx")
        if not isinstance(data, dict):
            data = {}
        items = data.get('movieList', []) or []
        page_info = data.get('moviePage') or {}
        pages = int(page_info.get('pages') or 0)
        total = int(page_info.get('total') or 0)

        videos = self._to_videos(items)
        return {
            'list': videos,
            'page': pg_int,
            'pagecount': pages or (pg_int if videos else pg_int),
            'limit': 15,
            'total': total or (len(videos) * (pg_int + 1)),
        }

    # ---------------- 搜索 ----------------
    def searchContent(self, key, quick, pg="1"):
        p = int(pg) if str(pg).isdigit() else 1
        enc_key = base64.b64encode(str(key).encode('utf-8')).decode('utf-8')
        data = self.api_req(f"movie/searchv2/{p}/15/zx", data={"name": enc_key})
        if not isinstance(data, dict):
            data = {}
        items = data.get('records', []) or data.get('list', [])
        videos = self._to_videos(items)
        pages = int(data.get('pages') or 0)
        return {'list': videos, 'page': p, 'pagecount': pages or (p if videos else p),
                'limit': 15, 'total': int(data.get('total') or len(videos))}

    # ---------------- 详情 ----------------
    def detailContent(self, ids):
        vod_id = ids[0]
        mid = str(vod_id).split('$')[-1]
        vod = {'vod_id': vod_id}

        data = self.api_req(f"movie/data/v2/1/{mid}/hjm.ojbk")
        if not isinstance(data, dict):
            data = {}
        movie = data.get('movie') or {}
        juji = data.get('juji') or []

        if not movie and not juji:
            return {'list': []}

        vod['vod_name'] = self._clean(movie.get('title', '') or (juji[0].get('title', '') if juji else ''))
        vod['vod_pic'] = self.img_url(movie.get('imgurl', ''), movie.get('imgurlType', 1))
        vod['vod_content'] = movie.get('miaoshu') or '暂无简介'
        vod['vod_remarks'] = f"共{len(juji)}集" if juji else (movie.get('duration') or '')
        vod['vod_year'] = (movie.get('creatTime') or '')[:4]
        vod['vod_area'] = '🔞甜片社'

        play_list = []
        for idx, ep in enumerate(juji, 1):
            if not isinstance(ep, dict):
                continue
            url = ep.get('movieurl') or ep.get('movieurlSk') or ''
            if not url:
                continue
            # 标题里常见「第 N 集」，统一成「第N集」，没有就按顺序补
            m = re.search(r'第\s*([0-9]+)\s*集', str(ep.get('title') or ''))
            name = f"第{int(m.group(1))}集" if m else f"第{idx}集"
            play_list.append(f"{name}${url}")

        if not play_list and movie.get('movieurl'):
            play_list.append(f"正片${movie['movieurl']}")

        if play_list:
            vod['vod_play_from'] = '🔞甜片社'
            vod['vod_play_url'] = '#'.join(play_list)
            vod['vod_player'] = 'video'
        return {'list': [vod]}

    # ---------------- 播放 ----------------
    def playerContent(self, flag, id, vipFlags):
        if id and id.startswith('http'):
            return {'parse': 0, 'url': id, 'header': self.headers}
        return {'parse': 0, 'url': id, 'header': self.headers}

    # ---------------- 图片代理：把 base64 文本还原成真图片 ----------------
    @staticmethod
    def _mime_of(raw):
        if raw[:3] == b'\xff\xd8\xff':
            return "image/jpeg"
        if raw[:8] == b'\x89PNG\r\n\x1a\n':
            return "image/png"
        if raw[:4] == b'GIF8':
            return "image/gif"
        if raw[8:12] == b'WEBP':
            return "image/webp"
        return "image/jpeg"

    def localProxy(self, param):
        action = param.get('action')
        try:
            raw = urllib.parse.unquote(str(param.get('url', ''))).replace(' ', '+')
            url = base64.b64decode(self.pad_b64(raw)).decode('utf-8')
        except Exception:
            return [400, "text/plain", b"bad url"]

        try:
            r = self.session.get(url, headers={"User-Agent": "Mozilla/5.0", "Referer": self.site},
                                 timeout=20, verify=False)
            body = r.content

            # 已经是真图片就直接给；否则按 base64 文本解码（该站封面全走这条路）
            head = body[:16]
            is_img = (head[:3] == b'\xff\xd8\xff' or head[:8] == b'\x89PNG\r\n\x1a\n'
                      or head[:4] == b'GIF8' or head[8:12] == b'WEBP')
            if not is_img:
                text = re.sub(r'^data:image/[^;]+;base64,', '', body.decode('ascii', 'ignore').strip())
                if re.match(r'^[A-Za-z0-9+/=\s]+$', text) and len(text) > 100:
                    try:
                        body = base64.b64decode(re.sub(r'\s+', '', text))
                    except Exception:
                        pass

            if action == 'image':
                return [200, self._mime_of(body), body]
            return [200, "text/plain; charset=utf-8", body]
        except Exception as e:
            return [500, "text/plain", str(e).encode('utf-8')]
