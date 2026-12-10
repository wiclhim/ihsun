# -*- coding: utf-8 -*-
"""強國AV public JSON API for TVBox / OK影視。

站方已改版成 Nuxt 3 SPA，頁面本身沒有影片列表，資料全部走
chavapi.freeaav.xyz 的 JSON API。API token 是站方公開寫在首頁
Nuxt 設定裡的公開 token（與站方前端用的同一組），本檔會在
401 時重新去首頁抓一次，token 換了也能自己恢復。
影片是直連 mp4，CDN 要求帶 Referer，否則回 404。
"""
import re

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    API_BASE = "https://chavapi.freeaav.xyz"
    SITE = "https://chineseav.xyz"
    # 站方首頁公開設定裡的 token；401 時會自動重新抓取。
    API_TOKEN = "chineseav_2026_secret"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "application/json",
        "Referer": SITE + "/",
    }
    # API 分類名（簡體，照 API 回傳原樣拿去請求）→ 顯示用繁體名
    CATEGORY_NAMES = {
        "91制片厂": "91製片廠",
        "Hong Kong Doll": "Hong Kong Doll",
        "Pussy Hunter": "Pussy Hunter",
        "SA国际传媒": "SA國際傳媒",
        "SWAG Live": "SWAG Live",
        "Swag A片": "Swag A片",
        "亞裔素人網紅": "亞裔素人網紅",
        "印度婊子": "印度婊子",
        "吴梦梦频道": "吳夢夢頻道",
        "國產AV": "國產AV",
        "大象传媒": "大象傳媒",
        "天美传媒": "天美傳媒",
        "微密圈传媒": "微密圈傳媒",
        "星空无限传媒": "星空無限傳媒",
        "杏吧原创": "杏吧原創",
        "果冻传媒": "果凍傳媒",
        "泰国婊子": "泰國婊子",
        "皇家华人": "皇家華人",
        "精东传媒": "精東傳媒",
        "色控工作室": "色控工作室",
        "菲律宾婊子": "菲律賓婊子",
        "蜜桃传媒": "蜜桃傳媒",
        "韩国婊子": "韓國婊子",
        "香蕉视频": "香蕉視頻",
        "麻豆传媒": "麻豆傳媒",
    }
    SORTS = (("newest", "最新"), ("popular", "最熱"), ("top_rated", "好評"))

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)
        self._token = self.API_TOKEN
        self._categories = None

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "強國AV"

    def homeContent(self, filter):
        classes = [{"type_id": "__latest__", "type_name": "最新影片"}]
        for name in self._get_categories():
            classes.append({"type_id": name,
                            "type_name": self.CATEGORY_NAMES.get(name, name)})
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
            "vod_play_from": "強國AV",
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
        return str(url or "").lower().endswith(".mp4")

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _get_categories(self):
        if self._categories is None:
            data = self._api("/api/categories")
            names = data.get("data") or []
            self._categories = [str(n) for n in names if n]
        return self._categories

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
