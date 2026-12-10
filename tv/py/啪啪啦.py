# -*- coding: utf-8 -*-
"""啪啪啦 HTML spider for TVBox / OK影視。

站方 https://www.papalah.com/：首頁／分類／搜尋皆為伺服器直出
HTML。影片卡片在 <div class="col-md-3 col-xs-6 item"> 裡
（連結 v/{id}/{標題}、標題在 <a> 的 title、封面在
data-thumb、片長在 data-duration）；分類：最新（首頁 /）、
最佳 /hot、收藏最多 /favorite、隨機 /random，標籤 /tag/{名}
（標籤清單取自 /tag-list，站方標籤本身多為繁體）。

注意：詳情頁的播放連結不在 HTML 裡，而是 JS 混淆：一段
IIFE 把 URL 切成碎片陣列、再用索引陣列重排、decodeURIComponent
後去掉一段 _xxxxxx 後綴，才得到 mp4（例如
https://media.sslah.com/videos/20/….mp4）。spider 在
_detail_play_url 用 Python 重現同一組運算，不跑 JS。
"""
import re
import time
from urllib.parse import quote, unquote

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


MAIN_CATEGORIES = (
    ("", "最新"),
    ("hot", "最佳"),
    ("favorite", "收藏最多"),
    ("random", "隨機"),
)
# /tag-list 抓不到時的備用熱門標籤
FALLBACK_TAGS = ("自慰", "做愛", "自拍", "破處", "內射", "同事",
                 "台灣", "明星", "空姐", "老師", "大奶", "巨乳",
                 "人妻", "口交", "高潮", "肛交")


