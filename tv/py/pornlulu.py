# -*- coding: utf-8 -*-
"""pornlulu HTML spider for TVBox / OK影視。

站方 https://www.pornlulu.net：首頁／分類／搜尋／詳情皆為伺服器
直出 HTML。列表卡片在 <div class="card"> 裡（連結 /v/{id}、
封面 img src、標題在 .two-lines 的 <a> 文字）；分類在首頁側欄
ul#w4（/cat/{id}，站內名稱為簡體，spider 轉成繁體顯示）。

注意：詳情頁（/v/…）與分類頁、搜尋頁會回 492「安全防御 -
工作量验证」（CDNLah PoW，非驗證碼）：頁面內嵌
__cdnlah_pow_config（seed、difficulty、verify_path），瀏覽器需
算出 SHA-256(seed + nonceHex16) 前 difficulty 個 hex 字元為 0
的 nonce，再 POST 到 /__cdnlah/pow/verify 換取 _chg_waf_pow
cookie（約 5 分鐘有效）。spider 在 _fetch 遇到 492 時直接照
同樣演算法解題、換 cookie 後重試；cookie 過期會再次回 492，
到時再解一次即可。difficulty=4，平均約 6.5 萬次 SHA-256，
Python 數十毫秒可解。
"""
import hashlib
import json
import re
import time
from urllib.parse import quote

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


# 站內簡體分類名 → 繁體顯示（僅涵蓋目前側欄出現的字元）
_SIMP2TRAD = str.maketrans({
    "强": "強", "乱": "亂", "伦": "倫", "诱": "誘", "动": "動",
    "丝": "絲", "颜": "顏", "亚": "亞", "无": "無", "码": "碼",
    "专": "專", "区": "區", "欧": "歐", "国": "國", "产": "產",
    "韩": "韓", "萝": "蘿", "内": "內", "风": "風", "骚": "騷",
    "极": "極", "邻": "鄰", "绝": "絕", "发": "發", "换": "換",
    "脸": "臉", "爱": "愛", "热": "熱", "处": "處", "汤": "湯",
})


def _to_trad(text):
    return (text or "").translate(_SIMP2TRAD)


