# -*- coding: utf-8 -*-
"""asianssex：詳情頁 <video id="thisPlayer"><source src="...mp4"> 即直連播放。

來源：tv/XYQHiker/asianssex.json 改寫。
列表只取 /video/ 連結（首頁 .item-col 也混有頻道磚，須過濾）。
頻道路徑中的簡體名稱（如 channels/1/情人情婦/）是站方網址原樣，保持不變。
"""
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
    HOST = "https://asianssex.com"
    UA = ("Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36")
    HEADERS = {"User-Agent": UA, "Accept-Language": "zh-TW,zh;q=0.9",
               "Referer": HOST + "/"}
    # (顯示名, 路徑)
    CHANNELS = [
        ("情人情婦", "channels/1/情人情婦/"), ("非洲色情", "channels/13/非洲色情/"),
        ("免費色情", "channels/24/免費色情/"), ("美女視頻", "channels/25/美女視頻/"),
        ("偷拍自拍", "channels/7/偷拍自拍/"), ("中國A片", "channels/22/中國a片/"),
        ("華人色情", "channels/8/華人色情/"), ("夫妻視頻", "channels/2/夫妻視頻/"),
        ("歐美A片", "channels/12/歐美a片/"), ("淫亂群P", "channels/3/淫亂群p/"),
        ("香港成人", "channels/19/香港成人/"), ("日本", "channels/9/日本/"),
        ("韓國", "channels/10/韓國/"), ("馬來西亞", "channels/23/馬來西亞/"),
        ("熟女人妻", "channels/26/熟女人妻/"), ("約炮一夜情", "channels/4/約炮一夜情/"),
        ("私拍視頻", "channels/21/私拍視頻/"), ("援交色情", "channels/5/援交色情/"),
        ("新加坡影片", "channels/20/新加坡影片/"), ("換妻A片", "channels/6/換妻a片/"),
        ("臺灣影片", "channels/18/台灣影片/"), ("泰國", "channels/11/泰國/"),
    ]
    SORTS = [("", "最新"), ("rating/", "最高評價"),
             ("views/", "最多播放"), ("longest/", "最長")]

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "asianssex"

    def isVideoFormat(self, url):
        return str(url or "").lower().endswith(".mp4")

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def homeContent(self, filter):
        classes = [{"type_id": "videos/", "type_name": "最新"}]
        classes += [{"type_id": path, "type_name": name}
                    for name, path in self.CHANNELS]
        filters = {}
        for cls in classes:
            filters[cls["type_id"]] = [{"key": "by", "name": "排序",
                                        "value": [{"v": v, "n": n}
                                                  for v, n in self.SORTS]}]
        return {"class": classes, "filters": filters,
                "list": self._list(self.HOST), "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list(self.HOST), "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        base = str(tid or "videos/")
        by = ""
        if isinstance(extend, dict):
            by = extend.get("by") or ""
        url = self.HOST + "/" + base + by + "page%s.html" % pg
        videos = self._list(url)
        return {"page": pg, "pagecount": 9999, "limit": len(videos) or 20,
                "total": 999999, "list": videos, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 20, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        videos = self._list(self.HOST + "/search/" +
                            urllib.parse.quote(key) + "/")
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
        title = self._clean(root.xpath("string(//title)"))
        title = title.split("-亞洲成人網")[0].strip() or title
        desc = self._meta(root, "name", "description")
        src = root.xpath("//video[@id='thisPlayer']/source[@src]/@src")
        if not src:
            src = root.xpath("//video//source[@src]/@src")
        play_url = "播放$%s" % src[0] if src else ""
        pic = root.xpath("//meta[@property='og:image']/@content")
        vod = {"vod_id": url, "vod_name": title,
               "vod_pic": pic[0] if pic else "",
               "vod_content": desc, "vod_play_from": "asianssex",
               "vod_play_url": play_url}
        return {"list": [vod], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "")
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        return {"parse": 0, "playUrl": "", "url": url,
                "header": {"User-Agent": self.UA, "Referer": self.HOST + "/"}}

    def _list(self, url):
        try:
            resp = self.session.get(url, timeout=20)
        except requests.RequestException:
            return []
        if resp.status_code >= 400:
            return []
        root = etree.HTML(resp.content)
        videos = []
        for item in root.xpath("//*[contains(@class,'item-col')]"):
            a = item.xpath(".//a[contains(@href,'/video/')]")
            if not a:
                continue
            href = a[0].get("href") or ""
            title = self._clean("".join(
                item.xpath(".//*[contains(@class,'title')]//text()")))
            if not title:
                title = (a[0].get("title") or "").strip()
            img = item.xpath(".//img[@src]/@src | .//img[@data-src]/@data-src")
            pic = img[0] if img else ""
            time = self._clean("".join(
                item.xpath(".//*[contains(@class,'time')]//text()")))
            if title and href:
                videos.append({"vod_id": href, "vod_name": title,
                               "vod_pic": pic, "vod_remarks": time})
        return videos

    def _meta(self, root, attr, value):
        tags = root.xpath("//meta[@%s='%s']/@content" % (attr, value))
        return tags[0].strip() if tags else ""

    @staticmethod
    def _clean(text):
        return re.sub(r"\s+", " ", text or "").strip()
