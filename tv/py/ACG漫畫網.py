# -*- coding: utf-8 -*-
"""ACG漫畫網 HTML spider for TVBox / OK影視。

站方 https://www.acgmhaa.com/ 是影片索引站（裡番／H動畫），
列表為伺服器直出 HTML：首頁／分類頁的影片卡片在
div.list 下的 .grid-item 裡（標題 span.title、連結 a href
/hanime/{id}.html、封面 img src、時間 span.time、觀看
span.view、片長 span.media corner）；詳情頁的播放連結是
JS 裡的 masterUrl（v2.acgnngca.com 的 m3u8，帶簽名參數，
實測不帶 Referer 也回 200）。

原本的 XYQHiker 設定檔在 TVBox 上一直顯示空白（首頁與
分類皆 0 筆），設定檔、站、規則在本機都驗證沒問題，問題
出在 TVBox 的 XYQHiker 解析／快取；改寫成 py spider 繞過
XYQHiker 規則解析，播放清單 api 換成新檔案後 TVBox 會當
成新來源載入。

注意：本站搜尋表單本身會忽略關鍵字（/?q= 回傳內容與首頁
相同），搜尋無法實現，searchContent 誠實回空。
"""
import re
import time

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    SITE = "https://www.acgmhaa.com"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://www.acgmhaa.com/",
    }
    # 分類 id（網址路徑）→ 顯示用繁體名
    CATEGORIES = (
        ("hanime", "最新裡番番劇"),
        ("gif", "最新H動畫"),
    )
    PAGE_SIZE = 27

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "ACG漫畫網"

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name}
                   for cid, name in self.CATEGORIES]
        return {"class": classes,
                "list": self._list_page(self.SITE + "/hanime/"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list_page(self.SITE + "/hanime/"),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "hanime").strip()
        if tid not in ("hanime", "gif"):
            tid = "hanime"
        url = "%s/%s/index-%d.html" % (self.SITE, tid, page)
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page,
                "pagecount": self._pagecount(html, tid) if html else page,
                "limit": self.PAGE_SIZE, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        # 本站搜尋表單本身忽略關鍵字，/?q= 回傳內容與首頁相同，
        # 無法實現關鍵字搜尋，誠實回空，不拿未篩選的清單充數。
        return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                "list": [], "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = self._abs_url(str(ids[0]).strip())
        html = self._fetch(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        title = self._title(html)
        pic = ""
        m = re.search(r'<video[^>]*poster="([^"]+)"', html)
        if m:
            pic = m.group(1)
        play_url = self._master_url(html)
        if not play_url:
            return {"list": [], "parse": 0, "jx": 0}
        return {"list": [{
            "vod_id": str(ids[0]),
            "vod_name": title,
            "vod_pic": pic,
            "vod_content": title,
            "vod_remarks": "",
            "vod_play_from": "ACG漫畫網",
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

    def _list_page(self, url):
        html = self._fetch(url)
        return self._parse_list(html) if html else []

    def _fetch(self, url):
        for attempt in range(3):
            try:
                resp = self.session.get(url, timeout=15)
            except requests.RequestException:
                time.sleep(1 + attempt)
                continue
            if resp.status_code != 200:
                time.sleep(1 + attempt)
                continue
            text = resp.text or ""
            # Cloudflare 挑戰頁：當成失敗重試，不要把挑戰頁當內容解析。
            if "Attention Required" in text or "cf-challenge" in text:
                time.sleep(1 + attempt)
                continue
            return text
        return ""

    def _parse_list(self, html):
        items = []
        if not html:
            return items
        # 以 <div class="grid-item"> 切塊，避免巢狀 div 讓非貪婪匹配提前結束。
        chunks = re.split(r'<div class="grid-item">', html)
        for chunk in chunks[1:]:
            m = re.search(r'<a\s+href="([^"]+)"[^>]*>', chunk)
            if not m:
                continue
            href = m.group(1)
            title = ""
            tm = re.search(r'<span class="title">([^<]+)</span>', chunk)
            if tm:
                title = tm.group(1).strip()
            if not title:
                am = re.search(r'title="([^"]+)"', chunk)
                title = am.group(1).strip() if am else ""
            pic = ""
            im = re.search(r'<img[^>]*src="([^"]+)"', chunk)
            if im:
                pic = im.group(1)
            remarks = []
            for cls in ("media", "time", "view"):
                sm = re.search(r'<span class="%s[^"]*">([^<]+)</span>' % cls,
                               chunk)
                if sm and sm.group(1).strip():
                    remarks.append(sm.group(1).strip())
            items.append({
                "vod_id": href,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": " ".join(remarks),
            })
        return items

    def _pagecount(self, html, tid="hanime"):
        nums = [int(n) for n in re.findall(
            r'/%s/index-(\d+)\.html' % re.escape(tid), html or "")]
        if nums:
            return max(nums)
        return 9999

    def _page(self, pg):
        try:
            return max(1, int(pg))
        except (TypeError, ValueError):
            return 1

    def _abs_url(self, path):
        if path.startswith("http"):
            return path
        return self.SITE + (path if path.startswith("/") else "/" + path)

    def _title(self, html):
        m = re.search(r'<title>([^<]+)</title>', html or "")
        if not m:
            return ""
        title = m.group(1).strip()
        # 去掉站名後綴，只留影片標題。
        return title.split("-")[0].strip() if "-" in title else title

    def _master_url(self, html):
        if not html:
            return ""
        m = re.search(r'masterUrl:\s*"([^"]+)"', html)
        if not m:
            m = re.search(r'(https?://[^\s"\'\\]+\.m3u8[^\s"\'\\]*)', html)
            if not m:
                return ""
            return m.group(1)
        url = m.group(1).replace("\\/", "/").replace("\\u0026", "&")
        return url
