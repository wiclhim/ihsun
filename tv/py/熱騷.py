# -*- coding: utf-8 -*-
"""熱騷（91热爆模板）for TVBox / OK影視。

主站 https://www.rs2022.com，「91热爆」模板（與 Soporn 同系）。
列表：main.rb-main / a.rb-card（卡片本身就是 <a>），分類
.rb-grid--auto / a.rb-card；分類 https://www.rs2022.com/{cateId}/{pg}/；
搜尋 https://www.rs2022.com/search/{wd}/。
播放：詳情頁 figure.qb-video 的 data-play 是播放 token，
站方公開 API /public/play-url?ref={token}&domain={host} 回傳 m3u8。
注意：首頁間歇性 404（約每 3 次 1 次），列表請求會自動重試 3 次。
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
    HOST = "https://www.rs2022.com"
    DOMAIN = "www.rs2022.com"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9",
        "Referer": "https://www.rs2022.com/",
    }
    # 分類顯示名（繁體）→ 站內路徑
    CATEGORIES = [
        ("最新", "latest-updates"),
        ("熱門", "most-popular"),
        ("精品收費", "private"),
        ("視頻分類", "categories"),
        ("視頻合集", "channels"),
    ]
    CARD_SEL = "a.rb-card"

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "熱騷"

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
        tid = "/".join(urllib.parse.quote(seg, safe="")
                       for seg in tid.split("/"))
        url = "%s/%s/%d/" % (self.HOST, tid, page)
        return {"page": page, "pagecount": page + 1, "limit": 30,
                "total": 0, "list": self._list(url), "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 30, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        url = "%s/search/%s/" % (self.HOST, urllib.parse.quote(key))
        return {"page": 1, "pagecount": 1, "limit": 30, "total": 0,
                "list": self._list(url), "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = str(ids[0]).strip()
        if not url.startswith("http"):
            url = self.HOST + url
        play_url = self._resolve_play(url)
        if not play_url:
            return {"list": [], "parse": 0, "jx": 0}
        title = ""
        try:
            resp = self.session.get(url, timeout=15)
            soup = BeautifulSoup(resp.text, "html.parser")
            if soup.title and soup.title.string:
                title = soup.title.string.strip().split(" - 91")[0]
        except requests.RequestException:
            pass
        return {"list": [{
            "vod_id": url,
            "vod_name": title,
            "vod_play_from": "熱騷",
            "vod_play_url": "播放$%s" % play_url,
        }], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "").strip()
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        if url.endswith(".m3u8"):
            return {"parse": 0, "playUrl": "", "url": url,
                    "header": {"Referer": self.HOST + "/",
                               "User-Agent": self.HEADERS["User-Agent"]}}
        play_url = self._resolve_play(url)
        return {"parse": 0, "playUrl": "", "url": play_url or "",
                "header": {"Referer": self.HOST + "/",
                           "User-Agent": self.HEADERS["User-Agent"]}}

    def isVideoFormat(self, url):
        return str(url or "").lower().split("?")[0].endswith((".m3u8", ".mp4"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _resolve_play(self, video_url):
        """影片頁 URL → m3u8：抓 data-play token，打站方公開 play-url API。"""
        try:
            html = self.session.get(video_url, timeout=15).text
        except requests.RequestException:
            return ""
        match = re.search(r'data-play="(\d+)"', html)
        if not match:
            return ""
        try:
            resp = self.session.get(
                self.HOST + "/public/play-url",
                params={"ref": match.group(1), "domain": self.DOMAIN},
                timeout=15)
            data = resp.json()
        except (requests.RequestException, ValueError):
            return ""
        if isinstance(data, dict):
            inner = data.get("data") or {}
            return inner.get("play_url") or ""
        return ""

    def _list(self, url):
        # 首頁間歇性 404，重試 3 次
        resp = None
        for _ in range(3):
            try:
                resp = self.session.get(url, timeout=15)
            except requests.RequestException:
                return []
            if resp.status_code == 200:
                break
        if resp is None or resp.status_code != 200:
            return []
        soup = BeautifulSoup(resp.text, "html.parser")
        items = []
        for el in soup.select(self.CARD_SEL):
            href = el.get("href") or ""
            if not href:
                continue
            title = el.select_one(".rb-card-title")
            name = title.get_text(strip=True) if title else ""
            if not name:
                name = el.get("title") or el.get_text(" ", strip=True)
            if not name:
                continue
            img = el.select_one("img")
            pic = ""
            if img:
                pic = img.get("src") or img.get("data-src") or ""
            remarks = el.select_one(".rb-card-meta")
            items.append({
                "vod_id": self._abs(href),
                "vod_name": name.strip(),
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
