# -*- coding: utf-8 -*-
"""XNXX for TVBox / OK影視。

主站 https://www.xnxx.com。
列表：.mozaique / .thumb-block，標題 .thumb-under a，圖片 img[data-src]。
注意舊規則的分類頁碼從 0 起，/{cateId}/0 會回 404；現行分頁是 1 起，
{cateId}/{pg}（第 1 頁也可不帶頁碼）。首頁推薦用 /best/（會 302 到當月
/best/2026-11 這類位址）。
詳情頁內含直連 hls m3u8 與 mp4_sd，皆可直接播放。
"""
import re
import urllib.parse

import requests
from bs4 import BeautifulSoup

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    HOST = "https://www.xnxx.com"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/124.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://www.xnxx.com/",
    }
    # 分類顯示名（繁體）→ 站內路徑
    CATEGORIES = [
        ("今日精選", "/todays-selection"),
        ("最多觀看", "/hits"),
        ("熱門", "/search/hot"),
        ("亞洲", "/search/asian_woman"),
        ("中國", "/search/中国"),
        ("日本", "/search/japanese+porn"),
        ("麻豆", "/search/麻豆"),
        ("全部視頻", "/search/国产"),
    ]
    ITEM_SEL = ".thumb-block"

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "XNXX"

    def homeContent(self, filter):
        classes = [{"type_id": path, "type_name": name}
                   for name, path in self.CATEGORIES]
        return {"class": classes, "list": self._list(self.HOST + "/best/"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list(self.HOST + "/best/"), "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "/todays-selection").strip()
        tid = "/".join(urllib.parse.quote(seg, safe="+")
                       for seg in tid.strip("/").split("/"))
        url = "%s/%s/%d" % (self.HOST, tid, page)
        return {"page": page, "pagecount": page + 1, "limit": 36,
                "total": 0, "list": self._list(url), "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 36, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        page = self._page(pg)
        base = "%s/search/%s" % (self.HOST, urllib.parse.quote(key))
        url = base if page <= 1 else "%s/%d" % (base, page)
        return {"page": page, "pagecount": page + 1, "limit": 36, "total": 0,
                "list": self._list(url), "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = str(ids[0]).strip()
        if not url.startswith("http"):
            url = self.HOST + url
        try:
            resp = self.session.get(url, timeout=15)
            html = resp.text
        except requests.RequestException:
            return {"list": [], "parse": 0, "jx": 0}
        soup = BeautifulSoup(html, "html.parser")
        title = ""
        if soup.title and soup.title.string:
            title = soup.title.string.strip().split(" - XNXX.COM")[0]
        m3u8 = ""
        match = re.search(r'(https?://[^\s"\'<>\\]+\.m3u8[^\s"\'<>\\]*)', html)
        if match:
            m3u8 = match.group(1)
        mp4 = ""
        match = re.search(
            r'(https?://[^\s"\'<>\\]+mp4_sd\.mp4[^\s"\'<>\\]*)', html)
        if match:
            mp4 = match.group(1)
        if not m3u8 and not mp4:
            return {"list": [], "parse": 0, "jx": 0}
        plays = []
        if m3u8:
            plays.append("高清$%s" % m3u8)
        if mp4:
            plays.append("標清$%s" % mp4)
        meta = soup.select_one(".metadata")
        return {"list": [{
            "vod_id": url,
            "vod_name": title,
            "vod_remarks": meta.get_text(" ", strip=True) if meta else "",
            "vod_play_from": "XNXX",
            "vod_play_url": "#".join(plays),
        }], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "").strip()
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        return {"parse": 0, "playUrl": "", "url": url,
                "header": {"Referer": self.HOST + "/",
                           "User-Agent": self.HEADERS["User-Agent"]}}

    def isVideoFormat(self, url):
        return str(url or "").lower().split("?")[0].endswith((".m3u8", ".mp4"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _list(self, url):
        try:
            resp = self.session.get(url, timeout=15)
        except requests.RequestException:
            return []
        if resp.status_code != 200:
            return []
        soup = BeautifulSoup(resp.text, "html.parser")
        items = []
        for el in soup.select(self.ITEM_SEL):
            a = el.select_one("a")
            if not a or not a.get("href"):
                continue
            under = el.select_one(".thumb-under a")
            title = ""
            if under:
                title = under.get_text(strip=True)
            if not title:
                title = a.get("title") or a.get_text(" ", strip=True)
            if not title:
                continue
            img = el.select_one("img")
            pic = ""
            if img:
                pic = img.get("data-src") or img.get("src") or ""
            meta = el.select_one(".metadata")
            items.append({
                "vod_id": self._abs(a["href"]),
                "vod_name": title.strip(),
                "vod_pic": pic,
                "vod_remarks": meta.get_text(" ", strip=True) if meta else "",
            })
        return items

    def _abs(self, href):
        if href.startswith("http"):
            return href
        return self.HOST + href if href.startswith("/") else self.HOST + "/" + href

    @staticmethod
    def _page(value):
        try:
            return max(1, int(value))
        except (TypeError, ValueError):
            return 1
