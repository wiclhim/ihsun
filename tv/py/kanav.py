# -*- coding: utf-8 -*-
"""kanav HTML spider for TVBox / OK影視。

站方 https://kanav.ad/（MacCMS 模板）。列表在
div.post-list 下的 .col-md-3：連結是
/index.php/vod/play/id/{id}/sid/1/nid/1.html，
標題在 .entry-title a（title 屬性），封面 img data-original／src，
片長在 .model-view。
分類走 /index.php/vod/show/by/time_add/id/{cid}/page/{pg}.html；
熱門是標籤頁 /index.php/label/hot.html（不支援翻頁，第 2 頁
起回空）；搜尋走
/index.php/vod/search/by/time_add/page/{pg}/wd/{wd}.html。
詳情（即播放頁）內嵌 player_aaaa JSON：url 欄位是
base64(percent-encoded m3u8)，依序 base64 解碼再 url 解碼即得
播放連結（實測回 200）。
"""
import base64
import json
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
    SITE = "https://kanav.ad"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://kanav.ad/",
    }
    # 分類 id → 顯示用繁體名；hot 為標籤頁
    CATEGORIES = (
        ("hot", "熱門"),
        ("1", "中文字幕"),
        ("2", "日韓有碼"),
        ("3", "日韓無碼"),
        ("4", "國產AV"),
        ("22", "流出自拍"),
        ("20", "動漫番劇"),
    )

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "kanav"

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
        tid = str(tid or "hot").strip()
        if tid == "hot":
            # 標籤頁不支援翻頁，第 2 頁起回空，避免重複內容。
            if page > 1:
                return {"page": page, "pagecount": 1, "limit": 0,
                        "total": 0, "list": [], "parse": 0, "jx": 0}
            url = "%s/index.php/label/hot.html" % self.SITE
        else:
            if tid not in ("1", "2", "3", "4", "22", "20"):
                tid = "1"
            url = ("%s/index.php/vod/show/by/time_add/id/%s/page/%d.html"
                   % (self.SITE, tid, page))
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page, "pagecount": 9999, "limit": 0, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        page = self._page(pg)
        url = ("%s/index.php/vod/search/by/time_add/page/%d/wd/%s.html"
               % (self.SITE, page, requests.utils.quote(str(key or ""))))
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page, "pagecount": 9999, "limit": 0, "total": 0,
                "list": items, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = self._abs_url(str(ids[0]).strip())
        html = self._fetch(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        title = ""
        play_url = ""
        m = re.search(r"player_aaaa\s*=\s*(\{)", html)
        if m:
            raw = self._balanced_json(html, m.start(1))
            try:
                data = json.loads(raw)
            except ValueError:
                data = None
            if data:
                vd = data.get("vod_data") or {}
                title = vd.get("vod_name") or ""
                enc = data.get("url") or ""
                play_url = self._decode_url(enc)
        if not title:
            tm = re.search(r"<title>([^<]+)</title>", html)
            title = tm.group(1).strip() if tm else ""
        if not play_url:
            return {"list": [], "parse": 0, "jx": 0}
        return {"list": [{
            "vod_id": str(ids[0]),
            "vod_name": title,
            "vod_pic": "",
            "vod_content": title,
            "vod_remarks": "",
            "vod_play_from": "kanav",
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
        for chunk in re.split(r'<div class="col-md-3', html)[1:]:
            m = re.search(
                r'<a\s+href="([^"]*?/vod/play/id/\d+/sid/\d+/nid/\d+\.html)"',
                chunk)
            if not m:
                continue
            href = m.group(1)
            title = ""
            tm = re.search(r'<a[^>]*title="([^"]+)"', chunk)
            if tm:
                title = tm.group(1).strip()
            if not title:
                am = re.search(r'alt="([^"]+)"', chunk)
                title = am.group(1).strip() if am else ""
            pic = ""
            im = re.search(r'<img[^>]*data-original="([^"]+)"', chunk)
            if not im:
                im = re.search(r'<img[^>]*src="([^"]+)"', chunk)
            if im:
                pic = im.group(1)
            remarks = ""
            rm = re.search(r'<span class="model-view">([^<]+)</span>', chunk)
            if rm:
                remarks = rm.group(1).strip()
            items.append({
                "vod_id": href,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": remarks,
            })
        return items

    def _decode_url(self, enc):
        # xbpq 規則：解 b64 再解 url。
        if not enc:
            return ""
        try:
            s = base64.b64decode(enc).decode("utf-8", "ignore")
        except Exception:
            return ""
        return urllib.parse.unquote(s)

    def _balanced_json(self, text, start):
        depth = 0
        for j in range(start, len(text)):
            c = text[j]
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return text[start:j + 1]
        return ""

    def _page(self, pg):
        try:
            return max(1, int(pg))
        except (TypeError, ValueError):
            return 1

    def _abs_url(self, path):
        if path.startswith("http"):
            return path
        return self.SITE + (path if path.startswith("/") else "/" + path)
