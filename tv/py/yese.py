# -*- coding: utf-8 -*-
"""yese（夜色）HTML spider for TVBox / OK影視。

站方 https://yese.co（MacCMS 類站）：首頁只有分類索引、沒有影片
列表，影片在 /vod/show/class/{分類}/id/1/page/{頁}/；列表卡片
在 div.col-6.col-sm-4.col-lg-3 裡（連結 /vod/play/id/{id}/
sid/1/nid/1/、封面 img data-src、標題在 h6.title）；播放頁
的 <script> 裡有 var uul = '在线播放$https://…/index.m3u8…'，
直接取其中的 m3u8。

注意：
- 分類網址用站方自己的簡體名（例如 亚洲情色、国产主播），
  用繁體 亞洲情色 會被站方當成未知分類、回分類索引頁；spider
  內部以簡體名拼網址，顯示名用繁體。
- 搜尋 /vod/search/page/{頁}/wd/{關鍵字}/：關鍵字原樣傳，
  不做繁簡轉換；實測簡體「国产」有 24 筆，繁體「國產」回 0 筆，
  是站方本身的行為。
- 本頻道目前不在播放清單上（xbpq 27 個項目對 28 個檔案，缺的
  就是 yese），是否加入由上層決定。
"""
import re
import time
from urllib.parse import quote

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


# （網址用簡體名，顯示用繁體名）
CATEGORIES = (
    ("亚洲情色", "亞洲情色"),
    ("中文字幕", "中文字幕"),
    ("国产主播", "國產主播"),
    ("国产自拍", "國產自拍"),
    ("Hey动画", "Hey動畫"),
    ("无码专区", "無碼專區"),
    ("欧美性爱", "歐美性愛"),
    ("卡通动画", "卡通動畫"),
    ("熟女人妻", "熟女人妻"),
    ("巨乳美乳", "巨乳美乳"),
    ("强奸乱伦", "強姦亂倫"),
    ("制服诱惑", "制服誘惑"),
    ("少女萝莉", "少女蘿莉"),
    ("女同性恋", "女同性戀"),
    ("丝袜长腿", "絲襪長腿"),
    ("重口色情", "重口色情"),
)
_URL_NAME = {name: url for url, name in CATEGORIES}
_FIRST_URL = CATEGORIES[0][0]


class Spider(BaseSpider):
    SITE = "https://yese.co"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://yese.co/",
    }

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "yese"

    def homeContent(self, filter):
        classes = [{"type_id": url, "type_name": name}
                   for url, name in CATEGORIES]
        # 首頁本身只有分類索引，首頁列表取第一個分類的第 1 頁。
        return {"class": classes,
                "list": self._list_page(
                    self._category_url(_FIRST_URL, 1)),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list_page(
                    self._category_url(_FIRST_URL, 1)),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "").strip()
        if tid not in _URL_NAME and tid not in [u for u, _ in CATEGORIES]:
            tid = _FIRST_URL
        url = self._category_url(tid, page)
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page, "pagecount": 9999, "limit": 24,
                "total": 0, "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        # 關鍵字原樣傳，不做繁簡轉換。
        page = self._page(pg)
        url = "%s/vod/search/page/%d/wd/%s/" % (
            self.SITE, page, quote(str(key or "")))
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page, "pagecount": 9999, "limit": 24,
                "total": 0, "list": items, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        vid = str(ids[0]).strip()
        url = self._abs_url(vid)
        html = self._fetch(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        play_url = self._play_url(html)
        if not play_url:
            return {"list": [], "parse": 0, "jx": 0}
        title = self._title(html)
        return {"list": [{
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": "",
            "vod_content": title,
            "vod_remarks": "",
            "vod_play_from": "yese",
            "vod_play_url": "播放$" + play_url,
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
        return u.endswith(".m3u8") or ".m3u8?" in u or u.endswith(".mp4")

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _category_url(self, url_name, page):
        return "%s/vod/show/class/%s/id/1/page/%d/" % (
            self.SITE, quote(url_name), page)

    def _list_page(self, url):
        html = self._fetch(url)
        return self._parse_list(html) if html else []

    def _fetch(self, url):
        for attempt in range(3):
            try:
                resp = self.session.get(url, timeout=25)
            except requests.RequestException:
                time.sleep(1 + attempt)
                continue
            if resp.status_code != 200:
                time.sleep(1 + attempt)
                continue
            return resp.text or ""
        return ""

    def _parse_list(self, html):
        items = []
        if not html:
            return items
        seen = set()
        chunks = re.split(
            r'<div class="col-6 col-sm-4 col-lg-3">', html)
        for chunk in chunks[1:]:
            m = re.search(r'<a href="(/vod/play/id/\d+/sid/\d+/nid/\d+/)"',
                          chunk)
            if not m:
                continue
            href = m.group(1)
            if href in seen:
                continue
            seen.add(href)
            title = ""
            tm = re.search(
                r'<h6 class="title">\s*<a[^>]*>([^<]+)</a>', chunk, re.S)
            if tm:
                title = tm.group(1).strip()
            if not title:
                am = re.search(r'<img[^>]*title="([^"]+)"', chunk)
                title = am.group(1).strip() if am else ""
            pic = ""
            im = re.search(r'<img[^>]*data-src="([^"]+)"', chunk)
            if im:
                pic = im.group(1)
            if not title:
                continue
            items.append({"vod_id": href, "vod_name": title,
                          "vod_pic": pic, "vod_remarks": ""})
        return items

    def _play_url(self, html):
        if not html:
            return ""
        m = re.search(r"var uul\s*=\s*'([^']+)'", html)
        if m:
            mu = re.search(r'(https?://[^\s\'"]+\.m3u8)', m.group(1))
            if mu:
                return mu.group(1)
        m = re.search(r'(https?://[^\s\'"]+\.m3u8[^\s\'"]*)', html)
        return m.group(1) if m else ""

    def _page(self, pg):
        try:
            return max(1, int(pg))
        except (TypeError, ValueError):
            return 1

    def _abs_url(self, path):
        if path.startswith("http"):
            return path
        return self.SITE + (path if path.startswith("/") else "/" + path)

    def _title(self, html):
        m = re.search(r'<title>([^<]+)</title>', html or "")
        if not m:
            return ""
        title = m.group(1).strip()
        title = title.replace("正在播放", "", 1).strip()
        for suffix in ("在线播放", "在线播"):
            if title.endswith(suffix):
                title = title[:-len(suffix)].strip()
        return title.split("夜色")[0].strip() or title
