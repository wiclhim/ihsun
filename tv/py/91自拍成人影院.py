# -*- coding: utf-8 -*-
"""91自拍成人影院 HTML spider for TVBox / OK影視。

站方 https://4399acg.com：列表卡片為 div.thumbnail，連結
/video/{id}.html、封面 img src；標題藏在
document.write(d('base64')) 裡，d() 即 atob 後 UTF-8 解碼，
py 版以 base64 解碼還原（動態抓回的站內標題是網站內容，
不做繁簡轉換）。
分類為 /list/{id}-{pg}.html；搜尋為 /search.php?content={wd}
（表單 input name 為 content，page 參數翻頁）。
詳情頁 playFilteredHLS('video', 'https://m.892539.xyz/play.php
?site_id=13&source_id=...', '...') 的 play.php 連結直接
回 m3u8 播放清單（實測 200），即為播放連結。
"""
import base64
import re
import time
import urllib.parse

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    SITE = "https://4399acg.com"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://4399acg.com/",
    }
    # 分類 id（/list/{id}-{pg}.html）→ 顯示用繁體名
    CATEGORIES = (
        ("32587842", "國產"),
        ("32597842", "有碼"),
        ("32607842", "無碼"),
        ("32617842", "歐美"),
        ("32627842", "傳媒"),
        ("32637842", "探花"),
        ("32647842", "中文"),
        ("32657842", "動漫"),
        ("32577863", "國產BT"),
        ("32587863", "日本BT"),
    )
    PAGE_SIZE = 20

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "91自拍成人影院"

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name}
                   for cid, name in self.CATEGORIES]
        return {"class": classes,
                "list": self._parse_thumbs(self._fetch(self.SITE + "/")),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._parse_thumbs(self._fetch(self.SITE + "/")),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "32587842").strip()
        codes = [c for c, _ in self.CATEGORIES]
        if tid not in codes:
            tid = "32587842"
        url = "%s/list/%s-%d.html" % (self.SITE, tid, page)
        html = self._fetch(url)
        items = self._parse_thumbs(html) if html else []
        return {"page": page, "pagecount": 9999,
                "limit": self.PAGE_SIZE, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = (key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        page = self._page(pg)
        url = "%s/search.php?content=%s" % (
            self.SITE, urllib.parse.quote(key))
        html = self._fetch(url)
        if not html:
            return {"page": page, "pagecount": 9999,
                    "limit": self.PAGE_SIZE, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        if page > 1:
            # 搜尋結果翻頁不走 &page=，而是搜尋結果專屬的 list id：
            # search.php 回傳頁面含 hidden input id，翻頁為
            # /list/{id}-{pg}.html（實測第 2 頁 20 筆與第 1 頁無重疊）。
            m = re.search(
                r'<input[^>]*name="id"[^>]*value="(\d+)"', html)
            if not m:
                m = re.search(r'/list/(\d+)-2\.html', html)
            if m:
                html2 = self._fetch("%s/list/%s-%d.html" % (
                    self.SITE, m.group(1), page))
                if html2:
                    html = html2
        items = self._parse_thumbs(html) if html else []
        return {"page": page, "pagecount": 9999,
                "limit": self.PAGE_SIZE, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = self._abs_url(str(ids[0]).strip())
        html = self._fetch(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        title = self._title(html)
        pic = ""
        m = re.search(
            r'<meta property="og:image" content="([^"]+)"', html)
        if m:
            pic = m.group(1)
        play_url = ""
        m = re.search(
            r"playFilteredHLS\('video',\s*'([^']+)'", html)
        if m:
            play_url = m.group(1)
        if not play_url:
            m = re.search(
                r'(https?://[^\s"\'\\]+play\.php[^\s"\'\\]*)', html)
            if m:
                play_url = m.group(1)
        if not play_url:
            return {"list": [], "parse": 0, "jx": 0}
        return {"list": [{
            "vod_id": str(ids[0]),
            "vod_name": title,
            "vod_pic": pic,
            "vod_content": title,
            "vod_remarks": "",
            "vod_play_from": "91自拍成人影院",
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
        return ("play.php" in u or u.endswith(".m3u8")
                or ".m3u8?" in u or u.endswith(".mp4"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    # -- 內部方法 ----------------------------------------------------
    def _fetch(self, url):
        for attempt in range(3):
            try:
                resp = self.session.get(url, timeout=20)
            except requests.RequestException:
                time.sleep(1 + attempt)
                continue
            if resp.status_code != 200:
                time.sleep(1 + attempt)
                continue
            text = resp.text or ""
            if "Attention Required" in text or "cf-challenge" in text:
                time.sleep(1 + attempt)
                continue
            return text
        return ""

    def _decode_title(self, b64):
        """站方 d()：atob 後 UTF-8 解碼。"""
        try:
            s = (b64 or "").strip()
            s += "=" * (-len(s) % 4)
            return base64.b64decode(s).decode("utf-8", "ignore").strip()
        except Exception:
            return ""

    def _parse_thumbs(self, html):
        items = []
        if not html:
            return items
        seen = set()
        for chunk in re.split(r'<div class="thumbnail', html)[1:]:
            m = re.search(r'href="(/video/\d+\.html)"', chunk)
            if not m:
                continue
            href = m.group(1)
            if href in seen:
                continue
            title = ""
            tm = re.search(r"document\.write\(d\('([^']+)'\)\)", chunk)
            if tm:
                title = self._decode_title(tm.group(1))
            if not title:
                am = re.search(r'<img[^>]*alt="([^"]+)"', chunk)
                title = am.group(1).strip() if am else ""
            if not title:
                continue
            pic = ""
            im = re.search(r'<img[^>]*src="([^"]+)"', chunk)
            if im:
                pic = im.group(1)
            seen.add(href)
            items.append({"vod_id": href, "vod_name": title,
                          "vod_pic": pic, "vod_remarks": ""})
        return items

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
        for sep in ("|", "-", "_"):
            if sep in title:
                title = title.split(sep)[0].strip()
                break
        return title
