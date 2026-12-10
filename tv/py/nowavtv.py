# -*- coding: utf-8 -*-
"""NOWAV.TV public JSON API for TVBox / OK影視。

原站 nowav.tv 301 轉到 pigav.com（與朱古力2 同一後端），
nowav.tv 本身已無獨立內容；pigav 的鏡像 pigav.xyz 可直接存取
（首頁 200，Nuxt 3 SPA），其公開前端設定寫明 API 位置：
  apiBase https://pigav-api.javcdn.online，
  apiToken "chineseav_2026_secret"（與站方前端用的同一組公開 token）。
本檔沿用該 pigav JSON API（與 tv/py/朱古力2.py 同一後端、同一寫法，
tv/py/強國av.py 的 contentos 後端模式）：首頁 17901 筆、分類、
搜尋、詳情皆實測可用，影片是直連 mp4，HEAD 回 200。
nowav.tv、dbro.news、pigav.com 三站現為同一站內容，故三個 spider
共用同一 API，只差顯示名稱；分類與朱古力2 相同。
API token 是站方公開寫在首頁 Nuxt 設定裡的公開 token，
本檔會在 401 時重新去首頁抓一次，token 換了也能自己恢復。

分類是 API 的標籤（站內資料以簡體標籤儲存，請求時照原樣送；
顯示名稱用繁體中文）。/api/categories 回的是 4912 條標籤組合字串，
不能直接當分類列，本檔改用實測有內容的熱門標籤當分類。
"""
import re

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    API_BASE = "https://pigav-api.javcdn.online"
    SITE = "https://pigav.xyz"
    # 站方首頁公開設定裡的 token；401 時會自動重新抓取。
    API_TOKEN = "chineseav_2026_secret"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "application/json",
        "Referer": SITE + "/",
    }
    # API 分類值（簡體，照 API 資料原樣拿去請求）→ 顯示用繁體名
    # 筆數為 2026-12-10 實測 /api/videos/by-category 的 total
    CATEGORIES = [
        ("无码", "無碼"),          # 17897
        ("中出", "中出"),          # 5592
        ("巨乳", "巨乳"),          # 4127
        ("口交", "口交"),          # 3599
        ("HD高畫質", "HD高畫質"),  # 3300
        ("不戴套", "不戴套"),      # 2687
        ("素人", "素人"),          # 2155
        ("打手槍", "打手槍"),      # 1994
        ("69體位", "69體位"),      # 1766
        ("騎乘位", "騎乘位"),      # 1751
        ("中文", "中文"),          # 1718
        ("窈窕", "窈窕"),          # 1637
        ("按摩棒", "按摩棒"),      # 1584
        ("自慰", "自慰"),          # 1460
        ("單體作品", "單體作品"),  # 1434
        ("白虎", "白虎"),          # 1209
        ("乳交", "乳交"),          # 1142
        ("美乳", "美乳"),          # 1125
        ("FC2", "FC2"),            # 1027
        ("痴女", "痴女"),          # 1011
    ]
    SORTS = (("newest", "最新"), ("popular", "最熱"), ("top_rated", "好評"))

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)
        self._token = self.API_TOKEN

    def init(self, extend=""):
        return None

    def getName(self):
        return "NOWAV.TV"

    def homeContent(self, filter):
        classes = [{"type_id": "__latest__", "type_name": "最新影片"}]
        for value, name in self.CATEGORIES:
            classes.append({"type_id": value, "type_name": name})
        filters = {}
        sort_values = [{"n": label, "v": value} for value, label in self.SORTS]
        for cls in classes:
            filters[cls["type_id"]] = [{"key": "sort", "name": "排序",
                                        "value": sort_values}]
        return {"class": classes, "filters": filters,
                "list": self._videos(self._api("/api/videos",
                                               {"page": 1, "sort": "newest"})),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._videos(self._api("/api/videos",
                                               {"page": 1, "sort": "newest"})),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        sort = "newest"
        if isinstance(extend, dict):
            sort = extend.get("sort") or sort
        if str(tid) in ("", "__latest__", "newest"):
            data = self._api("/api/videos", {"page": page, "sort": sort})
        else:
            data = self._api("/api/videos/by-category",
                             {"cat": str(tid), "page": page, "sort": sort})
        total = data.get("total") or 0
        return {"page": page,
                "pagecount": (int(total) + 19) // 20 if total else page,
                "limit": 20, "total": int(total),
                "list": self._videos(data), "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 50, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        data = self._api("/api/search", {"q": key})
        total = data.get("total") or len(data.get("data") or [])
        return {"page": 1, "pagecount": 1, "limit": 50, "total": int(total),
                "list": self._videos(data), "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        item = self._api("/api/video/" + str(ids[0]).strip())
        if not item or not item.get("video_url"):
            return {"list": [], "parse": 0, "jx": 0}
        return {"list": [{
            "vod_id": str(item.get("id") or ids[0]),
            "vod_name": item.get("title") or "",
            "vod_pic": item.get("thumbnail") or "",
            "vod_content": item.get("description") or "",
            "vod_year": str(item.get("created_at") or "")[:4],
            "vod_remarks": self._remarks(item),
            "type_name": item.get("categories") or "",
            "vod_play_from": "NOWAV.TV",
            "vod_play_url": "播放$" + item["video_url"],
        }], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "")
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        return {"parse": 0, "playUrl": "", "url": url,
                "header": {"User-Agent": self.HEADERS["User-Agent"],
                           "Referer": self.SITE + "/"}}

    def isVideoFormat(self, url):
        u = str(url or "").lower()
        return u.endswith(".mp4") or u.endswith(".m3u8")

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _api(self, path, params=None):
        params = dict(params or {})
        for attempt in range(2):
            params["token"] = self._token
            try:
                resp = self.session.get(self.API_BASE + path, params=params,
                                        timeout=15)
            except requests.RequestException:
                return {}
            if resp.status_code == 401 and attempt == 0:
                if self._refresh_token():
                    continue
                return {}
            if resp.status_code != 200:
                return {}
            try:
                data = resp.json()
            except ValueError:
                return {}
            return data if isinstance(data, dict) else {}
        return {}

    def _refresh_token(self):
        try:
            html = self.session.get(self.SITE + "/", timeout=15).text
        except requests.RequestException:
            return False
        match = re.search(r'apiToken\s*:\s*"([^"]+)"', html)
        if match and match.group(1) != self._token:
            self._token = match.group(1)
            return True
        return False

    @staticmethod
    def _videos(data):
        items = []
        for raw in (data or {}).get("data") or []:
            if not raw.get("id") or not raw.get("title"):
                continue
            items.append({
                "vod_id": str(raw["id"]),
                "vod_name": raw["title"],
                "vod_pic": raw.get("thumbnail") or "",
                "vod_remarks": Spider._remarks(raw),
            })
        return items

    @staticmethod
    def _remarks(raw):
        parts = []
        try:
            seconds = int(raw.get("duration") or 0)
            if seconds > 0:
                parts.append("%d:%02d" % (seconds // 60, seconds % 60))
        except (TypeError, ValueError):
            pass
        try:
            views = int(raw.get("views") or 0)
            if views > 0:
                parts.append("👁%d" % views)
        except (TypeError, ValueError):
            pass
        return " ".join(parts)

    @staticmethod
    def _page(value):
        try:
            return max(1, int(value))
        except (TypeError, ValueError):
            return 1
