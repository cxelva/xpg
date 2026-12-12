# -*- coding: utf-8 -*-
import json
import re
import sys
import base64
import urllib.parse
import random
from requests import Session, adapters
from urllib3.util.retry import Retry
import urllib3
from Crypto.Cipher import AES

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

sys.path.append('..')
from base.spider import Spider as BaseSpider


class Spider(BaseSpider):
    def init(self, extend=""):
        self.host = "https://igtcqqindd4.icu/jbapi/"
        self.token = ""
        self.anime_cats = []
        self.movie_cats = []
        self.last_tiktok_pool = set()

        self.session = Session()
        retry = Retry(total=3, backoff_factor=0.5, status_forcelist=[429, 500, 502, 503, 504])
        adapter = adapters.HTTPAdapter(max_retries=retry, pool_connections=20, pool_maxsize=50)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": "https://igtcqqindd4.icu/",
            "Origin": "https://igtcqqindd4.icu"
        }
        self.ensure_token()

    def getName(self):
        return "R星精选"

    def isVideoFormat(self, url): return False
    def manualVideoCheck(self): return False
    def destroy(self): pass

    def pad_b64(self, b64_str):
        b64_str = b64_str.strip()
        padding = 4 - (len(b64_str) % 4)
        if padding < 4:
            b64_str += '=' * padding
        return b64_str

    def decode_api_data(self, data_str):
        try:
            step1 = base64.b64decode(self.pad_b64(data_str)).decode('latin1')
            step2 = step1[::-1]
            step3_bytes = base64.b64decode(self.pad_b64(step2))
            return json.loads(step3_bytes.decode('utf-8'))
        except Exception:
            return {}

    def ensure_token(self, force=False):
        if not force and self.token:
            return True
        try:
            res = self.session.get(self.host + "user/autoUser/null/td/null", headers=self.headers, timeout=5, verify=False).json()
            if res.get('enc') is True and isinstance(res.get('data'), str):
                data = self.decode_api_data(res['data'])
            else:
                data = res.get('data', {})
            self.token = data.get('token', '')
            return bool(self.token)
        except:
            return False

    def api_req(self, path, data=None, retry=False):
        self.ensure_token()
        url = self.host + path
        h = self.headers.copy()
        if self.token:
            h['token'] = self.token

        try:
            if data is not None:
                res = self.session.post(url, json=data, headers=h, timeout=10, verify=False).json()
            else:
                res = self.session.get(url, headers=h, timeout=10, verify=False).json()

            if res.get('code') == 401 and not retry:
                self.ensure_token(force=True)
                return self.api_req(path, data, retry=True)

            if res.get('enc') is True and isinstance(res.get('data'), str):
                return self.decode_api_data(res['data'])

            return res.get('data', res)
        except Exception:
            return {}

    def get_proxy_url(self, action, url):
        if not url: return ''
        if not url.startswith('http'):
            url = urllib.parse.urljoin("https://igtcqqindd4.icu/", url)
        encoded_url = base64.b64encode(url.encode('utf-8')).decode('utf-8')
        ext = "&ext=.txt" if action == 'text' else ("&ext=.jpg" if action == 'image' else "")
        try: return self.getProxyUrl() + f"&action={action}&url={encoded_url}{ext}"
        except: return url

    def homeContent(self, filter):
        # 全部视频分类直接放到顶部
        classes = [
            {"type_name": "最新", "type_id": "149"},
            {"type_name": "颜值女神", "type_id": "109"},
            {"type_name": "乱伦", "type_id": "142"},
            {"type_name": "黑料热点", "type_id": "143"},
            {"type_name": "抖淫风", "type_id": "110"},
            {"type_name": "福利姬", "type_id": "144"},
            {"type_name": "学生", "type_id": "112"},
            {"type_name": "明星", "type_id": "111"},
            {"type_name": "猎奇", "type_id": "145"},
            {"type_name": "潮喷", "type_id": "113"},
            {"type_name": "自慰", "type_id": "114"},
            {"type_name": "巨乳", "type_id": "115"},
            {"type_name": "丝袜", "type_id": "116"},
            {"type_name": "日本AV", "type_id": "117"},
            {"type_name": "国产传媒", "type_id": "146"},
            {"type_name": "欧美", "type_id": "118"},
            {"type_name": "颜射", "type_id": "119"},
            {"type_name": "P站", "type_id": "147"},
            {"type_name": "彩虹", "type_id": "148"},
            {"type_name": "直播", "type_id": "live"}
        ]

        filters = {
            "manhua": [],
            "book": [],
            "live": []
        }

        # 漫画筛选
        try:
            mh_data = self.api_req('manhua/fenglei')
            if isinstance(mh_data, list):
                vals = []
                for i in mh_data:
                    if i.get('name') != '全部':
                        vals.append({"n": i['name'], "v": str(i['id'])})
                if vals:
                    filters["manhua"].append({"key": "tid", "name": "分类", "value": vals})
        except:
            pass

        # 直播分区
        filters["live"].append({
            "key": "tid",
            "name": "分区",
            "value": [
                {"n": "推荐", "v": "10041"},
                {"n": "最热", "v": "10105"},
                {"n": "新主播", "v": "10103"},
                {"n": "中国", "v": "10042"},
                {"n": "日本", "v": "10106"},
                {"n": "欧美", "v": "10102"}
            ]
        })

        return {'class': classes, 'filters': filters}

    def homeVideoContent(self):
        return self.categoryContent("149", "1", None, {})

    def categoryContent(self, tid, pg, filter, extend):
        videos = []
        pg_int = int(pg) if pg else 1

        sub_id = ""
        if isinstance(extend, dict):
            sub_id = str(extend.get("tid", "") or "")
        if isinstance(filter, dict):
            sub_id = sub_id or str(filter.get("tid", "") or filter.get("fl", "") or "")

        # ==================== 数字分类（顶部独立标签） ====================
        if str(tid).isdigit():
            cate_id = str(tid)

            res = self.api_req(f"movie/fengleidataShow/{cate_id}/{pg_int}/15/zx")
            if not isinstance(res, dict):
                res = {}

            # 1. 直接有视频列表
            movie_list = res.get('movieList', [])
            if movie_list:
                for item in movie_list:
                    if not isinstance(item, dict):
                        continue
                    movie = item.get('movie', item)
                    m3u8_url = movie.get('movieurl', '')
                    if m3u8_url:
                        enc = base64.b64encode(m3u8_url.encode('utf-8')).decode('utf-8')
                        v_id = f"video_detail_direct${movie.get('id')}${enc}"
                    else:
                        v_id = f"video_detail${movie.get('id')}"
                    videos.append({
                        'vod_id': v_id,
                        'vod_name': movie.get('title', ''),
                        'vod_pic': self.get_proxy_url('image', movie.get('imgurl', '')),
                        'vod_remarks': movie.get('duration', ''),
                        'style': {'type': 'rect', 'ratio': 0.75}
                    })
                return {'list': videos, 'page': pg_int, 'pagecount': 99, 'limit': 20, 'total': 999}

            # 2. 有子专题 cmList → 显示文件夹
            cm_list = res.get('cmList', [])
            if cm_list:
                for cm in cm_list:
                    videos.append({
                        'vod_id': f"folder$movie${cm.get('id')}",
                        'vod_name': cm.get('name', '专题'),
                        'vod_pic': self.get_proxy_url('image', cm.get('imgurl', '') or ''),
                        'vod_tag': 'folder',
                        'vod_remarks': '专题',
                        'style': {'type': 'rect', 'ratio': 0.75}
                    })
                return {'list': videos, 'page': 1, 'pagecount': 1, 'limit': 50, 'total': len(videos)}

            return {'list': [], 'page': pg_int, 'pagecount': 1}

        # ==================== 文件夹（专题） ====================
        if str(tid).startswith('folder$'):
            parts = str(tid).split('$')
            if len(parts) < 3:
                return {'list': [], 'page': 1, 'pagecount': 1}
            typ, zid = parts[1], parts[2]

            if typ == 'manhua':
                res = self.api_req(f"manhua/moredata/{zid}/{pg_int}/15/time/hjm.ojbk")
                records = res.get('records', []) if isinstance(res, dict) else []
                for item in records:
                    videos.append({
                        'vod_id': f"comic${item.get('id')}",
                        'vod_name': item.get('title', ''),
                        'vod_pic': self.get_proxy_url('image', item.get('imgurl', '')),
                        'vod_remarks': f"共{item.get('zhangjieNum', 0)}话",
                        'style': {'type': 'rect', 'ratio': 0.75}
                    })
            else:
                res = self.api_req(f"movie/cmdata/{zid}/{pg_int}/15/zx")
                records = res.get('list', []) if isinstance(res, dict) else []
                if not records:
                    res = self.api_req(f"movie/moredata/{zid}/{pg_int}/15/zx/hjm.ojbk")
                    records = res.get('list', []) if isinstance(res, dict) else []
                for item in records:
                    movie = item.get('movie', item) if isinstance(item, dict) else {}
                    m3u8_url = movie.get('movieurl', '')
                    if m3u8_url:
                        enc = base64.b64encode(m3u8_url.encode('utf-8')).decode('utf-8')
                        v_id = f"video_detail_direct${movie.get('id')}${enc}"
                    else:
                        v_id = f"video_detail${movie.get('id')}"
                    videos.append({
                        'vod_id': v_id,
                        'vod_name': movie.get('title', ''),
                        'vod_pic': self.get_proxy_url('image', movie.get('imgurl', '')),
                        'vod_remarks': movie.get('duration', ''),
                        'style': {'type': 'rect', 'ratio': 0.75}
                    })
            return {'list': videos, 'page': pg_int, 'pagecount': 99 if videos else pg_int, 'limit': 20, 'total': 999}

        # ==================== 其他分类 ====================
        try:
            if tid == 'manhua':
                if sub_id:
                    res = self.api_req(f"manhua/onetab/{sub_id}/{pg_int}/15/time/hjm.ojbk")
                    records = res.get('records', []) if isinstance(res, dict) else []
                else:
                    res = self.api_req(f"manhua/everyday/{pg_int}/20/time")
                    records = res.get('records', []) if isinstance(res, dict) else []
                for item in records:
                    videos.append({
                        'vod_id': f"comic${item.get('id')}",
                        'vod_name': item.get('title', ''),
                        'vod_pic': self.get_proxy_url('image', item.get('imgurl', '')),
                        'vod_remarks': f"共{item.get('zhangjieNum', 0)}话",
                        'style': {'type': 'rect', 'ratio': 0.75}
                    })

            elif tid == 'book':
                if not sub_id:
                    res = self.api_req(f"book/everyday/{pg_int}/20/time")
                    records = res.get('records', []) if isinstance(res, dict) else []
                else:
                    res = self.api_req(f"book/md/xsmoredata/{sub_id}/{pg_int}/15/zx/hjm.ojbk")
                    records = res.get('records', []) or res.get('list', []) if isinstance(res, dict) else []
                for item in records:
                    videos.append({
                        'vod_id': f"book${item.get('id')}",
                        'vod_name': item.get('title', ''),
                        'vod_pic': self.get_proxy_url('image', item.get('imgurl', '')),
                        'vod_remarks': f"共{item.get('zhangjieNum', 0)}章",
                        'style': {'type': 'rect', 'ratio': 0.75}
                    })

            elif tid == 'tiktok':
                res = self.api_req(f"tik/zuixin/{pg_int}/30/time/hjm.ojbk")
                records = res.get('records', res.get('list', [])) if isinstance(res, dict) else []
                for idx, item in enumerate(records):
                    tik = item.get('dataTik', item)
                    videos.append({
                        'vod_id': f"tiktok${pg_int}${tik.get('id')}${idx}",
                        'vod_name': tik.get('title', ''),
                        'vod_pic': self.get_proxy_url('image', tik.get('imgurl', '')),
                        'vod_remarks': tik.get('duration', ''),
                        'style': {'type': 'rect', 'ratio': 0.75},
                        'vod_player': 'short'
                    })

            elif tid == 'live':
                live_id = sub_id if sub_id else "10041"
                res = self.api_req(f"local_live/fldata/{live_id}/{pg_int}/20")
                records = res.get('list', []) if isinstance(res, dict) else []
                for item in records:
                    videos.append({
                        'vod_id': f"video_live${item.get('stream')}",
                        'vod_name': item.get('title', item.get('username', '直播间')),
                        'vod_pic': item.get('snapshot', item.get('avatarUrl', '')),
                        'vod_remarks': "🔴 直播中" if item.get('isOnline') else "未开播",
                        'style': {'type': 'rect', 'ratio': 0.75}
                    })

            return {'list': videos, 'page': pg_int, 'pagecount': 99 if videos else pg_int, 'limit': 20, 'total': 999}
        except:
            return {'list': [], 'page': pg_int, 'pagecount': 1}

    def searchContent(self, key, quick, pg="1"):
        videos = []
        p = int(pg) if pg else 1
        enc_key = base64.b64encode(key.encode('utf-8')).decode('utf-8')
        payload = {"name": enc_key}

        try:
            res_m = self.api_req(f"manhua/searchv2/{p}/15/zx", data=payload)
            for item in (res_m.get('records', []) if isinstance(res_m, dict) else []):
                videos.append({'vod_id': f"comic${item.get('id')}", 'vod_name': item.get('title', ''), 'vod_pic': self.get_proxy_url('image', item.get('imgurl', '')), 'vod_remarks': "漫画", 'style': {'type': 'rect', 'ratio': 0.75}})

            res_b = self.api_req(f"book/searchv2/{p}/15/zx", data=payload)
            for item in (res_b.get('records', []) if isinstance(res_b, dict) else []):
                videos.append({'vod_id': f"book${item.get('id')}", 'vod_name': item.get('title', ''), 'vod_pic': self.get_proxy_url('image', item.get('imgurl', '')), 'vod_remarks': "小说", 'style': {'type': 'rect', 'ratio': 0.75}})

            res_v = self.api_req(f"movie/searchv2/{p}/15/zx", data=payload)
            for item in (res_v.get('records', res_v.get('list', [])) if isinstance(res_v, dict) else []):
                movie = item.get('movie', item)
                videos.append({'vod_id': f"video_detail${movie.get('id')}", 'vod_name': movie.get('title', ''), 'vod_pic': self.get_proxy_url('image', movie.get('imgurl', '')), 'vod_remarks': "视频", 'style': {'type': 'rect', 'ratio': 0.75}})
        except:
            pass

        return {'list': videos, 'page': int(pg), 'pagecount': 1, 'limit': 30, 'total': 99}

    def detailContent(self, ids):
        vod_id = ids[0]
        vod = {'vod_id': vod_id}

        try:
            if vod_id.startswith('comic$'):
                cid = vod_id.split('$')[1]
                res = self.api_req(f"manhua/data/{cid}")
                data = res.get('manhua', {})
                chapters = res.get('zhangjie', [])

                vod['vod_name'] = data.get('title', '')
                vod['vod_pic'] = self.get_proxy_url('image', data.get('imgurl', ''))
                vod['vod_content'] = data.get('miaoshu', '')
                vod['vod_remarks'] = f"{data.get('zhangjieNum', 0)}"

                play_list = []
                for c in chapters:
                    play_list.append(f"{c.get('name', '播放')}$comic_play${c.get('id')}")
                vod['vod_play_from'] = 'R-Comic'
                vod['vod_play_url'] = "#".join(play_list)
                vod['vod_player'] = 'pics'

            elif vod_id.startswith('ysm$'):
                cid = vod_id.split('$')[1]
                res = self.api_req(f"manhua/datav2/1/{cid}/hjm.ojbk")
                data = res.get('manhua', {})
                chapters = res.get('zhangjie', [])

                vod['vod_name'] = data.get('title', '')
                vod['vod_pic'] = self.get_proxy_url('image', data.get('imgurl', ''))
                vod['vod_content'] = data.get('miaoshu', '')
                vod['vod_remarks'] = f"{data.get('zhangjieNum', 0)}"

                play_list = []
                for c in chapters:
                    play_list.append(f"{c.get('name', '播放')}$ysm_play${c.get('id')}")
                vod['vod_play_from'] = 'R-Music'
                vod['vod_play_url'] = "#".join(play_list)
                vod['vod_player'] = 'music'

            elif vod_id.startswith('anime_direct$') or vod_id.startswith('video_detail_direct$'):
                parts = vod_id.split('$')
                m3u8_url = base64.b64decode(parts[2]).decode('utf-8') if len(parts) > 2 else ""
                vod['vod_play_from'] = 'R-Video'
                vod['vod_play_url'] = f"Play${m3u8_url}"
                vod['vod_player'] = 'video'

            elif vod_id.startswith('anime$') or vod_id.startswith('video_detail$'):
                cid = vod_id.split('$')[1]
                res = self.api_req(f"movie/data/{cid}")
                data = res.get('movie', {})
                chapters = res.get('zhangjie', [])

                vod['vod_name'] = data.get('title', '')
                vod['vod_pic'] = self.get_proxy_url('image', data.get('imgurl', ''))
                vod['vod_content'] = data.get('miaoshu', '')

                play_list = []
                for c in chapters:
                    m3u8_url = c.get('url', c.get('movieurl', ''))
                    if m3u8_url:
                        play_list.append(f"{c.get('name', '播放')}${m3u8_url}")

                vod['vod_play_from'] = 'R-Video'
                vod['vod_play_url'] = "#".join(play_list)
                vod['vod_player'] = 'video'

            elif vod_id.startswith('book$'):
                cid = vod_id.split('$')[1]
                res = self.api_req(f"book/data/{cid}")
                data = res.get('book', {})
                chapters = res.get('zhangjie', [])

                vod['vod_name'] = data.get('title', '')
                vod['vod_pic'] = self.get_proxy_url('image', data.get('imgurl', ''))
                vod['vod_content'] = data.get('miaoshu', '')
                vod['vod_remarks'] = f"{data.get('zhangjieNum', 0)}"

                play_list = []
                for c in chapters:
                    play_list.append(f"{c.get('name', 'Chapter')}$book_play${c.get('id')}")
                vod['vod_play_from'] = 'R-Novel'
                vod['vod_play_url'] = "#".join(play_list)
                vod['vod_player'] = 'novel'

            elif vod_id.startswith('tiktok$'):
                parts = vod_id.split('$')
                pg_str = parts[1]
                clicked_id = parts[2] if len(parts) > 2 else ""
                clicked_pos = int(parts[3]) if len(parts) > 3 and str(parts[3]).isdigit() else 0

                res = self.api_req(f"tik/zuixin/{pg_str}/30/time/hjm.ojbk")
                records = res.get('records', res.get('list', [])) if isinstance(res, dict) else res
                pages = int(res.get('pages', 1)) if isinstance(res, dict) else 1

                vod_name = "短剧推荐"
                vod_pic = ""
                clicked_idx = clicked_pos if clicked_pos < len(records) else 0

                for i, item in enumerate(records):
                    tik = item.get('dataTik', item)
                    if str(tik.get('id')) == str(clicked_id):
                        clicked_idx = i
                        vod_name = tik.get('title', '热门短剧')
                        vod_pic = self.get_proxy_url('image', tik.get('imgurl', ''))
                        break

                clicked_item = records[clicked_idx] if records else None
                clicked_tid = str((clicked_item.get('dataTik', clicked_item) if isinstance(clicked_item, dict) else {}).get('id', '')) if clicked_item else ''
                seen = {clicked_tid} if clicked_tid else set()
                avoid = set(getattr(self, 'last_tiktok_pool', set())) - seen
                pool = []
                base_pool = [x for j, x in enumerate(records) if j != clicked_idx]
                random.shuffle(base_pool)
                for it in base_pool:
                    tk = it.get('dataTik', it) if isinstance(it, dict) else {}
                    tid0 = str(tk.get('id', ''))
                    if tid0 and tid0 not in seen and tid0 not in avoid:
                        seen.add(tid0)
                        pool.append(it)
                for rp in random.sample(range(1, max(2, pages + 1)), min(10, pages)) if pages > 1 else []:
                    if len(pool) >= 29: break
                    if str(rp) == str(pg_str): continue
                    rr = self.api_req(f"tik/zuixin/{rp}/30/time/hjm.ojbk")
                    rlist = rr.get('records', rr.get('list', [])) if isinstance(rr, dict) else rr
                    tmp = list(rlist) if isinstance(rlist, list) else []
                    random.shuffle(tmp)
                    for it in tmp:
                        tk = it.get('dataTik', it) if isinstance(it, dict) else {}
                        tid0 = str(tk.get('id', ''))
                        if tid0 and tid0 not in seen and tid0 not in avoid:
                            seen.add(tid0)
                            pool.append(it)
                            if len(pool) >= 29: break
                if len(pool) < 29:
                    avoid = set()
                    for rp in random.sample(range(1, max(2, pages + 1)), min(8, pages)) if pages > 1 else []:
                        if len(pool) >= 29: break
                        rr = self.api_req(f"tik/zuixin/{rp}/30/time/hjm.ojbk")
                        rlist = rr.get('records', rr.get('list', [])) if isinstance(rr, dict) else rr
                        tmp = list(rlist) if isinstance(rlist, list) else []
                        random.shuffle(tmp)
                        for it in tmp:
                            tk = it.get('dataTik', it) if isinstance(it, dict) else {}
                            tid0 = str(tk.get('id', ''))
                            if tid0 and tid0 not in seen:
                                seen.add(tid0)
                                pool.append(it)
                                if len(pool) >= 29: break
                random.shuffle(pool)
                ordered_records = ([clicked_item] if clicked_item else []) + pool[:29]
                self.last_tiktok_pool = {str((x.get('dataTik', x) if isinstance(x, dict) else {}).get('id', '')) for x in ordered_records if isinstance(x, dict)}

                play_list = []
                for i, item in enumerate(ordered_records):
                    tik = item.get('dataTik', item)
                    url = tik.get('movieurl', '')
                    title = str(tik.get('title', f'上滑继续刷剧')).replace('#', ' ').replace('$', ' ')
                    if url:
                        play_list.append(f"{title}$video_short_play${clicked_id}${i}${url}")

                vod['vod_name'] = vod_name
                vod['vod_pic'] = vod_pic
                vod['vod_play_from'] = '抖涩_' + str(clicked_id)
                vod['vod_play_url'] = "#".join(play_list)
                vod['vod_player'] = "short"

            elif vod_id.startswith('video_live$'):
                url = vod_id.split('$', 1)[1]
                vod['vod_name'] = "Live"
                vod['vod_play_from'] = 'R-Live'
                vod['vod_play_url'] = f"Play${url}"
                vod['vod_player'] = "video"

            return {'list': [vod]}
        except Exception as e:
            return {'list': []}

    def playerContent(self, flag, id, vipFlags):
        try:
            if id.startswith('comic_play$'):
                cid = id.split('$')[1]
                res = self.api_req(f"manhua/data/zj/{cid}")
                img_urls = str(res.get('imgurl', '')).split(',')
                proxy_urls = [self.get_proxy_url('image', u) for u in img_urls if u]
                return {'parse': 0, 'url': 'pics://' + '&&'.join(proxy_urls), 'vod_player': 'pics', 'header': {}}

            elif id.startswith('ysm_play$'):
                cid = id.split('$')[1]
                res = self.api_req(f"manhua/data/zjv2/{cid}/hjm.ojbk")
                img_urls = [u for u in str(res.get('imgurl', '')).split(',') if u]
                if img_urls:
                    return {'parse': 0, 'url': img_urls[0], 'vod_player': 'music', 'header': self.headers}
                return {'parse': 0, 'url': 'http://empty'}

            elif id.startswith('book_play$'):
                cid = id.split('$')[1]
                data = self.api_req(f"book/data/zj/{cid}")
                txturl = data.get('txturl', '')
                txt = ""

                if txturl:
                    if not txturl.startswith('http'):
                        txturl = urllib.parse.urljoin("https://igtcqqindd4.icu/", txturl)

                    r = self.session.get(txturl, headers={"User-Agent": "Mozilla/5.0"}, verify=False, timeout=10)
                    if r.status_code == 200:
                        raw_bytes = r.content
                        if b'<html' in raw_bytes[:20].lower():
                            txt = "Novel blocked by WAF."
                        elif '.bnc' in txturl:
                            is_decoded = False
                            try:
                                clean_b64 = re.sub(b'\s+', b'', raw_bytes)
                                if re.match(b'^[A-Za-z0-9+/=]+$', clean_b64) and len(clean_b64) > 20:
                                    txt = base64.b64decode(clean_b64).decode('utf-8', 'ignore')
                                    if len(txt) > 10: is_decoded = True
                            except: pass

                            if not is_decoded:
                                try:
                                    cipher_bytes = raw_bytes
                                    remainder = len(cipher_bytes) % 16
                                    if remainder != 0:
                                        cipher_bytes += b'\x00' * (16 - remainder)
                                    key = b'525202f9149e061d'
                                    cipher = AES.new(key, AES.MODE_ECB)
                                    decrypted = cipher.decrypt(cipher_bytes)
                                    pad_len = decrypted[-1]
                                    if 1 <= pad_len <= 16 and decrypted[-pad_len:] == bytes([pad_len]) * pad_len:
                                        decrypted = decrypted[:-pad_len]
                                    txt = decrypted.decode('utf-8', 'ignore')
                                except Exception as e:
                                    txt = f"AES Error: {e}"
                        else:
                            txt = r.text
                    else:
                        txt = f"HTTP Error: {r.status_code}"

                txt = re.sub(r'^\s+|\s+$', '', txt)
                lines = [l.strip() for l in txt.split('\n') if l.strip()]
                content = "　　" + "\n\n　　".join(lines) if lines else "Empty or Decode Failed"

                return {
                    "parse": 0,
                    "url": f"novel://{json.dumps({'title': 'Read', 'content': content}, ensure_ascii=False)}",
                    "vod_player": "novel",
                    "header": ""
                }

            elif id.startswith('video_short_play$'):
                url = id.split('$')[-1]
                return {'parse': 0, 'url': url, 'vod_player': 'short', 'header': self.headers}

            else:
                return {'parse': 0, 'url': id, 'header': self.headers}

        except Exception as e:
            pass

        return {"parse": 0, "url": "toast://Parse Failed", "header": ""}

    def localProxy(self, param):
        action = param.get('action')
        url = base64.b64decode(param.get('url')).decode('utf-8')

        try:
            r = self.session.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10, verify=False)

            if '.bnc' in url:
                cipher_bytes = r.content
                try:
                    text_content = cipher_bytes.decode('ascii').strip()
                    if re.match(r'^[A-Za-z0-9+/=]+$', text_content):
                        cipher_bytes = base64.b64decode(text_content)
                except: pass

                remainder = len(cipher_bytes) % 16
                if remainder != 0:
                    cipher_bytes += b'\x00' * (16 - remainder)

                cipher = AES.new(b"525202f9149e061d", AES.MODE_ECB)
                decrypted = cipher.decrypt(cipher_bytes)
                if action == 'image': return [200, "image/jpeg", decrypted]
                return [200, "text/plain; charset=utf-8", decrypted]

            elif '.html' in url:
                b64_str = r.text.strip() + "=" * ((4 - len(r.text.strip()) % 4) % 4)
                decrypted = base64.b64decode(b64_str)
                if action == 'image': return [200, "image/jpeg", decrypted]
                return [200, "text/plain; charset=utf-8", decrypted]

            else:
                resp_bytes = r.content
                key = b'2019ysapp7527'
                limit = min(100, len(resp_bytes))
                data_ba = bytearray(resp_bytes)
                for i in range(limit):
                    data_ba[i] ^= key[i % len(key)]
                decrypted = bytes(data_ba)
                if action == 'image': return [200, "image/jpeg", decrypted]
                return [200, "text/plain; charset=utf-8", decrypted]

        except Exception as e:
            return [500, "text/plain", str(e).encode('utf-8')]
