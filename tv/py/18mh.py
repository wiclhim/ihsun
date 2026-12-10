# -*- coding: utf-8 -*-
"""禁漫天堂（18mh）HTML spider for TVBox / OK影視。

站方 https://32b.azucyfo.com/ 已改版（舊 xbpq 設定檔的
index-content / nav-item 規則已失效）：影片在 /mv/ 下，
列表卡片為 li.jm-vcard（標題 h3.jm-vcard__title、連結
/mv/detail/{id}、封面 img data-src、片長 span.jm-vcard__dur）；
分類為 /mv/all/{code}?page={pg}；搜尋為 /mv/search/{kw}，
結果列為 a.jm-rrow（標題 span.jm-rrow__title）。

詳情頁內嵌 JSON，view_url 為站內代理
/media/m3u8?url={xv.imkrq.com 的 m3u8 加密連結}&exp=&token=，
直接取 xv 連結回 403，必須用 view_url 代理連結播放；
token 有時效，每次 detailContent 重新抓取。

主站域名會更換：先用預設域名，連不上時改抓發布頁
https://gitlab.com/18mh-net/18mh-net/-/raw/main/README.md
找最新入口域名。
"""
import json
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
    SITE = "https://32b.azucyfo.com"
    PUBLISH_PAGE = ("https://gitlab.com/18mh-net/18mh-net/-/raw/main/"
                    "README.md?ref_type=heads")
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
    }
    # 分類 code（網址路徑）→ 顯示用繁體名
    CATEGORIES = (
        ("all", "全部視頻"),
        ("aidj", "AI短劇"),
        ("gcsp", "國產視頻"),
        ("rbav", "日本AV"),
        ("hdm", "H動漫"),
        ("tp", "偷拍攝像"),
        ("cyll", "次元蘿莉"),
        ("gccm", "國產傳媒"),
        ("zbfl", "主播福利"),
        ("cgbl", "吃瓜爆料"),
        ("wmlc", "無碼流出"),
        ("gqav", "高清AV"),
        ("trrb", "同人熱播"),
        ("3ddm", "3D動漫"),
    )
    PAGE_SIZE = 20

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)
        self._base = None

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "禁漫天堂"

    def homeContent(self, filter):
        base = self._resolve_base()
        classes = [{"type_id": cid, "type_name": name}
                   for cid, name in self.CATEGORIES]
        return {"class": classes,
                "list": self._parse_vcards(self._fetch(base + "/")),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        base = self._resolve_base()
        return {"list": self._parse_vcards(
            self._fetch(base + "/mv/all")),
            "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        base = self._resolve_base()
        page = self._page(pg)
        tid = str(tid or "all").strip()
        codes = [c for c, _ in self.CATEGORIES]
        if tid not in codes:
            tid = "all"
        url = "%s/mv/all/%s?page=%d" % (base, tid, page) \
            if tid != "all" else "%s/mv/all?page=%d" % (base, page)
        html = self._fetch(url)
        items = self._parse_vcards(html) if html else []
        return {"page": page, "pagecount": 9999,
                "limit": self.PAGE_SIZE, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        base = self._resolve_base()
        key = (key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        page = self._page(pg)
        url = "%s/mv/search/%s" % (base, urllib.parse.quote(key))
        if page > 1:
            url += "?page=%d" % page
        html = self._fetch(url)
        items = self._parse_search_rows(html) if html else []
        return {"page": page, "pagecount": 9999,
                "limit": len(items), "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        base = self._resolve_base()
        url = self._abs_url(base, str(ids[0]).strip())
        html = self._fetch(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        title = ""
        m = re.search(r'<h1 class="jm-crumb__title">([^<]+)</h1>', html)
        if m:
            title = m.group(1).strip()
        if not title:
            title = self._title(html)
        pic = ""
        m = re.search(
            r'<meta property="og:image" content="([^"]+)"', html)
        if m:
            pic = m.group(1)
        play_url = self._view_url(html)
        if not play_url:
            return {"list": [], "parse": 0, "jx": 0}
        return {"list": [{
            "vod_id": str(ids[0]),
            "vod_name": title,
            "vod_pic": pic,
            "vod_content": title,
            "vod_remarks": "",
            "vod_play_from": "禁漫天堂",
            "vod_play_url": "播放$" + play_url,
        }], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "")
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        return {"parse": 0, "playUrl": "", "url": url,
                "header": {"User-Agent": self.HEADERS["User-Agent"],
                           "Referer": self._resolve_base() + "/"}}

    def isVideoFormat(self, url):
        u = str(url or "").lower()
        return u.endswith(".m3u8") or ".m3u8?" in u or u.endswith(".mp4")

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    # -- 內部方法 ----------------------------------------------------
    def _resolve_base(self):
        if self._base:
            return self._base
        self._base = self.SITE
        try:
            resp = self.session.get(self.SITE + "/", timeout=15)
            if resp.status_code == 200 and "jm-vcard" in resp.text:
                return self._base
        except requests.RequestException:
            pass
        # 預設域名失效時，改抓發布頁找最新入口。
        try:
            resp = self.session.get(self.PUBLISH_PAGE, timeout=15)
            for dom in re.findall(
                    r'https?://([A-Za-z0-9.-]+\.[A-Za-z]{2,})', resp.text):
                cand = "https://" + dom
                if cand == self.SITE:
                    continue
                try:
                    r2 = self.session.get(cand + "/", timeout=12)
                    if r2.status_code == 200 and "jm-vcard" in r2.text:
                        self._base = cand
                        return self._base
                except requests.RequestException:
                    continue
        except requests.RequestException:
            pass
        return self._base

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

    def _parse_vcards(self, html):
        items = []
        if not html:
            return items
        for chunk in re.split(r'<li class="jm-vcard">', html)[1:]:
            m = re.search(r'href="(/mv/detail/\d+)"', chunk)
            if not m:
                continue
            href = m.group(1)
            title = ""
            tm = re.search(
                r'<h3 class="jm-vcard__title">.*?<a[^>]*>([^<]+)</a>',
                chunk, re.S)
            if tm:
                title = tm.group(1).strip()
            if not title:
                am = re.search(r'<img[^>]*alt="([^"]+)"', chunk)
                title = am.group(1).strip() if am else ""
            pic = ""
            im = re.search(r'<img[^>]*data-src="([^"]+)"', chunk)
            if im:
                pic = im.group(1)
            if not pic:
                im = re.search(r'<img[^>]*src="([^"]+)"', chunk)
                if im and "loading.svg" not in im.group(1):
                    pic = im.group(1)
            remarks = ""
            dm = re.search(
                r'<span class="jm-vcard__dur">([^<]+)</span>', chunk)
            if dm:
                remarks = dm.group(1).strip()
            items.append({"vod_id": href, "vod_name": title,
                          "vod_pic": pic, "vod_remarks": remarks})
        return items

    def _parse_search_rows(self, html):
        items = []
        if not html:
            return items
        for chunk in re.split(r'<a class="jm-rrow"', html)[1:]:
            m = re.search(r'href="(/mv/detail/\d+)"', chunk)
            if not m:
                continue
            href = m.group(1)
            title = ""
            tm = re.search(
                r'<span class="jm-rrow__title">([^<]+)</span>', chunk)
            if tm:
                title = tm.group(1).strip()
            pic = ""
            im = re.search(r'<img[^>]*data-src="([^"]+)"', chunk)
            if im:
                pic = im.group(1)
            items.append({"vod_id": href, "vod_name": title,
                          "vod_pic": pic, "vod_remarks": ""})
        return items

    def _view_url(self, html):
        if not html:
            return ""
        m = re.search(r'"view_url":\s*"((?:\\.|[^"\\])*)"', html)
        if not m:
            m = re.search(r'"url":\s*"((?:\\.|[^"\\])*/media/m3u8[^"\\]*)"',
                          html)
        if not m:
            return ""
        try:
            vu = json.loads('"' + m.group(1) + '"')
        except (ValueError, TypeError):
            return ""
        if vu.startswith("/"):
            return self._resolve_base() + vu
        return vu

    def _page(self, pg):
        try:
            return max(1, int(pg))
        except (TypeError, ValueError):
            return 1

    def _abs_url(self, base, path):
        if path.startswith("http"):
            return path
        return base + (path if path.startswith("/") else "/" + path)

    def _title(self, html):
        m = re.search(r'<title>([^<]+)</title>', html or "")
        if not m:
            return ""
        title = m.group(1).strip()
        return title.split("-")[0].strip() if "-" in title else title
