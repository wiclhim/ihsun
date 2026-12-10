# -*- coding: utf-8 -*-
"""camcam：camcam.cc 會 301 到 pornsub.cc（WordPress 站），列表與搜尋正常。

來源：tv/XYQHiker/camcam.json 改寫。
實測注意：站方完整影片是 VIP 會員制，詳情頁只公開預告片
（meta itemprop contentUrl 的 *-trailer-promo.mp4），因此播放連結為預告片，
完整影片需登入會員，無法在此驗證。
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
    HOST = "https://camcam.cc"
    SITE = "https://pornsub.cc"
    UA = ("Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36")
    HEADERS = {"User-Agent": UA, "Accept-Language": "zh-TW,zh;q=0.9"}
    CATEGORIES = [
        ("最新", "latest"), ("流行", "popular"),
        ("最多觀看", "most-viewed"), ("最長", "longest"), ("隨機", "random"),
    ]

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "camcam"

    def isVideoFormat(self, url):
        return str(url or "").lower().endswith(".mp4")

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name}
                   for name, cid in self.CATEGORIES]
        return {"class": classes, "filters": {},
                "list": self._list(self.HOST + "/page/1/?filter=latest"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list(self.HOST + "/page/1/?filter=latest"),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        cid = str(tid or "latest")
        url = self.HOST + "/page/%s/?filter=%s" % (pg, cid)
        videos = self._list(url)
        return {"page": pg, "pagecount": 9999, "limit": len(videos) or 20,
                "total": 999999, "list": videos, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 20, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        videos = self._list(self.HOST + "/?s=" + urllib.parse.quote(key))
        return {"page": pg, "pagecount": 9999, "limit": len(videos) or 20,
                "total": 999999, "list": videos, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = str(ids[0]).strip()
        if not url.startswith("http"):
            url = self.SITE + url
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
        m = re.search(r'itemprop="contentURL?" content="([^"]+)"', resp.text)
        trailer = m.group(1) if m else ""
        # 僅預告片可播；完整影片為 VIP 會員制
        play_url = "預告片$%s" % trailer if trailer else ""
        vod = {"vod_id": url, "vod_name": title, "vod_pic": pic,
               "vod_content": desc, "vod_play_from": "camcam",
               "vod_play_url": play_url}
        return {"list": [vod], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "")
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        return {"parse": 0, "playUrl": "", "url": url,
                "header": {"User-Agent": self.UA, "Referer": self.SITE + "/"}}

    def _list(self, url):
        try:
            resp = self.session.get(url, timeout=20)
        except requests.RequestException:
            return []
        if resp.status_code >= 400:
            return []
        root = etree.HTML(resp.content)
        videos = []
        for art in root.xpath("//*[contains(@class,'video-list-content')]//article"):
            a = art.xpath(".//a[@title][@href]")
            if not a:
                continue
            title = (a[0].get("title") or "").strip()
            href = a[0].get("href") or ""
            img = art.xpath(".//img[@src]/@src | .//img[@data-src]/@data-src")
            pic = img[0] if img else ""
            views = self._clean("".join(
                art.xpath(".//*[contains(@class,'views')]//text()")))
            if title and href:
                videos.append({"vod_id": href, "vod_name": title,
                               "vod_pic": pic, "vod_remarks": views})
        return videos

    def _meta(self, root, attr, value):
        tags = root.xpath("//meta[@%s='%s']/@content" % (attr, value))
        return tags[0].strip() if tags else ""

    @staticmethod
    def _clean(text):
        return re.sub(r"\s+", " ", text or "").strip()
