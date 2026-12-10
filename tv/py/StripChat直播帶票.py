# -*- coding: utf-8 -*-
"""StripChat 直播帶票 HTML/API spider for TVBox / OK影視。

原本的 xbpq 設定檔 tv/xbpq/stripchat直播帶票.json 是「直接播放」
寫法：列表走 zh.stripol.com 的 /api/front/models，播放連結直接
用 model 的數字 id 拼 edge-hls 的 m3u8，不經過詳情頁。

tv/py 裡現有的 stripchat.py 雖然是同站同 API，但它的
detailContent 走 /api/front/v2/models/username/{username}/cam，
在 VM 上回 418、無法取得播放資訊，故不直接改指它；這支 spider
照原本 xbpq 的直接播放寫法重寫：列表拿 id，playerContent 直接
拼 edge-hls m3u8，實測 GET 200。

列表 API：{host}/api/front/models?improveTs=false&removeShows=false
&limit=60&offset={pg}&primaryTag={cateId}&sortBy=viewersRating
&rcmGrp=A&rbCnGr=true&prxCnGr=false&nic=false
播放：https://edge-hls.sacfedge.com/hls/{id}/master/{id}_auto.m3u8
?playlistType=lowLatency
副標註：groupShowType=ticket 時標 🎫購票表演中（與原設定檔一致）。
"""
import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    HOST = "https://zh.stripol.com"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:142.0) "
                      "Gecko/20100101 Firefox/142.0",
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://zh.stripol.com/",
    }
    CATEGORIES = (
        ("girls", "女主播"),
        ("couples", "情侶"),
        ("men", "男主播"),
        ("trans", "跨性別"),
    )
    PAGE_SIZE = 60

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "StripChat直播帶票"

    def _models(self, tid, pg):
        offset = (int(pg) - 1) * self.PAGE_SIZE
        url = (self.HOST + "/api/front/models?improveTs=false&removeShows=false"
               "&limit=%d&offset=%d&primaryTag=%s&sortBy=viewersRating"
               "&rcmGrp=A&rbCnGr=true&prxCnGr=false&nic=false"
               % (self.PAGE_SIZE, offset, tid))
        r = self.session.get(url, timeout=25)
        r.raise_for_status()
        data = r.json()
        items = []
        for m in data.get("models", []):
            mid = str(m.get("id", ""))
            if not mid:
                continue
            remarks = []
            viewers = m.get("viewersCount")
            if viewers is not None:
                remarks.append("%s人在看" % viewers)
            if m.get("groupShowType") == "ticket":
                remarks.append("🎫個人購票表演中")
            elif m.get("groupShowType"):
                remarks.append("🎫%s" % m.get("groupShowType"))
            pic = ""
            ts = m.get("snapshotTimestamp")
            if ts:
                pic = ("https://img.doppiocdn.net/thumbs/%s/%s"
                       % (ts, mid))
            items.append({
                "vod_id": mid,
                "vod_name": m.get("username", ""),
                "vod_pic": pic,
                "vod_remarks": " | ".join(remarks),
            })
        total = data.get("filteredCount") or data.get("totalCount") or 0
        pagecount = (total + self.PAGE_SIZE - 1) // self.PAGE_SIZE if total else 1
        return items, pagecount

    def homeContent(self, filter):
        return {
            "class": [{"type_id": tid, "type_name": name}
                      for tid, name in self.CATEGORIES],
        }

    def homeVideoContent(self):
        items, _ = self._models("girls", 1)
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        items, pagecount = self._models(tid, pg)
        return {"list": items, "page": int(pg), "pagecount": pagecount,
                "limit": self.PAGE_SIZE, "total": 0}

    def detailContent(self, array):
        items = []
        for mid in array:
            mid = str(mid).split("|")[0].strip()
            if not mid:
                continue
            edge = ("https://edge-hls.sacfedge.com/hls/%s/master/%s_auto.m3u8"
                    "?playlistType=lowLatency" % (mid, mid))
            items.append({
                "vod_id": mid,
                "vod_name": mid,
                "vod_play_from": "StripChat",
                "vod_play_url": "直播$" + edge,
            })
        return {"list": items}

    def searchContent(self, key, quick, pg="1"):
        # 原 xbpq 設定沒有搜尋，列表 API 亦無關鍵字搜尋；誠實回空。
        return {"list": []}

    def playerContent(self, flag, id, vipFlags):
        url = id
        if url and "://" not in url:
            mid = str(url).split("|")[0].strip()
            url = ("https://edge-hls.sacfedge.com/hls/%s/master/%s_auto.m3u8"
                   "?playlistType=lowLatency" % (mid, mid))
        return {"parse": 0, "url": url, "header": self.HEADERS}
