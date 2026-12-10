# -*- coding: utf-8 -*-
"""KRX18 for TVBox / OK影視。

主站 https://krx18.com，WordPress DooPlay 版型。
列表：.module / article，標題 .data h3；
分類 https://krx18.com/{cateId}/page/{pg}/；搜尋 https://krx18.com/?s={wd}。
詳情播放器是 DooPlay AJAX 動態載入，靜態頁面沒有影片連結：
詳情頁 .dooplay_player_option（data-post / data-nume / data-type）是
伺服器選項；playerContent 以 POST /wp-admin/admin-ajax.php
（action=doo_player_ajax）取得 embed_url，再以 parse=1 交給 TVBox
解析器開啟該 JWPlayer 頁面。
限制：embed 頁的最終 m3u8 由站方混淆 JS 向 api-play-9str 動態取得，
靜態抓取無法直接證實最終 m3u8；本檔只驗證到 embed 頁回 200 且含
JWPlayer 設定，TVBox 上實際能否播出仍需實機確認。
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
    HOST = "https://krx18.com"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/124.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9",
        "Referer": "https://krx18.com/",
    }
    # 分類顯示名（繁體）→ 站內路徑
    CATEGORIES = [
        ("全部", "movies"),
        ("英文字幕", "genre/eng-sub"),
        ("韓國", "genre/korea"),
        ("澳大利亞", "genre/australia"),
        ("比利時", "genre/belgium"),
        ("加拿大", "genre/canada"),
        ("中國", "genre/china"),
        ("丹麥", "genre/denmark"),
        ("法國", "genre/france"),
        ("德國", "genre/germany"),
        ("印度尼西亞", "genre/indonesia"),
        ("印度", "genre/india"),
        ("意大利", "genre/italy"),
        ("日本", "genre/japan"),
        ("荷蘭", "genre/netherlands"),
        ("菲律賓", "genre/philippines"),
        ("波蘭", "genre/poland"),
        ("俄羅斯", "genre/russia"),
        ("新加坡", "genre/singapore"),
        ("西班牙", "genre/spain"),
        ("瑞士", "genre/switzerland"),
        ("臺灣", "genre/taiwan"),
        ("泰國", "genre/thailand"),
        ("英國", "genre/uk"),
        ("美國", "genre/usa"),
    ]
    ITEM_SEL = ".module article"

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "KRX18"

    def homeContent(self, filter):
        classes = [{"type_id": path, "type_name": name}
                   for name, path in self.CATEGORIES]
        return {"class": classes, "list": self._list(self.HOST),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list(self.HOST), "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "movies").strip("/")
        url = "%s/%s/page/%d/" % (self.HOST, tid, page)
        return {"page": page, "pagecount": page + 1, "limit": 38,
                "total": 0, "list": self._list(url), "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 38, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        import urllib.parse
        url = "%s/?s=%s" % (self.HOST, urllib.parse.quote(key))
        return {"page": 1, "pagecount": 1, "limit": 38, "total": 0,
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
            title = soup.title.string.strip().split(" | ")[0]
        options = []
        for opt in soup.select(".dooplay_player_option"):
            post = opt.get("data-post") or ""
            nume = opt.get("data-nume") or ""
            ptype = opt.get("data-type") or "movie"
            if not post or not nume:
                continue
            label = opt.select_one(".title")
            name = label.get_text(strip=True) if label else "Server %s" % nume
            options.append("%s$krx18://%s/%s/%s" % (name, post, nume, ptype))
        if not options:
            return {"list": [], "parse": 0, "jx": 0}
        return {"list": [{
            "vod_id": url,
            "vod_name": title,
            "vod_play_from": "KRX18",
            "vod_play_url": "#".join(options),
        }], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "").strip()
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        if url.startswith("http"):
            # 已是 embed 頁或直連，交給解析器處理
            return {"parse": 1, "playUrl": "", "url": url}
        match = re.match(r"krx18://(\d+)/(\d+)/(\w+)", url)
        if not match:
            return {"parse": 0, "playUrl": "", "url": ""}
        post, nume, ptype = match.groups()
        try:
            resp = self.session.post(
                self.HOST + "/wp-admin/admin-ajax.php",
                data={"action": "doo_player_ajax", "post": post,
                      "nume": nume, "type": ptype},
                timeout=15)
            data = resp.json()
        except (requests.RequestException, ValueError):
            return {"parse": 0, "playUrl": "", "url": ""}
        embed_url = (data or {}).get("embed_url") or ""
        if not embed_url:
            return {"parse": 0, "playUrl": "", "url": ""}
        # embed 頁為 JWPlayer 頁，最終 m3u8 由站方混淆 JS 動態取得，
        # 交給 TVBox 解析器開啟播放
        return {"parse": 1, "playUrl": "", "url": embed_url}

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
            h3 = el.select_one(".data h3")
            title = h3.get_text(strip=True) if h3 else ""
            if not title:
                title = a.get("title") or a.get_text(" ", strip=True)
            if not title:
                continue
            img = el.select_one("img")
            pic = ""
            if img:
                pic = img.get("data-src") or img.get("src") or ""
            remarks = el.select_one(".data span")
            items.append({
                "vod_id": self._abs(a["href"]),
                "vod_name": title.strip(),
                "vod_pic": pic,
                "vod_remarks": remarks.get_text(strip=True) if remarks else "",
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