class Spider(BaseSpider):
    SITE = "https://www.pornlulu.net"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 15; 2407FRK8EC "
                      "Build/AP3A.240617.008; wv) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Version/4.0 Chrome/128.0.6613.127 "
                      "Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://www.pornlulu.net/",
    }

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return "pornlulu"

    def homeContent(self, filter):
        html = self._fetch(self.SITE + "/")
        classes = self._parse_categories(html) if html else []
        return {"class": classes,
                "list": self._parse_list(html) if html else [],
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._parse_list(self._fetch(self.SITE + "/")),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page(pg)
        tid = str(tid or "").strip()
        if not tid:
            url = self.SITE + "/?page=%d" % page
        else:
            url = "%s/cat/%s?page=%d" % (self.SITE, tid, page)
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page, "pagecount": 9999, "limit": 48,
                "total": 0, "list": items, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        # 關鍵字原樣傳，不做繁簡轉換（站內內容多為簡體）。
        page = self._page(pg)
        url = "%s/q/%s?category_id=&page=%d" % (
            self.SITE, quote(str(key or "")), page)
        html = self._fetch(url)
        items = self._parse_list(html) if html else []
        return {"page": page, "pagecount": 9999, "limit": 48,
                "total": 0, "list": items, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        vid = str(ids[0]).strip()
        url = self._abs_url(vid)
        html = self._fetch(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        title = self._title(html)
        play_url = ""
        m = re.search(r'<source[^>]*src="([^"]+\.m3u8[^"]*)"', html)
        if m:
            play_url = m.group(1)
        if not play_url:
            m = re.search(r'"(https?://[^"]+\.m3u8[^"]*)"', html)
            if m:
                play_url = m.group(1)
        if not play_url:
            return {"list": [], "parse": 0, "jx": 0}
        actor = ""
        mm = re.search(r'class="video-meta".*?</div>', html, re.S)
        if mm:
            actor = ", ".join(
                a.strip() for a in re.findall(r'<a[^>]*>([^<]+)</a>',
                                               mm.group(0)) if a.strip())
        return {"list": [{
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": "",
            "vod_actor": actor,
            "vod_content": title,
            "vod_remarks": "",
            "vod_play_from": "pornlulu",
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

    def _fetch(self, url):
        """GET，遇到 492 PoW 挑戰時解題換 cookie 後重試（最多 2 次）。"""
        for attempt in range(3):
            try:
                resp = self.session.get(url, timeout=25)
            except requests.RequestException:
                time.sleep(1 + attempt)
                continue
            if resp.status_code == 492 and "cdnlah_pow_config" in resp.text:
                if self._solve_pow(resp.text, url):
                    continue
                return ""
            if resp.status_code != 200:
                time.sleep(1 + attempt)
                continue
            return resp.text or ""
        return ""

    def _solve_pow(self, html, url):
        """照站方 pow.v1.js 的演算法解題並 POST 驗證，成功回 True。"""
        try:
            cfg = json.loads(re.search(
                r'<script id="__cdnlah_pow_config"[^>]*>(.*?)</script>',
                html, re.S).group(1))
            seed = str(cfg["seed"])
            difficulty = int(cfg["difficulty"])
            prefix = "0" * difficulty
            nonce = 0
            nonce_hex = ""
            while nonce < 20_000_000:
                nonce_hex = "%016x" % nonce
                digest = hashlib.sha256(
                    (seed + nonce_hex).encode()).hexdigest()
                if digest[:difficulty] == prefix:
                    break
                nonce += 1
            else:
                return False
            data = {"seed": seed, "nonce": nonce_hex,
                    "redirect": cfg.get("redirect") or "/",
                    "challenge_cookie": cfg.get("challenge_cookie") or "",
                    cfg.get("metadata_field") or "challenge_metadata":
                        cfg.get("metadata_token") or ""}
            resp = self.session.post(
                self.SITE + cfg["verify_path"], data=data,
                headers={"Referer": url}, timeout=60, allow_redirects=False)
            return resp.status_code in (200, 302)
        except (AttributeError, KeyError, ValueError, TypeError,
                requests.RequestException):
            return False

    def _parse_categories(self, html):
        classes = []
        m = re.search(r'<ul id="w4".*?</ul>', html or "", re.S)
        if not m:
            return classes
        seen = set()
        for cid, name in re.findall(
                r'href="/cat/(\d+)"[^>]*>.*?<p>([^<]+)</p>', m.group(0), re.S):
            if cid in seen:
                continue
            seen.add(cid)
            classes.append({"type_id": cid,
                            "type_name": _to_trad(name.strip())})
        return classes

    def _parse_list(self, html):
        items = []
        if not html:
            return items
        seen = set()
        for chunk in re.split(r'<div class="card">', html)[1:]:
            m = re.search(r'<a[^>]*href="(/v/[^"]+)"', chunk)
            if not m:
                continue
            href = m.group(1)
            if href in seen:
                continue
            seen.add(href)
            title = ""
            tm = re.search(
                r'<div class="two-lines">\s*<a[^>]*>([^<]+)</a>', chunk, re.S)
            if tm:
                title = tm.group(1).strip()
            if not title:
                am = re.search(r'<img[^>]*alt="([^"]*)"', chunk)
                title = am.group(1).strip() if am else ""
            pic = ""
            im = re.search(r'<img[^>]*src="([^"]+)"', chunk)
            if im:
                pic = im.group(1)
            if not title:
                continue
            items.append({"vod_id": href, "vod_name": title,
                          "vod_pic": pic, "vod_remarks": ""})
        return items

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
        return m.group(1).strip().split(" - ")[0].strip()
