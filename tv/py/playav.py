# -*- coding: utf-8 -*-
"""PlayAV for TVBox / OK影視。

主站 https://playav.tv。舊規則已失效：本站已改版成文尼模版
（AppleCMS 系），舊 /category/... 路徑回 404、/label/new/ 是空頁。
現行版型：首頁卡片 div.thumbnail.group，連結 /v/{id}/sid/1/nid/1/，
標題與圖片在 img[alt] / img[data-src]；分類 /t/{id}/{pg}/；
播放頁內 JSON 含 "url":"...index.m3u8"。
搜尋頁 /s/wd/{wd}/ 本身回 0 筆，改走站方 suggest API：
/index.php/ajax/suggest?mid=1&wd={wd}，再以 id 組播放頁連結。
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
    HOST = "https://playav.tv"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9",
        "Referer": "https://playav.tv/",
    }
    # 分類顯示名（繁體）→ /t/{id}/（括號內為站上影片數，0 部者不列）
    CATEGORIES = [
        ("國產", "20"),
        ("日本有碼", "21"),
        ("日本無碼", "22"),
        ("歐美", "23"),
        ("動漫", "24"),
        ("倫理", "25"),
        ("國產精品", "26"),
        ("國產傳媒", "27"),
        ("中文字幕", "28"),
        ("國產自拍", "29"),
        ("人妻熟女", "31"),
        ("SM重口味", "32"),
        ("國產主播", "35"),
        ("綜合三級", "39"),
        ("口爆顏射", "46"),
        ("蘿莉少女", "47"),
        ("美乳巨乳", "48"),
        ("強姦亂倫", "50"),
        ("制服誘惑", "52"),
        ("教師", "55"),
        ("絲襪美腿", "59"),
        ("韓國倫理", "67"),
        ("有碼精品", "101"),
        ("無碼精品", "102"),
        ("動漫精品", "103"),
        ("歐美精品", "104"),
        ("台灣辣妹", "107"),
        ("國產探花", "109"),
        ("野外露出", "110"),
        ("欺辱凌辱", "116"),
        ("AV解說", "117"),
        ("有碼VR", "118"),
    ]
    ITEM_SEL = "div.thumbnail.group"
    PLAY_RE = re.compile(r'"url"\s*:\s*"(https?:[^"]*?\.m3u8[^"]*)"')

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "PlayAV"

    def homeContent(self, filter):
        classes = [{"type_id": tid, "type_name": name}
                   for name, tid in self.CATEGORIES]
        return {"class": classes, "list": self._list(self.HOST),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list(self.HOST), "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "21").strip("/")
        url = "%s/t/%s/%d/" % (self.HOST, tid, page)
        return {"page": page, "pagecount": page + 1, "limit": 36,
                "total": 0, "list": self._list(url), "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 20, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        try:
            resp = self.session.get(
                self.HOST + "/index.php/ajax/suggest",
                params={"mid": 1, "wd": key}, timeout=15)
            data = resp.json()
        except (requests.RequestException, ValueError):
            return {"page": 1, "pagecount": 1, "limit": 20, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        items = []
        for raw in (data or {}).get("list") or []:
            vid = raw.get("id")
            if not vid:
                continue
            items.append({
                "vod_id": "%s/v/%s/sid/1/nid/1/" % (self.HOST, vid),
                "vod_name": raw.get("name") or "",
                "vod_pic": (raw.get("pic") or "").replace("\\/", "/"),
            })
        total = (data or {}).get("total") or len(items)
        return {"page": 1, "pagecount": 1, "limit": 20, "total": int(total),
                "list": items, "parse": 0, "jx": 0}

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
            title = soup.title.string.strip()
            title = re.split(r"在线观看|\|", title)[0].strip("《》 ")
        pic = ""
        og = soup.select_one('meta[property="og:image"]')
        if og:
            pic = og.get("content") or ""
        episodes = []
        for href in sorted(set(re.findall(
                r'href="(/v/\d+/sid/\d+/nid/\d+/)"', html))):
            episodes.append("第%s集$%s" % (
                href.split("/nid/")[1].strip("/"), self._abs(href)))
        if not episodes:
            episodes = ["播放$%s" % url]
        return {"list": [{
            "vod_id": url,
            "vod_name": title,
            "vod_pic": pic,
            "vod_play_from": "PlayAV",
            "vod_play_url": "#".join(episodes),
        }], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "").strip()
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        if url.endswith(".m3u8"):
            return {"parse": 0, "playUrl": "", "url": url,
                    "header": {"Referer": self.HOST + "/",
                               "User-Agent": self.HEADERS["User-Agent"]}}
        try:
            html = self.session.get(url, timeout=15).text
        except requests.RequestException:
            return {"parse": 0, "playUrl": "", "url": ""}
        match = self.PLAY_RE.search(html)
        if not match:
            return {"parse": 0, "playUrl": "", "url": ""}
        play_url = match.group(1).replace("\\/", "/")
        return {"parse": 0, "playUrl": "", "url": play_url,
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
            a = el.select_one("a[href^='/v/']")
            if not a or not a.get("href"):
                continue
            img = a.select_one("img")
            title = ""
            pic = ""
            if img:
                title = img.get("alt") or ""
                pic = img.get("data-src") or img.get("src") or ""
            if not title:
                title = el.get_text(" ", strip=True)
            if not title:
                continue
            if pic.endswith("lazyload.gif"):
                pic = ""
            badge = el.select_one("span.bg-red-800")
            remarks = badge.get_text(strip=True) if badge else ""
            items.append({
                "vod_id": self._abs(a["href"]),
                "vod_name": title.strip(),
                "vod_pic": pic,
                "vod_remarks": remarks,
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
