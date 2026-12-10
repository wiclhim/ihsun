# -*- coding: utf-8 -*-
"""ggjav：詳情頁混淆 JS 裡的 var l 是 base64 編碼的播放源 JSON。

解碼方式：base64 解開後每個位元組減 0x58，得到 JSON，取 links["ggjav"][0]
的 embed 連結，其 u 參數再 base64 解開即直連 mp4，串上 /index.m3u8 就是
可播的 HLS 連結（實測 HEAD 200）。

來源：tv/XYQHiker/ggjav.json 改寫。
"""
import base64
import json
import re
import urllib.parse

import requests
from lxml import etree

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    HOST = "https://ggjav.com"
    UA = ("Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36")
    HEADERS = {"User-Agent": UA, "Accept-Language": "zh-TW,zh;q=0.9",
               "Referer": HOST + "/"}
    CATEGORIES = [
        ("有碼AV", "censored"), ("無碼AV", "uncensored"),
        ("素人AV", "amateur"), ("中文字幕", "chinese"),
        ("歐美", "europe"), ("動漫", "cartoon"),
    ]
    SORTS = [("order=recommended", "推薦"), ("order=pub_date", "發佈時間"),
             ("order=views", "觀看次數"), ("order=likes", "點贊")]

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "ggjav"

    def isVideoFormat(self, url):
        u = str(url or "").lower()
        return u.endswith(".mp4") or ".m3u8" in u

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name}
                   for name, cid in self.CATEGORIES]
        filters = {}
        for _, cid in self.CATEGORIES:
            filters[cid] = [{"key": "by", "name": "排序",
                             "value": [{"v": v, "n": n} for v, n in self.SORTS]}]
        return {"class": classes, "filters": filters,
                "list": self._list(self.HOST), "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list(self.HOST), "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        cid = str(tid or "censored")
        by = "order=recommended"
        if isinstance(extend, dict):
            by = extend.get("by") or by
        url = self.HOST + "/main/%s?%s&page=%s" % (cid, by, pg)
        videos = self._list(url)
        return {"page": pg, "pagecount": 9999, "limit": len(videos) or 20,
                "total": 999999, "list": videos, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 20, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        videos = self._list(self.HOST + "/main/search?string=" +
                            urllib.parse.quote(key))
        return {"page": pg, "pagecount": 9999, "limit": len(videos) or 20,
                "total": 999999, "list": videos, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = str(ids[0]).strip()
        if not url.startswith("http"):
            url = self.HOST + url
        try:
            resp = self.session.get(url, timeout=20)
        except requests.RequestException:
            return {"list": [], "parse": 0, "jx": 0}
        if resp.status_code >= 400:
            return {"list": [], "parse": 0, "jx": 0}
        root = etree.HTML(resp.content)
        title = self._meta(root, "property", "og:title")
        if not title:
            title = self._clean(root.xpath("string(//title)"))
        pic = self._meta(root, "property", "og:image")
        desc = self._meta(root, "name", "description")
        play_url = ""
        stream = self._decode_stream(resp.text)
        if stream:
            play_url = "播放$%s" % stream
        vod = {"vod_id": url, "vod_name": title, "vod_pic": pic,
               "vod_content": desc, "vod_play_from": "ggjav",
               "vod_play_url": play_url}
        return {"list": [vod], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "")
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        return {"parse": 0, "playUrl": "", "url": url,
                "header": {"User-Agent": self.UA, "Referer": self.HOST + "/"}}

    def _decode_stream(self, html):
        """從 var l 解出 ggjav 直連 mp4，再串 /index.m3u8。"""
        match = re.search(r'var l\s*=\s*"([^"]+)"', html)
        if not match:
            return ""
        try:
            raw = base64.b64decode(match.group(1))
            text = bytes(b - 0x58 for b in raw).decode("utf-8", "ignore")
            links = json.loads(text)
        except (ValueError, TypeError):
            return ""
        for embed in links.get("ggjav") or []:
            parsed = urllib.parse.urlparse(embed)
            query = urllib.parse.parse_qs(parsed.query)
            b64 = (query.get("u") or [None])[0]
            if not b64:
                continue
            try:
                mp4 = base64.b64decode(b64).decode("utf-8", "ignore").strip()
            except (ValueError, TypeError):
                continue
            if mp4.startswith("http"):
                return urllib.parse.quote(mp4, safe=":/.?=&%") + "/index.m3u8"
        return ""

    def _list(self, url):
        try:
            resp = self.session.get(url, timeout=20)
        except requests.RequestException:
            return []
        if resp.status_code >= 400:
            return []
        root = etree.HTML(resp.content)
        videos = []
        for item in root.xpath("//*[contains(@class,'large-3')]"):
            title_el = item.xpath(".//*[contains(@class,'item_title')]")
            if not title_el:
                continue
            title = self._clean(title_el[0].xpath("string(.)"))
            a = item.xpath(".//a[@href]")
            href = a[0].get("href") if a else ""
            img = item.xpath(".//img[@src]/@src")
            pic = img[0] if img else ""
            if title and href:
                videos.append({"vod_id": self.HOST + href if href.startswith("/")
                               else href,
                               "vod_name": title, "vod_pic": pic,
                               "vod_remarks": ""})
        return videos

    def _meta(self, root, attr, value):
        tags = root.xpath("//meta[@%s='%s']/@content" % (attr, value))
        return tags[0].strip() if tags else ""

    @staticmethod
    def _clean(text):
        return re.sub(r"\s+", " ", text or "").strip()
