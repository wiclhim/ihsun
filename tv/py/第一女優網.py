# -*- coding: utf-8 -*-
"""第一女優網 JSON API spider for TVBox / OK影視。

原站 https://www.av01.org 目前回 492「安全防御 - 工作量验证」
（工作量證明挑戰頁），VM 拿不到內容；同一營運方的新站
AV01.tv（https://www.av01.media，DNS 與 av01.org／video01.org
為連號 IP 198.18.138.155–.158）不設挑戰、API 可直接存取，
故以 av01.media 的公開 JSON API 作為同營運方鏡像：
- 列表 GET /api/v1/videos/types/latest?page=&limit=
  ／hottest（total 10000）
- 搜尋 POST /api/v1/videos/search?lang=tw
  {"query": ..., "pagination": {"page": ..., "limit": 20}}
- 詳情 GET /api/v1/videos/{id}（標題取 title_translations.tw 繁體）
- 播放 GET /api/v1/videos/{id}/manifest/master.m3u8（實測 200，
  有效 HLS master playlist）
- 封面需先取 https://files.iw01.xyz/edge/geo.js?json 換 token_v2，
  再拼 https://files.iw01.xyz/covers/{id}/640.jpg?...（token 600 秒有效）

注意：av01.media 內容為日本 AV（JAV）目錄，與舊 xbpq 設定檔
描述的舊版站結構不同；是否為同一頻道預期的內容，請在手機上
確認。若手機上 av01.org 仍可正常開啟，舊站亦可繼續用舊 json。

改寫自 tv/xbpq/第一女優網.json（飛魚規則）。
"""
import re
import time

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    SITE = "https://www.av01.media"
    API = "https://www.av01.media/api/v1"
    GEO_URL = "https://files.iw01.xyz/edge/geo.js?json"
    R2_BASE = "https://files.iw01.xyz"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "application/json, text/html;q=0.9, */*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://www.av01.media/",
    }
    # 分類 id（API 類型）→ 顯示用繁體名
    CATEGORIES = (
        ("latest", "最新影片"),
        ("hottest", "最熱門"),
    )
    PAGE_SIZE = 20

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)
        self._geo = None
        self._geo_at = 0

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "第一女優網"

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name}
                   for cid, name in self.CATEGORIES]
        data = self._list("latest", 1)
        return {"class": classes,
                "list": self._videos(data),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        data = self._list("latest", 1)
        return {"list": self._videos(data), "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "latest").strip()
        if tid not in ("latest", "hottest"):
            tid = "latest"
        data = self._list(tid, page)
        videos = self._videos(data)
        pagination = (data or {}).get("pagination") or {}
        total = pagination.get("total") or 0
        total_pages = pagination.get("totalPages") or page
        return {"page": page, "pagecount": total_pages,
                "limit": self.PAGE_SIZE, "total": total,
                "list": videos, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        # 關鍵字原樣傳，不做繁簡轉換；站方搜尋同時比對標題／女優／番號。
        page = self._page(pg)
        key = (key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        data = None
        for attempt in range(3):
            try:
                resp = self.session.post(
                    self.API + "/videos/search?lang=tw",
                    json={"query": key,
                          "pagination": {"page": page,
                                         "limit": self.PAGE_SIZE}},
                    timeout=30)
            except requests.RequestException:
                time.sleep(1 + attempt)
                continue
            if resp.status_code != 200:
                time.sleep(1 + attempt)
                continue
            try:
                data = resp.json()
            except ValueError:
                data = None
            break
        videos = self._videos(data)
        pagination = (data or {}).get("pagination") or {}
        total = pagination.get("total") or 0
        total_pages = pagination.get("totalPages") or page
        return {"page": page, "pagecount": total_pages,
                "limit": self.PAGE_SIZE, "total": total,
                "list": videos, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        vid = str(ids[0]).strip()
        data = self._get_json("%s/videos/%s" % (self.API, vid))
        if not isinstance(data, dict) or not data.get("id"):
            return {"list": [], "parse": 0, "jx": 0}
        title = self._tw(data.get("title_translations")) or \
            data.get("title") or ""
        actresses = []
        for a in data.get("actresses") or []:
            name = self._tw(a.get("name_translations")) or a.get("name")
            if name:
                actresses.append(name)
        tags = []
        for t in data.get("tags") or []:
            name = self._tw(t.get("name_translations")) or t.get("name")
            if name:
                tags.append(name)
        maker = self._tw(data.get("maker_translations")) or \
            data.get("maker") or ""
        desc = self._tw(data.get("description_translations")) or \
            data.get("description") or ""
        duration = data.get("duration") or 0
        remarks = self._fmt_duration(duration)
        views = data.get("views")
        if views:
            remarks = (remarks + " · %d次觀看" % views).strip(" ·")
        return {"list": [{
            "vod_id": str(data["id"]),
            "vod_name": title,
            "vod_pic": self._cover(data["id"]),
            "vod_actor": "、".join(actresses),
            "vod_director": maker,
            "vod_remarks": remarks,
            "vod_content": desc or title,
            "vod_tag": "、".join(tags),
            "vod_play_from": "第一女優網",
            "vod_play_url": "高清$%s/videos/%s/manifest/master.m3u8"
                            % (self.API, data["id"]),
        }], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "").strip()
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        return {"parse": 0, "playUrl": "", "url": url,
                "header": {"User-Agent": self.HEADERS["User-Agent"],
                           "Referer": self.SITE + "/"}}

    def isVideoFormat(self, url):
        u = str(url or "").lower()
        return u.endswith(".m3u8") or ".m3u8?" in u or u.endswith(".mp4")

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    # -- 內部工具 --

    def _list(self, kind, page):
        return self._get_json(
            "%s/videos/types/%s?page=%d&limit=%d"
            % (self.API, kind, page, self.PAGE_SIZE))

    def _get_json(self, url):
        for attempt in range(3):
            try:
                resp = self.session.get(url, timeout=25)
            except requests.RequestException:
                time.sleep(1 + attempt)
                continue
            if resp.status_code != 200:
                time.sleep(1 + attempt)
                continue
            try:
                return resp.json()
            except ValueError:
                return None
        return None

    def _videos(self, data):
        items = []
        if not isinstance(data, dict):
            return items
        for v in data.get("videos") or []:
            vid = v.get("id")
            if not vid:
                continue
            title = self._tw(v.get("title_translations")) or \
                v.get("title") or ""
            if not title:
                continue
            actresses = []
            for a in v.get("actresses") or []:
                name = self._tw(a.get("name_translations")) or \
                    a.get("name")
                if name:
                    actresses.append(name)
            items.append({
                "vod_id": str(vid),
                "vod_name": title,
                "vod_pic": self._cover(vid),
                "vod_actor": "、".join(actresses),
                "vod_remarks": self._fmt_duration(v.get("duration") or 0),
            })
        return items

    def _cover(self, vid):
        """封面需帶 geo token；拿不到 token 時回空圖，不擋列表。"""
        geo = self._geo_token()
        if not geo:
            return ""
        token, expires, ip = geo
        return ("%s/covers/%s/640.jpg?token_v2=%s&expires=%s&ip=%s"
                % (self.R2_BASE, vid, token, expires, ip))

    def _geo_token(self):
        # geo token TTL 600 秒，快取在 session 內重用。
        if self._geo and time.time() - self._geo_at < 500:
            return self._geo
        data = self._get_json(self.GEO_URL)
        if isinstance(data, dict) and data.get("token_v2"):
            self._geo = (data["token_v2"], data.get("expires", ""),
                         data.get("ip", ""))
            self._geo_at = time.time()
            return self._geo
        return None

    @staticmethod
    def _tw(translations):
        if isinstance(translations, dict):
            return translations.get("tw") or translations.get("hk") or \
                translations.get("cn") or ""
        return ""

    @staticmethod
    def _fmt_duration(seconds):
        try:
            seconds = int(seconds)
        except (TypeError, ValueError):
            return ""
        if seconds <= 0:
            return ""
        h, rem = divmod(seconds, 3600)
        m, s = divmod(rem, 60)
        if h:
            return "%d:%02d:%02d" % (h, m, s)
        return "%d:%02d" % (m, s)

    @staticmethod
    def _page(pg):
        try:
            return max(1, int(pg))
        except (TypeError, ValueError):
            return 1
