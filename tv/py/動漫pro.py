# -*- coding: utf-8 -*-
"""動漫pro HTML spider for TVBox / OK影視。

站方 https://cartoonporn.pro/ ，列表為伺服器直出 HTML：
首頁／分類／搜尋頁的影片卡片在 .list-videos 下的 .item 裡
（標題 .title、連結 a href、封面 img data-original、片長
.duration、觀看 .views）。詳情頁的播放連結是 JS 裡的
video_url（get_file 連結，302 轉到 m*videos CDN 的
remote_control.php 直連 mp4，實測跟隨轉址後 HEAD 200）。

分類網址：/zh/{分類}/?sort_by=post_date&from={頁}；
搜尋：/zh/search/{關鍵字}/（英文關鍵字才有結果，例如 3d）。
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
    SITE = "https://cartoonporn.pro"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://cartoonporn.pro/",
    }
    # 分類路徑 → 顯示用繁體名
    CATEGORIES = (
        ("latest-updates", "最新"),
        ("top-rated", "熱門"),
        ("most-popular", "流行"),
        ("categories/3d", "3D"),
        ("categories/big-tits", "大奶"),
        ("categories/teen", "青少年"),
        ("categories/anime", "日本動畫片"),
        ("categories/blowjob", "吹簫"),
        ("categories/anal", "肛門"),
    )

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "動漫pro"

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name}
                   for cid, name in self.CATEGORIES]
        return {"class": classes,
                "list": self._list_page(self.SITE + "/"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list_page(self.SITE + "/"),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "latest-updates").strip()
        if tid not in [c[0] for c in self.CATEGORIES]:
            tid = "latest-updates"
        url = "%s/zh/%s/?sort_by=post_date&from=%d" % (self.SITE, tid, page)
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page, "pagecount": 9999 if items else page,
                "limit": 24, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        from urllib.parse import quote
        html = self._fetch(self.SITE + "/zh/search/" + quote(key) + "/")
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
        m = re.search(r"video_url:\s*'([^']+)'", html)
        if m:
            play_url = m.group(1)
        if not play_url:
            m = re.search(r'video_url:\s*"([^"]+)"', html)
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
        tm = re.search(r'class="video_categories"[^>]*>(.*?)</div>', html, re.S)
        if tm:
            cats = re.findall(r'>([^<>]+)</a>', tm.group(1))
            vod_type = ",".join(c.strip() for c in cats if c.strip())
        intro = ""
        im = re.search(r'class="tab_video_info".*?class="item"[^>]*>(.*?)</',
                        html, re.S)
        if im:
            intro = re.sub(r'<[^>]+>', '', im.group(1)).strip()
        return {"list": [{
            "vod_id": str(ids[0]),
            "vod_name": title,
            "vod_pic": pic,
            "vod_type": vod_type,
            "vod_content": intro or title,
            "vod_remarks": "",
            "vod_play_from": "動漫pro",
            "vod_play_url": "播放$" + play_url,
        }], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "")
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        # get_file 連結會 302 到 CDN 直連 mp4，TVBox 會跟隨轉址。
        # 注意：CDN 會驗證詳情頁拿到的 session cookies（PHPSESSID／
        # kt_acctoken），沒有它們會回 403，所以把 session cookies
        # 一併帶在 header 裡；TVBox 在點開詳情後馬上播，cookies 是新的。
        headers = {"User-Agent": self.HEADERS["User-Agent"],
                   "Referer": self.SITE + "/"}
        try:
            cookies = self.session.cookies.get_dict()
        except Exception:
            cookies = {}
        if cookies:
            headers["Cookie"] = "; ".join("%s=%s" % (k, v)
                                          for k, v in cookies.items())
        return {"parse": 0, "playUrl": "", "url": url, "header": headers}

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
        chunks = re.split(r'class="item\s*"', html)
        for chunk in chunks[1:]:
            # 每個 .item 區塊以 </div> 結尾前都含一個影片連結。
            m = re.search(r'<a\s+[^>]*href="([^"]+/vids/[^"]+)"', chunk)
            if not m:
                continue
            href = m.group(1)
            title = ""
            tm = re.search(r'class="title"[^>]*>([^<]+)<', chunk)
            if tm:
                title = tm.group(1).strip()
            if not title:
                am = re.search(r'title="([^"]+)"', chunk)
                title = am.group(1).strip() if am else ""
            if not title:
                continue
            pic = ""
            im = re.search(r'<img[^>]*(?:data-original|src)="([^"]+)"', chunk)
            if im:
                pic = im.group(1)
            remarks = []
            dm = re.search(r'class="duration"[^>]*>([^<]+)<', chunk)
            if dm and dm.group(1).strip():
                remarks.append("⏱" + dm.group(1).strip())
            vm = re.search(r'class="views"[^>]*>([^<]+)<', chunk)
            if vm and vm.group(1).strip():
                remarks.append("👁" + vm.group(1).strip())
            items.append({
                "vod_id": href,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": " ".join(remarks),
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
