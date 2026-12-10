# -*- coding: utf-8 -*-
"""JAVDAY（javday）public spider for TVBox / OK影視。

主站 javday.tv 在本機 VM 上回 Cloudflare 403「Just a moment...」，
同一站的鏡像 javday.app 實測可直接存取（首頁 200、121 筆；
label/new 28 筆；category/censored 第 1、2 頁各 24 筆且無重疊；
詳情頁 200，內含直連 m3u8，HEAD 回 200）。
本檔以 javday.app 為站點；若 javday.app 日後失效，可把 HOST
改回 https://javday.tv 再測。

注意：/search/?wd= 搜尋端點在本機 VM 上會被 Cloudflare 擋
（403 Just a moment，桌機／手機 UA、加 Referer 都一樣），
所以 VM 上搜尋測不到；/search/<關鍵字>/ 與 /search/tag/<關鍵字>/
回的都是未過濾的通用列表（頁面不含關鍵字、不同關鍵字結果
不一致），不能當搜尋退路，本檔不使用。在手機上 ?wd= 可能本來
就通，搜尋功能需在手機上驗證。

列表版型（與原 XYQHiker 設定檔規則一致）：
  卡片 div.col-style.lazy，連結 a.videoBox href="/videos/XXX/"，
  圖片 .videoBox-cover style background-image，標題 span.title，
  觀看／喜歡數 .views/.likes .number。
詳情頁：h1.video-title、.vod_actor、.jpnum（番號）、配信時間；
  播放連結是直連 m3u8，藏在 url: '...' 欄位與 <source> 標籤裡。
"""
import html as html_lib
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
    HOST = "https://javday.app"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Referer": HOST + "/",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
    }
    # 分類 id（沿用原設定檔的路徑）→ 顯示用繁體名
    CATEGORIES = [
        ("label/new", "最近更新"),
        ("label/hot", "人氣系列"),
        ("category/new-release", "新作上市"),
        ("category/censored", "有碼"),
        ("category/chinese-av", "國產AV"),
        ("category/uncensored-leaked", "無碼流出"),
        ("category/txvlog", "糖心VLOG"),
        ("category/luolisheus", "蘿莉社"),
        ("category/hongkongdoll", "HongKongDoll"),
        ("category/madou", "國產AV廠商"),
    ]

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend=""):
        return None

    def getName(self):
        return "JAVDAY"

    def isVideoFormat(self, url):
        u = str(url or "").lower()
        return u.endswith(".m3u8") or u.endswith(".mp4")

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def homeContent(self, filter):
        classes = [{"type_id": tid, "type_name": name}
                   for tid, name in self.CATEGORIES]
        return {"class": classes, "list": self._home_list(),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._home_list(), "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "label/new").strip().strip("/")
        html = self._get("%s/%s/page/%d/" % (self.HOST, tid, page))
        return {"page": page, "pagecount": 9999,
                "limit": 24, "total": 999999,
                "list": self._parse_list(html), "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 20, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        q = urllib.parse.quote(key)
        # 主搜尋：/search/?wd=（VM 上會被 Cloudflare 擋，重試幾次；
        # 若仍被擋就回空列表，不要用未過濾的通用列表假裝搜尋結果）
        videos = self._parse_list(
            self._get("%s/search/?wd=%s" % (self.HOST, q), retries=3))
        return {"page": 1, "pagecount": 1, "limit": len(videos) or 20,
                "total": len(videos),
                "list": videos, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = str(ids[0]).strip()
        if not url.startswith("http"):
            url = self.HOST + url if url.startswith("/") else self.HOST + "/" + url
        html = self._get(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        title = self._clean(self._first(
            r'<h1 class="video-title">(.*?)</h1>', html)) or "JAVDAY"
        pic = self._meta(html, "og:image")
        if not pic:
            pic = self._first(
                r'videoBox-cover[^>]*background-image:\s*url\(&quot;(https?://[^&"]+)',
                html)
        actor = ", ".join(re.findall(
            r'<span class="vod_actor">(.*?)</span>', html, re.S))
        actor = self._clean(re.sub(r"<[^>]+>", " ", actor))
        code = self._clean(self._first(
            r'<span class="jpnum">(.*?)</span>', html))
        date = self._clean(self._first(
            r'配信時間.*?<span>([^<]+)</span>', html, re.S))
        tags = self._clean(" ".join(re.findall(
            r'<span class="tag"><a[^>]*>([^<]+)</a>', html)))
        play_url = self._first(
            r"url:\s*'(https?://[^']+\.m3u8[^']*)'", html)
        if not play_url:
            play_url = self._first(
                r"https?://[^\s\"'<>]+\.m3u8", html)
        if not play_url:
            return {"list": [], "parse": 0, "jx": 0}
        vod = {
            "vod_id": url,
            "vod_name": title,
            "vod_pic": pic,
            "vod_year": date[:4] if date else "",
            "vod_remarks": code,
            "vod_actor": actor,
            "vod_content": ("番號：%s" % code) if code else "",
            "type_name": tags,
            "vod_play_from": "JAVDAY",
            "vod_play_url": "播放$%s" % play_url,
        }
        return {"list": [vod], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "").strip()
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        return {"parse": 0, "playUrl": "", "url": url,
                "header": {"User-Agent": self.HEADERS["User-Agent"],
                           "Referer": self.HOST + "/"}}

    # ---- helpers ----

    def _home_list(self):
        return self._parse_list(self._get(self.HOST + "/"))

    def _get(self, url, retries=1):
        last = ""
        for attempt in range(max(1, retries)):
            try:
                resp = self.session.get(url, timeout=20)
            except requests.RequestException:
                time.sleep(0.5 * (attempt + 1))
                continue
            if resp.status_code != 200:
                time.sleep(0.5 * (attempt + 1))
                continue
            text = resp.text or ""
            if "Just a moment" in text and "Cloudflare" in text:
                time.sleep(0.5 * (attempt + 1))
                continue
            return text
        return last

    def _parse_list(self, html):
        videos = []
        if not html:
            return videos
        for chunk in re.split(r'<div class="col-style', html)[1:]:
            link = self._first(r'<a[^>]*href="(/videos/[^"]+/)"', chunk)
            if not link:
                continue
            title = self._clean(self._first(
                r'<span class="title">(.*?)</span>', chunk))
            if not title:
                continue
            pic = self._first(
                r'background-image:\s*url\(&quot;(https?://[^&"]+)&quot;\)',
                chunk)
            if not pic:
                pic = self._first(
                    r'background-image:\s*url\("?(https?://[^")\s]+)', chunk)
            views = self._first(
                r'class="views".*?<span class="number">([^<]+)</span>',
                chunk, re.S)
            likes = self._first(
                r'class="likes".*?<span class="number">([^<]+)</span>',
                chunk, re.S)
            remarks = ""
            if views:
                remarks += "👀" + views.strip()
            if likes:
                remarks += (" " if remarks else "") + "❤️" + likes.strip()
            videos.append({
                "vod_id": link,
                "vod_name": title,
                "vod_pic": pic or "",
                "vod_remarks": remarks,
            })
        return videos

    @staticmethod
    def _page(pg):
        try:
            return max(1, int(pg))
        except (TypeError, ValueError):
            return 1

    @staticmethod
    def _first(pattern, text, flags=0):
        m = re.search(pattern, text or "", flags)
        return m.group(1) if m else ""

    @staticmethod
    def _clean(value):
        return html_lib.unescape(re.sub(r"<[^>]+>", "", value or "")).strip()

    @staticmethod
    def _meta(html, prop):
        for tag in re.findall(r"<meta\b[^>]*>", html or "", re.I):
            attrs = dict((k.lower(), html_lib.unescape(v)) for k, v in
                         re.findall(r'([\w:-]+)\s*=\s*["\'](.*?)["\']', tag, re.S))
            if attrs.get("property") == prop or attrs.get("name") == prop:
                return attrs.get("content", "")
        return ""
