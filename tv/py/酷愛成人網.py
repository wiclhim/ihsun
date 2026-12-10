# -*- coding: utf-8 -*-
"""酷愛成人網（現為 52papa.tv）for TVBox / OK影視。

主站 https://www.52papa.tv/，WordPress 新版型。
列表：#masonry / article.masonry-item，標題 .entry-title a；
分類 ?cat={cateId}&paged={pg}（最新 cat 為空、只帶 paged）；
搜尋 ?s={wd}。
詳情：播放器是 iframe#allmyplayer（video1.yocoolnet.in），
iframe 頁內含直連 m3u8。
"""
import re

import requests
from bs4 import BeautifulSoup

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    HOST = "https://www.52papa.tv"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9",
        "Referer": "https://www.52papa.tv/",
    }
    # 分類顯示名（繁體）→ cat 參數（空字串 = 最新）
    CATEGORIES = [
        ("最新", ""),
        ("中文字幕", "5"),
        ("自拍", "7"),
    ]
    ITEM_SEL = "#masonry article.masonry-item"

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "酷愛成人網"

    def homeContent(self, filter):
        classes = [{"type_id": tid, "type_name": name}
                   for name, tid in self.CATEGORIES]
        return {"class": classes, "list": self._list(self.HOST + "/"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list(self.HOST + "/"), "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "")
        if tid:
            url = "%s/?cat=%s&paged=%d" % (self.HOST, tid, page)
        else:
            url = "%s/?paged=%d" % (self.HOST, page)
        return {"page": page, "pagecount": page + 1, "limit": 20,
                "total": 0, "list": self._list(url), "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 20, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        import urllib.parse
        url = "%s/?s=%s" % (self.HOST, urllib.parse.quote(key))
        return {"page": 1, "pagecount": 1, "limit": 20, "total": 0,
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
        h1 = soup.select_one("h1")
        if h1:
            title = h1.get_text(strip=True)
        if not title and soup.title and soup.title.string:
            title = soup.title.string.strip().split(" – 52papa")[0]
        iframe_url = ""
        frame = soup.select_one("iframe#allmyplayer")
        if frame and frame.get("src"):
            iframe_url = frame["src"]
        if not iframe_url:
            frame = soup.select_one(".entry-content iframe")
            if frame and frame.get("src"):
                iframe_url = frame["src"]
        if not iframe_url:
            return {"list": [], "parse": 0, "jx": 0}
        if iframe_url.startswith("//"):
            iframe_url = "https:" + iframe_url
        return {"list": [{
            "vod_id": url,
            "vod_name": title,
            "vod_play_from": "酷愛成人網",
            "vod_play_url": "播放$%s" % iframe_url,
        }], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "").strip()
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        if url.endswith(".m3u8"):
            # 注意：此 CDN 收到 Referer: https://www.52papa.tv/ 會回 411，
            # 只帶 User-Agent 才能正常取用，故不帶 Referer
            return {"parse": 0, "playUrl": "", "url": url,
                    "header": {"User-Agent": self.HEADERS["User-Agent"]}}
        try:
            html = self.session.get(url, timeout=15).text
        except requests.RequestException:
            return {"parse": 0, "playUrl": "", "url": ""}
        match = re.search(r'(https?://[^\s"\'<>\\]+\.m3u8[^\s"\'<>\\]*)', html)
        if not match:
            return {"parse": 0, "playUrl": "", "url": ""}
        return {"parse": 0, "playUrl": "", "url": match.group(1),
                "header": {"User-Agent": self.HEADERS["User-Agent"]}}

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
            a = el.select_one(".entry-title a")
            if not a or not a.get("href"):
                continue
            title = a.get_text(strip=True)
            if not title:
                continue
            img = el.select_one(".entry-thumbnail img")
            pic = ""
            if img:
                pic = img.get("src") or img.get("data-src") or ""
            remarks = []
            date = el.select_one(".entry-date")
            if date:
                remarks.append(date.get_text(strip=True))
            cat = el.select_one(".entry-category a")
            if cat:
                remarks.append(cat.get_text(strip=True))
            items.append({
                "vod_id": self._abs(a["href"]),
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": " ".join(remarks),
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
