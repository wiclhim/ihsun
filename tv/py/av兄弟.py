# -*- coding: utf-8 -*-
"""AV兄弟 for TVBox / OK影視。

主站 https://avbro.xyz，AppleCMS（文尼模版）版型。
列表：.hl-vod-list / .hl-list-item；詳情頁本身就是播放頁
/vodplay/{id}-1-1/，頁內 JSON 含 "url":"...index.m3u8"。
搜尋走站方 suggest API：/index.php/ajax/suggest?mid=1&wd={wd}。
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
    HOST = "https://avbro.xyz"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9",
        "Referer": "https://avbro.xyz/",
    }
    # 分類顯示名（繁體）→ 站內路徑
    CATEGORIES = [
        ("日本AV", "/vodshow/1"),
        ("中文字幕", "/vodshow/10"),
        ("麻豆", "/vodshow/81"),
        ("無碼", "/vodshow/12"),
        ("國產AV", "/vodshow/30"),
        ("歐美AV", "/vodshow/5"),
        ("卡通", "/vodshow/20"),
        ("韓國AV", "/vodshow/62"),
        ("三級倫理", "/vodshow/67"),
        ("AI換臉", "/vodshow/34"),
    ]
    SORTS = (("time", "最新"), ("hits", "熱門"), ("up", "點贊"), ("score", "評分"))

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "AV兄弟"

    def homeContent(self, filter):
        classes = [{"type_id": path, "type_name": name}
                   for name, path in self.CATEGORIES]
        filters = {}
        sort_values = [{"n": label, "v": value} for value, label in self.SORTS]
        for cls in classes:
            filters[cls["type_id"]] = [{"key": "by", "name": "排序",
                                        "value": sort_values}]
        return {"class": classes, "filters": filters,
                "list": self._list(self.HOST), "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list(self.HOST), "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        by = "time"
        if isinstance(extend, dict):
            by = extend.get("by") or by
        tid = str(tid or "/vodshow/1")
        url = "%s%s--%s------%d---/" % (self.HOST, tid, by, page)
        return {"page": page, "pagecount": page + 1, "limit": 24,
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
                "vod_id": "%s/vodplay/%s-1-1/" % (self.HOST, vid),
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
        lines = [a.get_text(strip=True) for a in
                 soup.select(".hl-plays-from a")]
        play_from = " / ".join([t for t in lines if t]) or "AV兄弟"
        episodes = []
        for a in soup.select(".hl-plays-list li a"):
            href = a.get("href") or ""
            if not href:
                continue
            episodes.append("%s$%s" % (
                a.get_text(strip=True) or "播放",
                self._abs(href)))
        if not episodes:
            episodes = ["播放$%s" % url]
        return {"list": [{
            "vod_id": url,
            "vod_name": title,
            "vod_pic": pic,
            "vod_play_from": play_from,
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
        match = re.search(r'"url"\s*:\s*"(https?:[^"]*?\.m3u8[^"]*)"', html)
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
        for el in soup.select(".hl-list-item"):
            a = el.select_one("a")
            if not a or not a.get("href"):
                continue
            title = a.get("title") or a.get_text(" ", strip=True)
            if not title:
                continue
            pic = a.get("data-original") or ""
            if not pic:
                img = el.select_one("img")
                if img:
                    pic = img.get("data-original") or img.get("src") or ""
            remarks = el.select_one(".remarks")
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
