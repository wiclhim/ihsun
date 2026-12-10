# -*- coding: utf-8 -*-
"""OVOJAV for TVBox / OK影視。

主站 https://ovojav.com，KVS 版型（與 OWOAV 同系）。
列表：.thumbs__list / .item；分類
https://ovojav.com/{cateId}/?from={pg}&sort_by=post_date；
搜尋 https://ovojav.com/search/{wd}/。
詳情頁 flashvars 有 video_url（直連 mp4，實際回傳 HLS 內容，
GET 時需帶 Referer，HEAD 會回 403）。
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
    HOST = "https://ovojav.com"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9",
        "Referer": "https://ovojav.com/",
    }
    # 分類顯示名（繁體）→ 站內路徑
    CATEGORIES = [
        ("最新", "latest-updates"),
        ("最受歡迎", "top-rated"),
        ("流行", "most-popular"),
        ("主播大秀", "categories/aab42d9841403c3d08afe50d44af5c38"),
        ("國產自拍", "categories/baa523639e3de7dec0ab0af4d51cc847"),
        ("中文字幕", "categories/8eb230a33f43beed8b2a92db7422aa9f"),
        ("網紅少女", "categories/0e1e4f28f9abe87c92543e3a4d0bb363"),
        ("福利姬", "categories/b6fff71c91f360045dd44bfc64369537"),
        ("歐美AV", "categories/av2"),
        ("重口味", "categories/e3829b92008f3eed412553838090784d"),
        ("傳媒印象", "categories/80146c47f07967e1d29531f9d5866eca"),
        ("91探花", "categories/e0dba03a3143b28c3a6a91dd6700f282"),
        ("網爆吃瓜", "categories/c0ff9b33188425aaf8d4fc44dcb45b47"),
        ("日韓視頻", "categories/9908c55ec96d9b1bca19dbd2fad72d55"),
        ("三級倫理", "categories/be6f919781d94cb0c3f0e163442faca9"),
    ]
    ITEM_SEL = ".thumbs__list .item"

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "OVOJAV"

    def homeContent(self, filter):
        classes = [{"type_id": path, "type_name": name}
                   for name, path in self.CATEGORIES]
        return {"class": classes, "list": self._list(self.HOST),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list(self.HOST), "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "latest-updates").strip("/")
        url = "%s/%s/?from=%d&sort_by=post_date" % (self.HOST, tid, page)
        return {"page": page, "pagecount": page + 1, "limit": 24,
                "total": 0, "list": self._list(url), "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 24, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        url = "%s/search/%s/" % (self.HOST, urllib.parse.quote(key))
        return {"page": 1, "pagecount": 1, "limit": 24, "total": 0,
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
        match = re.search(r"video_title:\s*'([^']+)'", html)
        if match:
            title = match.group(1)
        if not title and soup.title and soup.title.string:
            title = soup.title.string.strip().split(" 在線")[0]
        play_url = ""
        match = re.search(r"video_url:\s*'(https?://[^']+\.mp4[^']*)'", html)
        if match:
            play_url = match.group(1)
        tags = re.search(r"video_tags:\s*'([^']*)'", html)
        pic = ""
        og = soup.select_one('meta[property="og:image"]')
        if og:
            pic = og.get("content") or ""
        if not play_url:
            return {"list": [], "parse": 0, "jx": 0}
        return {"list": [{
            "vod_id": url,
            "vod_name": title,
            "vod_pic": pic,
            "vod_content": tags.group(1) if tags else "",
            "vod_play_from": "OVOJAV",
            "vod_play_url": "播放$%s" % play_url,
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
            title = a.get("title") or ""
            if not title:
                t = el.select_one(".thumb-spot__title")
                title = t.get_text(strip=True) if t else a.get_text(" ", strip=True)
            if not title:
                continue
            img = el.select_one("img")
            pic = ""
            if img:
                pic = img.get("src") or img.get("data-src") or ""
            remarks = el.select_one(".thumb-spot__data")
            items.append({
                "vod_id": self._abs(a["href"]),
                "vod_name": title.strip(),
                "vod_pic": pic,
                "vod_remarks": remarks.get_text(" ", strip=True) if remarks else "",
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
