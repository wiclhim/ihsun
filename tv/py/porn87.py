# -*- coding: utf-8 -*-
"""Porn87 for TVBox / OK影視。

主站 https://porn87.com。
列表：.video-grid / .video-card，標題 .video-name。
分類：/main/tag?name={tag}&days_range={days}&lineup={sort}&page={pg}，
「高清日本AV」等標籤篩選務必帶 name= 參數，否則篩不到。
搜尋：/main/search?name={wd}。
詳情：/main/html?id={id}，內嵌 /main/embed?id={id}，embed 頁含直連 m3u8。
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
    HOST = "https://porn87.com"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9",
        "Referer": "https://porn87.com/",
    }
    # 分類顯示名（繁體）→ 標籤（空字串 = 最新全部）
    CATEGORIES = [
        ("最新", ""),
        ("高清日本AV", "高清日本AV"),
        ("中港臺", "中港臺"),
        ("少女女友", "少女女友"),
        ("教師", "教師"),
        ("人妻", "人妻"),
        ("做愛", "做愛"),
        ("口交", "口交"),
        ("肛交", "肛交"),
        ("足交", "足交"),
        ("中出", "中出"),
        ("多P", "多P"),
        ("偷拍", "偷拍"),
        ("白虎", "白虎"),
        ("名人明星", "名人明星"),
        ("辦公室", "OL"),
        ("制服", "制服"),
        ("強迫", "強迫"),
        ("絲襪", "絲襪"),
        ("妓女", "妓女"),
        ("素人", "素人"),
        ("潮吹", "潮吹"),
        ("自慰", "自慰"),
        ("巨乳", "巨乳"),
        ("顏射口爆", "顏射口爆"),
        ("凌辱", "凌辱"),
        ("新馬泰", "新馬泰"),
        ("日韓", "日韓"),
        ("歐美", "歐美"),
        ("女優無碼片流出", "女優無碼片流出"),
        ("近親相姦", "近親相姦"),
        ("明星AI合成影片", "明星AI合成影片"),
        ("無碼JAV", "無碼JAV"),
        ("戶外室外", "戶外室外"),
        ("姐姐", "姐姐"),
        ("美尻", "美尻"),
        ("美腿", "美腿"),
        ("乳交", "乳交"),
        ("蕩婦", "蕩婦"),
        ("學生妹", "學生妹"),
        ("可愛", "可愛"),
    ]
    SORTS = (("create_time", "最新"), ("recent_views", "熱門"),
             ("view_time", "觀看次數"), ("like_time", "點贊"))
    DAYS = (("0", "全部"), ("1", "今天"), ("7", "本週"), ("31", "本月"),
            ("365", "本年"))

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "Porn87"

    def homeContent(self, filter):
        classes = [{"type_id": tag, "type_name": name}
                   for name, tag in self.CATEGORIES]
        filters = {}
        sort_values = [{"n": label, "v": value} for value, label in self.SORTS]
        day_values = [{"n": label, "v": value} for value, label in self.DAYS]
        for cls in classes:
            filters[cls["type_id"]] = [
                {"key": "by", "name": "排序", "value": sort_values},
                {"key": "year", "name": "日期", "value": day_values},
            ]
        return {"class": classes, "filters": filters,
                "list": self._list(self.HOST), "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list(self.HOST), "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        by = "create_time"
        days = "0"
        if isinstance(extend, dict):
            by = extend.get("by") or by
            days = extend.get("year") or days
        tag = str(tid or "")
        params = {"days_range": days, "lineup": by, "page": page}
        if tag:
            params["name"] = tag
        url = self.HOST + "/main/tag?" + urllib.parse.urlencode(params)
        return {"page": page, "pagecount": page + 1, "limit": 18,
                "total": 0, "list": self._list(url), "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 18, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        url = self.HOST + "/main/search?name=" + urllib.parse.quote(key)
        return {"page": 1, "pagecount": 1, "limit": 18, "total": 0,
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
        if soup.title and soup.title.string:
            title = soup.title.string.strip().split(" - Porn87")[0]
        vid = ""
        match = re.search(r"[?&]id=(\d+)", url)
        if match:
            vid = match.group(1)
        embed = ""
        iframe = soup.select_one('iframe[src*="/main/embed"]')
        if iframe and iframe.get("src"):
            embed = self._abs(iframe["src"])
        elif vid:
            embed = "%s/main/embed?id=%s" % (self.HOST, vid)
        if not embed:
            return {"list": [], "parse": 0, "jx": 0}
        return {"list": [{
            "vod_id": url,
            "vod_name": title,
            "vod_play_from": "Porn87",
            "vod_play_url": "播放$%s" % embed,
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
        match = re.search(r'(https?://[^\s"\'<>\\]+\.m3u8[^\s"\'<>\\]*)', html)
        if not match:
            return {"parse": 0, "playUrl": "", "url": ""}
        return {"parse": 0, "playUrl": "", "url": match.group(1),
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
        for el in soup.select(".video-grid .video-card"):
            a = el.select_one("a")
            if not a or not a.get("href"):
                continue
            name = el.select_one(".video-name")
            title = name.get_text(strip=True) if name else ""
            if not title:
                title = a.get("title") or a.get_text(" ", strip=True)
            if not title:
                continue
            img = el.select_one("img")
            pic = ""
            if img:
                pic = img.get("src") or img.get("data-src") or ""
            remarks = []
            for sel in (".video_time", ".video-meta"):
                node = el.select_one(sel)
                if node:
                    remarks.append(node.get_text(strip=True))
            items.append({
                "vod_id": self._abs(a["href"]),
                "vod_name": title.strip(),
                "vod_pic": pic,
                "vod_remarks": " ".join(remarks),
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
