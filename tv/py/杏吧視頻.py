# -*- coding: utf-8 -*-
"""杏吧視頻 HTML spider for TVBox / OK影視。

站方 https://zwz.xbsp8.makeup/ （會 302 到 fcs.xbsp6.fit 等
鏡像域名，連結以最終網址的 origin 解析），列表為伺服器
直出 HTML：首頁／分類／搜尋頁的影片卡片在 #posts 下的
article 裡（標題 h2、連結 a href、封面 img data-src、副標
.meta-content）。詳情頁的播放連結是 JS 裡的
const rawUrl = '...index.m3u8'，實測 GET 200。

分類網址：/vodtype/{分類id}-{頁}.html；
搜尋：/s/index.html?wd={關鍵字}。
注意：本站回應較慢，請求逾時設 30 秒並重試。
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
    SITE = "https://zwz.xbsp8.makeup"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://zwz.xbsp8.makeup/",
    }
    # 分類 id → 顯示用繁體名
    CATEGORIES = (
        ("20", "熟母少婦"),
        ("21", "網紅直播"),
        ("22", "自拍偷拍"),
        ("23", "強姦亂倫"),
        ("24", "高清國產"),
        ("25", "韓國專區"),
        ("26", "日本有碼"),
        ("27", "日本無碼"),
        ("28", "歐美情色"),
        ("29", "動漫卡通"),
        ("30", "三級倫理"),
    )

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)
        # 站方會 302 到鏡像域名，記住最後一次的 origin 供相對連結使用。
        self._origin = self.SITE

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "杏吧視頻"

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name}
                   for cid, name in self.CATEGORIES]
        return {"class": classes,
                "list": self._list_page(self.SITE + "/xbsp/"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list_page(self.SITE + "/xbsp/"),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "20").strip()
        if tid not in [c[0] for c in self.CATEGORIES]:
            tid = "20"
        url = "%s/vodtype/%s-%d.html" % (self.SITE, tid, page)
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page, "pagecount": 9999 if items else page,
                "limit": 36, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        from urllib.parse import quote
        html = self._fetch(self.SITE + "/s/index.html?wd=" + quote(key))
        items = self._parse_list(html) if html else []
        return {"page": 1, "pagecount": 1, "limit": len(items), "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = self._abs_url(str(ids[0]).strip())
        html = self._fetch(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        play_url = ""
        m = re.search(r"const rawUrl\s*=\s*'([^']+\.m3u8[^']*)'", html)
        if m:
            play_url = m.group(1)
        if not play_url:
            m = re.search(r'(https?://[^\s"\'\\]+\.m3u8[^\s"\'\\]*)', html)
            if m:
                play_url = m.group(1)
        if not play_url:
            return {"list": [], "parse": 0, "jx": 0}
        title = self._title(html)
        pic = ""
        pm = re.search(r'<meta property="og:image" content="([^"]+)"', html)
        if pm:
            pic = pm.group(1)
        vod_type = ""
        tm = re.search(r'class="text-muted"[^>]*>.*?<a[^>]*>([^<]+)</a>',
                        html, re.S)
        if tm:
            vod_type = tm.group(1).strip()
        return {"list": [{
            "vod_id": str(ids[0]),
            "vod_name": title,
            "vod_pic": pic,
            "vod_type": vod_type,
            "vod_content": title,
            "vod_remarks": "",
            "vod_play_from": "杏吧視頻",
            "vod_play_url": "播放$" + play_url,
        }], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "")
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        return {"parse": 0, "playUrl": "", "url": url,
                "header": {"User-Agent": self.HEADERS["User-Agent"],
                           "Referer": self._origin + "/"}}

    def isVideoFormat(self, url):
        u = str(url or "").lower()
        return u.endswith(".m3u8") or ".m3u8?" in u

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _list_page(self, url):
        html = self._fetch(url)
        return self._parse_list(html) if html else []

    def _fetch(self, url):
        for attempt in range(3):
            try:
                resp = self.session.get(url, timeout=30)
            except requests.RequestException:
                time.sleep(2 + attempt)
                continue
            if resp.status_code != 200:
                time.sleep(2 + attempt)
                continue
            text = resp.text or ""
            if "Attention Required" in text or "cf-challenge" in text:
                time.sleep(2 + attempt)
                continue
            # 記住最終網址的 origin（站方會 302 到鏡像域名）。
            final = resp.url or ""
            m = re.match(r'(https?://[^/]+)', final)
            if m:
                self._origin = m.group(1)
            return text
        return ""

    def _parse_list(self, html):
        items = []
        if not html:
            return items
        chunks = re.split(r'<article\b', html)
        for chunk in chunks[1:]:
            m = re.search(r'<a\s+[^>]*href="([^"]+)"', chunk)
            if not m:
                continue
            href = m.group(1)
            title = ""
            hm = re.search(r'<h2[^>]*>(.*?)</h2>', chunk, re.S)
            if hm:
                title = re.sub(r'<[^>]+>', '', hm.group(1)).strip()
            if not title:
                am = re.search(r'title="([^"]+)"', chunk)
                title = am.group(1).strip() if am else ""
            if not title or not href:
                continue
            pic = ""
            im = re.search(r'<img[^>]*(?:data-src|src)="([^"]+)"', chunk)
            if im:
                pic = im.group(1)
            remarks = ""
            rm = re.search(r'class="meta-content"[^>]*>(.*?)</', chunk, re.S)
            if rm:
                remarks = re.sub(r'\s+', ' ',
                                 re.sub(r'<[^>]+>', '', rm.group(1))).strip()
            items.append({
                "vod_id": href,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": remarks,
            })
        return items

    @staticmethod
    def _title(html):
        m = re.search(r'<title>([^<]+)</title>', html or "")
        if not m:
            return ""
        title = m.group(1).strip()
        # 標題形如「片名 new ...」，去掉站名後綴。
        return re.sub(r'\s+new.*$', '', title).strip()

    @staticmethod
    def _page(value):
        try:
            return max(1, int(value))
        except (TypeError, ValueError):
            return 1

    def _abs_url(self, path):
        if path.startswith("http"):
            return path
        base = self._origin
        return base + (path if path.startswith("/") else "/" + path)
