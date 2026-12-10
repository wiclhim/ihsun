# -*- coding: utf-8 -*-
"""鯊魚av HTML spider for TVBox / OK影視。

站方 https://shayuav.xyz/ ，列表為伺服器直出 HTML：
首頁影片在 .posts-row 下的 <posts class="posts-item"> 裡，
分類頁影片在 .posts-mini 裡（標題取 img alt、連結 a href
/vod/play/id/{id}/sid/1/nid/1/、封面 img data-src）。
播放頁內直接含有 m3u8 連結，實測 HEAD 200。

分類網址：/vod/show/class/{分類名}/id/{分類編號}/page/{頁}/
（高清JAV 編號 2，其餘分類編號 1；第 1 頁可省略 page 段）；
搜尋：/index.php/ajax/suggest?mid=1&wd={關鍵字}（JSON，
回傳的 id 對應 /vod/play/id/{id}/sid/1/nid/1/）。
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
    SITE = "https://shayuav.xyz"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://shayuav.xyz/",
    }
    # （站內分類名（簡體，照網址原樣）、分類編號）→ 顯示用繁體名。
    # 分類名必須用簡體，站方網址只認簡體。
    CATEGORIES = (
        (("高清JAV", "2"), "高清JAV"),
        (("精品推荐", "1"), "精品推薦"),
        (("国产情色", "1"), "國產情色"),
        (("网红主播", "1"), "網紅主播"),
        (("国模私拍", "1"), "國模私拍"),
        (("中文字幕", "1"), "中文字幕"),
        (("日本无码", "1"), "日本無碼"),
        (("日本有码", "1"), "日本有碼"),
        (("长腿丝袜", "1"), "長腿絲襪"),
        (("邻家人妻", "1"), "鄰家人妻"),
        (("欧美情色", "1"), "歐美情色"),
        (("成人动漫", "1"), "成人動漫"),
        (("韩国伦理", "1"), "韓國倫理"),
        (("香港伦理", "1"), "香港倫理"),
    )

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "鯊魚av"

    def homeContent(self, filter):
        classes = [{"type_id": "%s|%s" % (name, cid),
                    "type_name": label}
                   for (name, cid), label in self.CATEGORIES]
        return {"class": classes,
                "list": self._home_list(),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._home_list(), "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        name, cid = self._split_tid(tid)
        from urllib.parse import quote
        base = "%s/vod/show/class/%s/id/%s/" % (self.SITE, quote(name), cid)
        url = base + ("page/%d/" % page if page > 1 else "")
        html = self._fetch(url)
        items = self._parse_mini(html) if html else []
        return {"page": page, "pagecount": 9999 if items else page,
                "limit": 20, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        from urllib.parse import quote
        url = self.SITE + "/index.php/ajax/suggest?mid=1&wd=" + quote(key)
        items = []
        try:
            resp = self.session.get(url, timeout=20)
            data = resp.json()
        except (requests.RequestException, ValueError):
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        for raw in data.get("list") or []:
            vid = raw.get("id")
            name = (raw.get("name") or "").strip()
            if not vid or not name:
                continue
            items.append({
                "vod_id": "/vod/play/id/%s/sid/1/nid/1/" % vid,
                "vod_name": name,
                "vod_pic": raw.get("pic") or "",
                "vod_remarks": "",
            })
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
        return {"list": [{
            "vod_id": str(ids[0]),
            "vod_name": title,
            "vod_pic": pic,
            "vod_content": title,
            "vod_remarks": "",
            "vod_play_from": "鯊魚av",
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
        return u.endswith(".m3u8") or ".m3u8?" in u

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _home_list(self):
        html = self._fetch(self.SITE + "/")
        return self._parse_posts(html) if html else []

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

    def _parse_posts(self, html):
        """首頁 <posts class="posts-item"> 卡片。"""
        items = []
        if not html:
            return items
        chunks = re.split(r'<posts\s', html)
        for chunk in chunks[1:]:
            item = self._parse_card(chunk)
            if item:
                items.append(item)
        return items

    def _parse_mini(self, html):
        """分類頁 .posts-mini 卡片。"""
        items = []
        if not html:
            return items
        chunks = re.split(r'class="posts-mini"', html)
        for chunk in chunks[1:]:
            item = self._parse_card(chunk)
            if item:
                items.append(item)
        return items

    @staticmethod
    def _parse_card(chunk):
        m = re.search(r'<a\s+[^>]*href="([^"]*?/vod/play/[^"]+)"', chunk)
        if not m:
            return None
        href = m.group(1)
        # 封面：優先取 .item-thumbnail 裡的 img，沒有才取 chunk 裡第一張 img；
        # 圖片用 data-src（真實封面），src 多半只是 thumbnail.svg 佔位圖。
        img_html = ""
        tm = re.search(r'class="item-thumbnail".*?(<img[^>]*>)', chunk, re.S)
        if tm:
            img_html = tm.group(1)
        else:
            im = re.search(r'<img[^>]*>', chunk)
            if im:
                img_html = im.group(0)
        title = ""
        pic = ""
        if img_html:
            dm = re.search(r'data-src="([^"]+)"', img_html)
            if dm:
                pic = dm.group(1)
            else:
                sm = re.search(r'src="([^"]+)"', img_html)
                if sm:
                    pic = sm.group(1)
            am = re.search(r'alt="([^"]*)"', img_html)
            if am:
                title = am.group(1).strip()
        if not title:
            # 後備：h2 標題文字。
            hm = re.search(r'<h2[^>]*>(.*?)</h2>', chunk, re.S)
            if hm:
                title = re.sub(r'<[^>]+>', '', hm.group(1)).strip()
        # 作者頭像的 alt 是站名，不是影片標題；遇到就改用 h2。
        if title.startswith("鯊魚成人網"):
            hm = re.search(r'<h2[^>]*>(.*?)</h2>', chunk, re.S)
            if hm:
                title = re.sub(r'<[^>]+>', '', hm.group(1)).strip()
        title = title.strip()
        if not title or not href:
            return None
        return {
            "vod_id": href,
            "vod_name": title,
            "vod_pic": pic,
            "vod_remarks": "",
        }

    @staticmethod
    def _title(html):
        m = re.search(r'<title>([^<]+)</title>', html or "")
        if not m:
            return ""
        title = m.group(1).strip()
        # 標題形如「片名 - 鯊魚成人網 ...」，只取片名。
        return title.split(" - ")[0].strip()

    @staticmethod
    def _page(value):
        try:
            return max(1, int(value))
        except (TypeError, ValueError):
            return 1

    def _split_tid(self, tid):
        tid = str(tid or "").strip()
        for (name, cid), _label in self.CATEGORIES:
            if tid == "%s|%s" % (name, cid):
                return name, cid
        return "精品推荐", "1"

    def _abs_url(self, path):
        if path.startswith("http"):
            return path
        return self.SITE + (path if path.startswith("/") else "/" + path)
