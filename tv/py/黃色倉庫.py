# -*- coding: utf-8 -*-
"""黃色倉庫 HTML spider for TVBox / OK影視。

站方 https://huangsecangku.net/ （MacCMS stui 模板），列表為
伺服器直出 HTML：首頁／分類頁的影片在 .stui-vodlist 的 li 裡
（標題 .title、連結 a href、封面 a data-original、片長
.pic-text）。首頁 li 裡混有外部廣告連結，只取站內 /v5/ 連結。

播放：詳情頁就是播放頁 /v5/{id}-1-1.html，頁面內嵌
AID／ASID／ANID／AK 四個參數，播放器用它們 POST
/static/count.php 取回 base64 編碼的 m3u8（本站自己的
公開播放接口，實測直接 POST 即回 {ok:true, u:...}，解開後
m3u8 HEAD 200）。本 spider 在 detailContent 裡走同一流程，
不經倒數等待。

分類網址：/vodtype/{分類id}-{頁}.html；
搜尋：/index.php/ajax/suggest?mid=1&wd={關鍵字}（JSON）。
"""
import base64
import re
import time

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    SITE = "https://huangsecangku.net"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://huangsecangku.net/",
    }
    # 分類 id → 顯示用繁體名
    CATEGORIES = (
        ("8", "無碼中文字幕"),
        ("9", "有碼中文字幕"),
        ("10", "日本無碼"),
        ("7", "日本有碼"),
        ("15", "國產視頻"),
        ("21", "歐美高清"),
        ("22", "動漫劇情"),
    )
    # 首頁／分類 li 標題裡的廣告關鍵字，出現即跳過。
    AD_WORDS = ("迷情藥品", "迷奸春藥", "在線選妃", "24小時在線匹配",
                "站長擔保", "抖音快手騷貨全天候做愛", "AI劇情", "破解",
                "免費AI", "精選")

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "黃色倉庫"

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name}
                   for cid, name in self.CATEGORIES]
        return {"class": classes,
                "list": self._list_page(self.SITE + "/"),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list_page(self.SITE + "/"),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "8").strip()
        if tid not in [c[0] for c in self.CATEGORIES]:
            tid = "8"
        url = "%s/vodtype/%s-%d.html" % (self.SITE, tid, page)
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page, "pagecount": 9999 if items else page,
                "limit": 20, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        from urllib.parse import quote
        url = self.SITE + "/index.php/ajax/suggest?mid=1&wd=" + quote(key)
        items = []
        try:
            resp = self.session.get(url, timeout=20)
            data = resp.json()
        except (requests.RequestException, ValueError):
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        for raw in data.get("list") or []:
            vid = raw.get("id")
            name = (raw.get("name") or "").strip()
            if not vid or not name:
                continue
            items.append({
                "vod_id": "/v5/%s-1-1.html" % vid,
                "vod_name": name,
                "vod_pic": raw.get("pic") or "",
                "vod_remarks": "",
            })
        total = data.get("total") or len(items)
        pagecount = data.get("pagecount") or 1
        return {"page": 1, "pagecount": pagecount, "limit": 20,
                "total": int(total), "list": items, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = self._abs_url(str(ids[0]).strip())
        html = self._fetch(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        play_url = self._resolve_play_url(html, url)
        if not play_url:
            return {"list": [], "parse": 0, "jx": 0}
        title = self._title(html)
        pic = ""
        pm = re.search(r'<meta property="og:image" content="([^"]+)"', html)
        if pm:
            pic = pm.group(1)
        return {"list": [{
            "vod_id": str(ids[0]),
            "vod_name": title,
            "vod_pic": pic,
            "vod_content": title,
            "vod_remarks": "",
            "vod_play_from": "黃色倉庫",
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
        return u.endswith(".m3u8") or ".m3u8?" in u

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
                resp = self.session.get(url, timeout=20)
            except requests.RequestException:
                time.sleep(1 + attempt)
                continue
            if resp.status_code != 200:
                time.sleep(1 + attempt)
                continue
            text = resp.text or ""
            if "Attention Required" in text or "cf-challenge" in text:
                time.sleep(1 + attempt)
                continue
            return text
        return ""

    def _parse_list(self, html):
        items = []
        if not html:
            return items
        chunks = re.split(r'<li\b', html)
        for chunk in chunks[1:]:
            m = re.search(r'<a[^>]*href="([^"]+)"', chunk)
            if not m:
                continue
            href = m.group(1)
            # 只取站內 /v5/ 影片連結，外部廣告連結跳過。
            if not href.startswith("/v5/"):
                continue
            title = ""
            tm = re.search(r'class="title"[^>]*>(?:<a[^>]*>)?([^<]+)', chunk)
            if tm:
                title = tm.group(1).strip()
            if not title:
                am = re.search(r'title="([^"]+)"', chunk)
                title = am.group(1).strip() if am else ""
            if not title:
                continue
            if any(w in title for w in self.AD_WORDS):
                continue
            pic = ""
            im = re.search(r'data-original="([^"]+)"', chunk)
            if im:
                pic = im.group(1)
            remarks = ""
            rm = re.search(r'class="pic-text text-right"[^>]*>([^<]+)<', chunk)
            if rm and rm.group(1).strip():
                remarks = "⏱" + rm.group(1).strip()
            items.append({
                "vod_id": href,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": remarks,
            })
        return items

    def _resolve_play_url(self, html, page_url):
        """走站方播放器流程：取頁面參數 POST count.php，解 base64 得 m3u8。"""
        aid = self._js_var(html, "AID")
        ak = self._js_var(html, "AK")
        asid = self._js_var(html, "ASID")
        anid = self._js_var(html, "ANID")
        if aid and ak:
            data = {
                "id": aid, "sid": asid or "1", "nid": anid or "1",
                "tk": ak, "g": "1", "x": "100", "y": "100", "dt": "100",
                "sw": "1920", "sh": "1080", "tz": "-480",
                "t": str(int(time.time() * 1000)),
            }
            headers = dict(self.HEADERS)
            headers["Referer"] = page_url
            headers["X-Requested-With"] = "XMLHttpRequest"
            headers["Content-Type"] = ("application/x-www-form-urlencoded; "
                                       "charset=UTF-8")
            for _ in range(2):
                try:
                    resp = self.session.post(
                        self.SITE + "/static/count.php", data=data,
                        headers=headers, timeout=20)
                except requests.RequestException:
                    continue
                if resp.status_code != 200:
                    continue
                try:
                    body = resp.json()
                except ValueError:
                    continue
                if body.get("ok") and body.get("u"):
                    try:
                        url = base64.b64decode(body["u"]).decode("utf-8")
                    except (ValueError, UnicodeDecodeError):
                        continue
                    if url.startswith("http") and ".m3u8" in url:
                        return url
        # 後備：頁面裡直接出現的 m3u8。
        m = re.search(r'(https?://[^\s"\'\\]+\.m3u8[^\s"\'\\]*)', html or "")
        return m.group(1) if m else ""

    @staticmethod
    def _js_var(html, name):
        # 頁面寫法是 var AID='...', ASID='...', ANID='...', AK='...'，
        # 只有 AID 前面有 var，其餘在逗號後面，所以不要求 var 前綴。
        m = re.search(r"%s='([^']+)'" % re.escape(name), html or "")
        return m.group(1) if m else ""

    @staticmethod
    def _title(html):
        m = re.search(r'<title>([^<]+)</title>', html or "")
        if not m:
            return ""
        return m.group(1).strip().split(" - ")[0].strip()

    @staticmethod
    def _page(value):
        try:
            return max(1, int(value))
        except (TypeError, ValueError):
            return 1

    def _abs_url(self, path):
        if path.startswith("http"):
            return path
        return self.SITE + (path if path.startswith("/") else "/" + path)
