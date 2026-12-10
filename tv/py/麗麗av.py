# -*- coding: utf-8 -*-
"""麗麗av（www.heihd.com）的 TVBox py spider。

版型：AppleCMS 風格，列表 `.list_box ul:has(img)`，標題 `.title`，
縮圖在 img 的自訂 `img` 屬性，分類 `/{cateId}-{pg}.html`。
站內搜尋（`/index.php/vod/search.html?wd=`）不篩選關鍵字，
故搜尋結果以標題含關鍵字在客戶端過濾。
詳情頁 iframe `/embed/{id}.html` 內含 m3u8 直連。
"""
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
    HOST = "https://www.heihd.com"
    NAME = "麗麗av"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Referer": HOST + "/",
    }
    CLASSES = (("new", "最新"), ("hot", "熱門"), ("like", "推薦"), ("tags/100001", "全部分類"))

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend=""):
        return None

    def getName(self):
        return self.NAME

    def isVideoFormat(self, url):
        return str(url or "").lower().endswith((".m3u8", ".mp4"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _get(self, url):
        try:
            resp = self.session.get(url, timeout=15)
        except requests.RequestException:
            return ""
        if resp.status_code != 200:
            return ""
        return resp.text

    def _list(self, html):
        root = _parse(html)
        items = []
        seen = set()
        for container in _find_all(root, cls="list_box"):
            for ul in _find_all(container, "ul"):
                img = _first(ul, "img")
                if img is None:
                    continue
                a = _first(ul, "a")
                if a is None:
                    continue
                href = a.attrs.get("href", "")
                if not href or href in seen:
                    continue
                title_el = _first(ul, cls="title")
                title = _text(title_el) or a.attrs.get("title", "") or _text(a)
                if not title:
                    continue
                seen.add(href)
                note = _first(ul, cls="note")
                view = _first(ul, cls="view")
                remarks = _text(note)
                if view is not None:
                    remarks = (remarks + " " + _text(view)).strip()
                pic = (img.attrs.get("img") or img.attrs.get("data-src")
                       or img.attrs.get("src") or "")
                items.append({
                    "vod_id": urljoin(self.HOST, href),
                    "vod_name": title,
                    "vod_pic": urljoin(self.HOST, pic),
                    "vod_remarks": remarks,
                })
        return items

    def homeContent(self, filter):
        classes = [{"type_id": tid, "type_name": name}
                   for tid, name in self.CLASSES]
        return {"class": classes,
                "list": self._list(self._get(self.HOST)),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list(self._get(self.HOST)),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid or "new")
        valid = {t for t, _ in self.CLASSES}
        if tid not in valid:
            tid = "new"
        page = int(pg or 1)
        url = "%s/%s-%d.html" % (self.HOST, tid, page)
        videos = self._list(self._get(url))
        return {"page": page, "pagecount": 9999, "limit": len(videos) or 20,
                "total": 999999, "list": videos, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 20, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        url = "%s/index.php/vod/search.html?wd=%s" % (self.HOST, quote(key))
        videos = self._list(self._get(url))
        # 站內搜尋不篩選關鍵字，以標題含關鍵字過濾
        videos = [v for v in videos if key in v["vod_name"]]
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
        for meta in _find_all(root, "meta"):
            if meta.attrs.get("property") == "og:image":
                og_pic = meta.attrs.get("content", "")
        return {"list": [{
            "vod_id": url,
            "vod_name": title,
            "vod_pic": og_pic,
            "vod_play_from": self.NAME,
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
        """詳情頁 → /embed/{id}.html → 內含 m3u8。"""
        html = self._get(detail_url)
        if not html:
            return ""
        embed_src = ""
        for frame in _find_all(_parse(html), "iframe"):
            src = frame.attrs.get("src", "")
            if "/embed/" in src:
                embed_src = src
                break
        if not embed_src:
            return ""
        embed_url = urljoin(self.HOST, embed_src)
        embed_html = self._get(embed_url)
        if not embed_html:
            return ""
        found = re.findall(r'https?://[^\s"\'<>\\]+?\.m3u8[^\s"\'<>\\]*',
                           embed_html)
        return found[0] if found else ""
