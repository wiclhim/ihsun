# -*- coding: utf-8 -*-
"""cospuri HTML spider for TVBox / OK影視。

站方 https://www.cospuri.com/ ，列表為伺服器直出 HTML：
最新頁 /samples 與樣品頁 /updates 的影片卡片是 .scene
（模特兒 .model a、連結 a href /sample?id={id}、封面
.scene-thumb 的 style background:url(...)、片長 .length）。
詳情頁的播放連結是 flowplayer 的 src：
https://cdn.cospuri.com/preview/{id}/sample.mp4（預覽片，
實測 HEAD 200）。

分類網址：/samples?page={頁}（最新）、/updates?page={頁}
（樣品）、/samples?channel=schoolgirl&page={頁}、
/samples?channel=harajuku&page={頁}、
/samples?tag=Bukkake&page={頁}（bukkake 一定要用 tag 參數，
channel=bukkake 不會過濾）。
注意：本站搜尋參數會被忽略（/samples?search= 回傳內容與
未篩選相同），searchContent 誠實回空，不拿未篩選的清單充數。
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
    SITE = "https://www.cospuri.com"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://www.cospuri.com/",
    }
    # 分類路徑（不含 page 參數）→ 顯示用繁體名
    CATEGORIES = (
        ("samples", "最新"),
        ("updates", "樣品"),
        ("samples?channel=schoolgirl", "schoolgirl"),
        ("samples?channel=harajuku", "harajuku"),
        ("samples?tag=Bukkake", "bukkake"),
    )

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "cospuri"

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name}
                   for cid, name in self.CATEGORIES]
        return {"class": classes,
                "list": self._list_page(self.SITE + "/samples?page=1"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list_page(self.SITE + "/samples?page=1"),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "samples").strip()
        if tid not in [c[0] for c in self.CATEGORIES]:
            tid = "samples"
        sep = "&" if "?" in tid else "?"
        url = "%s/%s%spage=%d" % (self.SITE, tid, sep, page)
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page, "pagecount": 9999 if items else page,
                "limit": 18, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        # 本站搜尋參數會被忽略（/samples?search= 回傳內容與未篩選相同），
        # 無法實現關鍵字搜尋，誠實回空，不拿未篩選的清單充數。
        return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                "list": [], "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = self._abs_url(str(ids[0]).strip())
        html = self._fetch(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        play_url = ""
        m = re.search(r'src:\s*"([^"]+\.mp4[^"]*)"', html)
        if m:
            play_url = m.group(1)
        if not play_url:
            m = re.search(r'(https?://[^\s"\'\\]+\.mp4[^\s"\'\\]*)', html)
            if m:
                play_url = m.group(1)
        if not play_url:
            return {"list": [], "parse": 0, "jx": 0}
        title = ""
        # 詳情頁沒有模特兒名字欄位，但有 /model/{名字} 連結，從那裡取。
        mm = re.search(r'href="/model/([^"]+)"', html)
        if mm:
            title = mm.group(1).replace("-", " ").strip()
        if not title:
            mm = re.search(r'class="model"[^>]*>.*?<a[^>]*>([^<]+)</a>',
                            html, re.S)
            if mm:
                title = mm.group(1).strip()
        if not title:
            title = self._title(html)
        pic = ""
        pm = re.search(r'background:url\((https?://[^)]+)\)', html)
        if pm:
            pic = pm.group(1)
        tags = ""
        tm = re.search(r'class="tags"[^>]*>(.*?)</div>', html, re.S)
        if tm:
            tags = ", ".join(t.strip() for t in
                             re.findall(r'>([^<>]+)</a>', tm.group(1))
                             if t.strip())
        return {"list": [{
            "vod_id": str(ids[0]),
            "vod_name": title,
            "vod_pic": pic,
            "vod_type": tags,
            "vod_content": title,
            "vod_remarks": "",
            "vod_play_from": "cospuri",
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
        return str(url or "").lower().endswith(".mp4")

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

    def _parse_list(self, html):
        items = []
        if not html:
            return items
        # 注意：卡片內還有 class="scene-thumb"、class="scene-hover"，
        # 切分必須用 '<div class="scene '（scene 後面是空格），否則會
        # 切到卡片內部的 thumb／hover div。
        chunks = re.split(r'<div class="scene ', html)
        for chunk in chunks[1:]:
            m = re.search(r'<a\s+[^>]*href="([^"]*?/sample\?id=[^"]+)"', chunk)
            if not m:
                continue
            href = m.group(1)
            title = ""
            tm = re.search(r'class="model"[^>]*>.*?<a[^>]*>([^<]+)</a>',
                           chunk, re.S)
            if tm:
                title = tm.group(1).strip()
            if not title:
                continue
            pic = ""
            pm = re.search(r'background:url\((https?://[^)]+)\)', chunk)
            if pm:
                pic = pm.group(1)
            remarks = ""
            lm = re.search(r'class="length"[^>]*>([^<]+)<', chunk)
            if lm and lm.group(1).strip():
                remarks = "⏱" + lm.group(1).strip()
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
        return m.group(1).strip().split(" - ")[0].strip()

    @staticmethod
    def _page(value):
        try:
            return max(1, int(value))
        except (TypeError, ValueError):
            return 1

    def _abs_url(self, path):
        if path.startswith("http"):
            return path
        return self.SITE + (path if path.startswith("/") else "/" + path)
