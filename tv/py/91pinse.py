# -*- coding: utf-8 -*-
"""91pinse（91pinse.com）的 TVBox py spider。

版型：影片卡片 `.video-card`，連結 `/v/{id}`，標題 `.video-card-title`，
時長 `.video-duration`，分類 `/{cateId}?sort={by}&page={catePg}`，
搜尋 `/v/search?keyword={wd}`。
詳情頁無直連，播放走 `/api/videos/{id}/playback` POST
（需完整瀏覽器標頭，否則 Cloudflare 回 403），回傳 JSON 的 m3u8。
"""
import json
import re
import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass

from html.parser import HTMLParser
from urllib.parse import quote, urljoin


class _Node:
    __slots__ = ("tag", "attrs", "children", "parts", "parent")

    def __init__(self, tag, attrs, parent=None):
        self.tag = tag
        self.attrs = attrs
        self.children = []
        self.parts = []
        self.parent = parent

    def has_cls(self, name):
        return name in self.attrs.get("class", "").split()


class _Tree(HTMLParser):
    _VOID = {"img", "br", "hr", "meta", "link", "input", "source", "wbr",
             "col", "base", "area", "embed", "track"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = _Node("root", {})
        self._cur = self.root

    def handle_starttag(self, tag, attrs):
        node = _Node(tag, dict(attrs), self._cur)
        self._cur.children.append(node)
        self._cur.parts.append(node)
        if tag not in self._VOID:
            self._cur = node

    def handle_startendtag(self, tag, attrs):
        node = _Node(tag, dict(attrs), self._cur)
        self._cur.children.append(node)
        self._cur.parts.append(node)

    def handle_endtag(self, tag):
        node = self._cur
        while node is not None and node.tag != tag and node.parent is not None:
            node = node.parent
        if node is not None and node.parent is not None:
            self._cur = node.parent

    def handle_data(self, data):
        if data:
            self._cur.parts.append(data)


def _parse(html):
    tree = _Tree()
    tree.feed(html or "")
    tree.close()
    return tree.root


def _walk(node):
    yield node
    for child in node.children:
        yield from _walk(child)


def _find_all(node, tag=None, cls=None, id=None):
    out = []
    for n in _walk(node):
        if tag is not None and n.tag != tag:
            continue
        if cls is not None and not n.has_cls(cls):
            continue
        if id is not None and n.attrs.get("id") != id:
            continue
        out.append(n)
    return out


def _first(node, tag=None, cls=None, id=None):
    found = _find_all(node, tag, cls, id)
    return found[0] if found else None


def _text(node):
    if node is None:
        return ""
    out = []
    for part in node.parts:
        if isinstance(part, str):
            out.append(part)
        else:
            out.append(_text(part))
    return re.sub(r"\s+", " ", "".join(out)).strip()


class Spider(BaseSpider):
    HOST = "https://91pinse.com"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/124.0.0.0 Safari/537.36",
        "Referer": HOST + "/",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
    }
    # 播放 API 需瀏覽器級標頭，否則 Cloudflare 擋 403
    API_HEADERS = {
        "User-Agent": HEADERS["User-Agent"],
        "X-Requested-With": "XMLHttpRequest",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Sec-Fetch-Site": "same-origin",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Dest": "empty",
        "Sec-Ch-Ua": '"Chromium";v="124", "Google Chrome";v="124", '
                     '"Not-A.Brand";v="99"',
        "Sec-Ch-Ua-Mobile": "?0",
        "Sec-Ch-Ua-Platform": '"Windows"',
        "Origin": HOST,
    }
    CLASSES = (("v/", "最新視頻"),
               ("v/hot/", "熱門視頻"),
               ("rank/current-hot", "熱門榜單"))
    SORTS = (("last", "最新視頻"), ("hot", "最熱視頻"),
             ("view", "最多播放"), ("like", "最多收藏"))

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend=""):
        return None

    def getName(self):
        return "91pinse"

    def isVideoFormat(self, url):
        return str(url or "").lower().endswith((".m3u8", ".mp4"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _get(self, url, headers=None):
        try:
            resp = self.session.get(url, headers=headers, timeout=15)
        except requests.RequestException:
            return ""
        if resp.status_code != 200:
            return ""
        return resp.text

    def _list(self, html):
        root = _parse(html)
        items = []
        seen = set()
        for card in _find_all(root, cls="video-card"):
            a = _first(card, "a")
            if a is None:
                continue
            href = a.attrs.get("href", "")
            if not href.startswith("/v/") or href in seen:
                continue
            title_el = _first(card, cls="video-card-title")
            title = _text(title_el) or a.attrs.get("title", "") or _text(a)
            if not title:
                continue
            seen.add(href)
            img = _first(card, "img")
            pic = img.attrs.get("src", "") if img is not None else ""
            dur = _first(card, cls="video-duration")
            items.append({
                "vod_id": urljoin(self.HOST, href),
                "vod_name": title,
                "vod_pic": urljoin(self.HOST, pic),
                "vod_remarks": _text(dur),
            })
        return items

    def homeContent(self, filter):
        classes = [{"type_id": tid, "type_name": name}
                   for tid, name in self.CLASSES]
        filters = {}
        sort_values = [{"n": label, "v": value} for value, label in self.SORTS]
        for tid, _ in self.CLASSES:
            filters[tid] = [{"key": "by", "name": "排序", "value": sort_values}]
        return {"class": classes, "filters": filters,
                "list": self._list(self._get(self.HOST)),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list(self._get(self.HOST)),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid or "v/")
        valid = {t for t, _ in self.CLASSES}
        if tid not in valid:
            tid = "v/"
        page = int(pg or 1)
        by = "last"
        if isinstance(extend, dict):
            by = extend.get("by") or "last"
        url = "%s/%s?sort=%s&page=%d" % (self.HOST, tid, by, page)
        videos = self._list(self._get(url))
        return {"page": page, "pagecount": 9999, "limit": len(videos) or 20,
                "total": 999999, "list": videos, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 20, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        url = "%s/v/search?keyword=%s" % (self.HOST, quote(key))
        videos = self._list(self._get(url))
        return {"page": 1, "pagecount": 9999, "limit": len(videos) or 20,
                "total": 999999, "list": videos, "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = str(ids[0])
        if not url.startswith("http"):
            url = urljoin(self.HOST, url)
        html = self._get(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        root = _parse(html)
        h1 = _first(root, "h1")
        title = _text(h1)
        og_pic = ""
        desc = ""
        for meta in _find_all(root, "meta"):
            prop = meta.attrs.get("property", "")
            name = meta.attrs.get("name", "")
            if prop == "og:image":
                og_pic = meta.attrs.get("content", "")
            if prop == "og:description" or name == "description":
                desc = meta.attrs.get("content", "")
        return {"list": [{
            "vod_id": url,
            "vod_name": title,
            "vod_pic": og_pic,
            "vod_content": desc,
            "vod_play_from": "91pinse",
            "vod_play_url": "播放$" + url,
        }], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "")
        if not url.startswith("http"):
            url = urljoin(self.HOST, url)
        m3u8 = self._resolve_m3u8(url)
        if m3u8:
            return {"parse": 0, "playUrl": "", "url": m3u8,
                    "header": {"User-Agent": self.HEADERS["User-Agent"],
                               "Referer": url}}
        return {"parse": 1, "playUrl": "", "url": url,
                "header": {"User-Agent": self.HEADERS["User-Agent"]}}

    def _resolve_m3u8(self, detail_url):
        """詳情頁 /v/{id} → POST /api/videos/{id}/playback → JSON m3u8。"""
        match = re.search(r"/v/(\d+)", detail_url)
        if not match:
            return ""
        vid = match.group(1)
        api_url = "%s/api/videos/%s/playback" % (self.HOST, vid)
        headers = dict(self.API_HEADERS)
        headers["Referer"] = detail_url
        try:
            resp = self.session.post(api_url, headers=headers, timeout=15)
        except requests.RequestException:
            return ""
        if resp.status_code != 200:
            return ""
        try:
            data = resp.json()
        except ValueError:
            return ""
        url = data.get("url") or data.get("fallback_url") or ""
        if url.endswith(".m3u8") or url.endswith(".mp4"):
            return url
        return ""
