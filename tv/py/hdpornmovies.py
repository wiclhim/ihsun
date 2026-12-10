# -*- coding: utf-8 -*-
"""hdpornmovies：列表連結由 data-s/data-i/data-u/data-q 四個屬性拼成，
詳情頁第一個非預覽（不含 p320-180）的 mp4 連結即完整影片。

來源：tv/XYQHiker/hdpornmovies.json 改寫。
設定檔的連結規則寫的是簡體 [替换:/video=>video]，這裡直接用 data 屬性拼出
/video/<id>/<slug>?hl=zh，不需要那段字串替換。
搜尋走 /videos?search=<關鍵字>&hl=zh（設定檔的 /search?search= 會回 410）。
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
    HOST = "https://www.hdpornmovies.xxx"
    UA = ("Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36")
    HEADERS = {"User-Agent": UA, "Accept-Language": "zh-TW,zh;q=0.9",
               "Referer": HOST + "/"}
    # (顯示名, 分類路徑；路徑為站方原樣)
    CATEGORIES = [
        ("最新", "videos?hl=zh&s=n"), ("最熱", "videos?hl=zh&s=t"),
        ("中國妞", "categories/155/chinese?hl=zh"),
        ("爸爸", "categories/208/daddy?hl=zh"),
        ("破處", "categories/215/defloration?hl=zh"),
        ("女學生", "categories/515/schoolgirl?hl=zh"),
        ("處女", "categories/738/virgin?hl=zh"),
        ("日本妞", "categories/362/japanese?hl=zh"),
        ("隱藏攝像頭", "categories/328/hidden-cam?hl=zh"),
        ("亞洲女", "categories/35/asian?hl=zh"),
        ("青少年", "categories/587/teen?hl=zh"),
        ("嬌小", "categories/468/petite?hl=zh"),
        ("亂倫", "categories/579/taboo?hl=zh"),
        ("日本成人片", "categories/363/jav?hl=zh"),
        ("動漫", "categories/28/anime?hl=zh"),
        ("媽媽", "categories/419/mommy?hl=zh"),
        ("疼痛", "categories/458/pain?hl=zh"),
        ("噴出", "categories/564/squirting?hl=zh"),
        ("群交", "categories/313/group?hl=zh"),
        ("我愛熟女", "categories/409/milf?hl=zh"),
        ("俄羅斯大美女", "categories/509/russian?hl=zh"),
        ("動畫片", "categories/141/cartoon?hl=zh"),
        ("特寫", "categories/168/close-up?hl=zh"),
        ("被抓", "categories/146/caught?hl=zh"),
        ("軍隊", "categories/410/military?hl=zh"),
    ]

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "hdpornmovies"

    def isVideoFormat(self, url):
        return str(url or "").lower().endswith(".mp4")

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def homeContent(self, filter):
        classes = [{"type_id": path, "type_name": name}
                   for name, path in self.CATEGORIES]
        return {"class": classes, "filters": {},
                "list": self._list(self.HOST + "/videos?hl=zh&s=n"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list(self.HOST + "/videos?hl=zh&s=n"),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        path = str(tid or "videos?hl=zh&s=n")
        url = self.HOST + "/" + path + "&p=%s" % pg
        videos = self._list(url)
        return {"page": pg, "pagecount": 9999, "limit": len(videos) or 20,
                "total": 999999, "list": videos, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 20, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        videos = self._list(self.HOST + "/videos?search=" +
                            urllib.parse.quote(key) + "&hl=zh")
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
        pic = root.xpath("//meta[@property='og:image']/@content")
        desc = self._meta(root, "name", "description")
        mp4 = ""
        for cand in re.findall(r'"(https?://[^"]+\.mp4[^"]*)"', resp.text):
            if "p320-180" in cand:
                continue
            mp4 = cand
            break
        play_url = "播放$%s" % mp4 if mp4 else ""
        vod = {"vod_id": url, "vod_name": title,
               "vod_pic": pic[0] if pic else "",
               "vod_content": desc, "vod_play_from": "hdpornmovies",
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
        for th in root.xpath("//*[contains(concat(' ', normalize-space(@class), ' '), ' th ')]"):
            a = th.xpath(".//a[contains(@class,'ada')]")
            if not a:
                continue
            href = self._detail_href(a[0])
            if not href:
                continue
            title = (a[0].get("title") or "").strip()
            if not title:
                title = self._clean("".join(th.xpath(".//p//text()")))
            pic = ""
            img = th.xpath(".//img[@data-imgs]/@data-imgs | "
                           ".//img[@data-src]/@data-src")
            if img:
                pic = img[0].split(",")[0].strip()
                if pic.startswith("//"):
                    pic = "https:" + pic
            remarks = self._clean("".join(
                th.xpath(".//*[contains(@class,'th-info')]//text()")))
            if title:
                videos.append({"vod_id": self.HOST + href,
                               "vod_name": title, "vod_pic": pic,
                               "vod_remarks": remarks})
        return videos

    @staticmethod
    def _detail_href(a):
        s = a.get("data-s") or ""
        i = a.get("data-i") or ""
        u = a.get("data-u") or ""
        q = a.get("data-q") or ""
        if not (s and i and u):
            href = a.get("href") or ""
            return href
        return "%s%s%s%s" % (s, i, u, q)

    def _meta(self, root, attr, value):
        tags = root.xpath("//meta[@%s='%s']/@content" % (attr, value))
        return tags[0].strip() if tags else ""

    @staticmethod
    def _clean(text):
        return re.sub(r"\s+", " ", text or "").strip()