class Spider(BaseSpider):
    SITE = "https://www.papalah.com"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://www.papalah.com/",
    }

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)
        self._tag_categories = None

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "啪啪啦"

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name}
                   for cid, name in MAIN_CATEGORIES]
        for tag in self._tags():
            classes.append({"type_id": "tag:" + tag,
                            "type_name": "標籤：" + tag})
        return {"class": classes,
                "list": self._list_page(self.SITE + "/?page=1"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list_page(self.SITE + "/?page=1"),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "").strip()
        if tid.startswith("tag:"):
            url = "%s/tag/%s?page=%d" % (
                self.SITE, quote(tid[4:]), page)
        elif tid in ("hot", "favorite", "random"):
            url = "%s/%s?page=%d" % (self.SITE, tid, page)
        else:
            url = "%s/?page=%d" % (self.SITE, page)
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page, "pagecount": 9999, "limit": 20,
                "total": 0, "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        # 關鍵字原樣傳，不做繁簡轉換。
        page = self._page(pg)
        url = "%s/?q=%s&page=%d" % (
            self.SITE, quote(str(key or "")), page)
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page, "pagecount": 9999, "limit": 20,
                "total": 0, "list": items, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        vid = str(ids[0]).strip()
        url = self._abs_url(vid)
        html = self._fetch(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        play_url = self._detail_play_url(html)
        if not play_url:
            return {"list": [], "parse": 0, "jx": 0}
        title = self._title(html)
        return {"list": [{
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": "",
            "vod_content": title,
            "vod_remarks": "",
            "vod_play_from": "啪啪啦",
            "vod_play_url": "播放$" + play_url,
        }], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "")
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}
        return {"parse": 0, "playUrl": "", "url": url,
                "header": {"User-Agent": self.HEADERS["User-Agent"],
                           "Referer": self.SITE + "/"}}

    def isVideoFormat(self, url):
        u = str(url or "").lower()
        return u.endswith(".m3u8") or ".m3u8?" in u or u.endswith(".mp4")

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _tags(self):
        if self._tag_categories is not None:
            return self._tag_categories
        tags = []
        html = self._fetch(self.SITE + "/tag-list")
        if html:
            seen = set()
            for tag in re.findall(r'href="\./tag/([^"]+)"', html):
                tag = unquote(tag).strip()
                if tag and tag not in seen:
                    seen.add(tag)
                    tags.append(tag)
        self._tag_categories = tags or list(FALLBACK_TAGS)
        return self._tag_categories

    def _list_page(self, url):
        html = self._fetch(url)
        return self._parse_list(html) if html else []

    def _fetch(self, url):
        for attempt in range(3):
            try:
                resp = self.session.get(url, timeout=25)
            except requests.RequestException:
                time.sleep(1 + attempt)
                continue
            if resp.status_code != 200:
                time.sleep(1 + attempt)
                continue
            return resp.text or ""
        return ""

    def _parse_list(self, html):
        items = []
        if not html:
            return items
        seen = set()
        chunks = re.split(
            r'<div class="col-md-3 col-xs-6 item">', html)
        for chunk in chunks[1:]:
            m = re.search(r'<a href="(v/\d+/[^"]+)"', chunk)
            if not m:
                continue
            href = m.group(1)
            if href in seen:
                continue
            seen.add(href)
            title = ""
            tm = re.search(r'<a href="v/\d+/[^"]+"[^>]*title="([^"]+)"',
                           chunk)
            if tm:
                title = tm.group(1).strip()
            pic = ""
            pm = re.search(r'data-thumb="([^"]+)"', chunk)
            if pm:
                pic = pm.group(1)
            remarks = ""
            dm = re.search(r'data-duration="([^"]+)"', chunk)
            if dm:
                remarks = dm.group(1)
            if not title:
                continue
            items.append({"vod_id": href, "vod_name": title,
                          "vod_pic": pic, "vod_remarks": remarks})
        return items

    def _detail_play_url(self, html):
        """還原詳情頁 IIFE 的 URL 混淆：碎片陣列＋索引重排＋
        decodeURIComponent＋去掉 _xxxxxx 後綴。"""
        if not html:
            return ""
        # 碎片陣列：const _xxxxxxxx = ["...", ...]（字串陣列）
        frags = None
        frag_re = re.compile(
            r'const (_[0-9a-f]{8})\s*=\s*\[((?:"[^"]*",?\s*)+)\];')
        for fm in frag_re.finditer(html):
            try:
                parts = re.findall(r'"([^"]*)"', fm.group(2))
            except re.error:
                continue
            if len(parts) >= 6:
                frags = parts
                break
        if not frags:
            return ""
        # 索引陣列：const _xxxxxxxx = [11,3,9,...]
        idx = None
        idx_re = re.compile(
            r'const (_[0-9a-f]{8})\s*=\s*\[([\d,\s]+)\];')
        for im in idx_re.finditer(html):
            nums = [int(n) for n in
                    re.findall(r'\d+', im.group(2))]
            if len(nums) == len(frags) and sorted(nums) == list(
                    range(len(frags))):
                idx = nums
                break
        if idx is None:
            return ""
        # 站方迴圈：for k: s += frags[idx.index(k)]
        joined = "".join(frags[idx.index(k)] for k in range(len(idx)))
        try:
            url = unquote(joined)
        except Exception:
            return ""
        # 去掉 _xxxxxx 後綴（例如 .mp4_0f9cfb → .mp4）
        url = re.sub(r'_[0-9a-f]{6}(?=\s*$)', '', url)
        if not url:
            return ""
        m = re.search(r'(https?://[^\s\'"]+\.mp4)', url)
        return m.group(1) if m else ""

    def _page(self, pg):
        try:
            return max(1, int(pg))
        except (TypeError, ValueError):
            return 1

    def _abs_url(self, path):
        if path.startswith("http"):
            return path
        return self.SITE + "/" + path.lstrip("/")

    def _title(self, html):
        m = re.search(r'<title>([^<]+)</title>', html or "")
        if not m:
            return ""
        title = m.group(1).strip()
        return title.split(" - ")[0].strip()
