# -*- coding: utf-8 -*-
"""jieav（www.jieav.com）的 TVBox py spider。

版型：列表 `.list_box a[href^="/player/"]`，標題在 `li.title`，
圖片在 `img.lazy` 的 `img` 屬性，時長在 `li .note`。
分類：熱播 `/hot.html`、最新 `/new.html`，分頁 `/hot-<pg>.html` /
`/new-<pg>.html`；分區 `/site/<區>/<類>.html`，分頁
`/site/<區>/<類>-<pg>.html`（設定檔舊寫法 `{cateId}-{catePg}.html`
已失效）。二區／四區／五區站內目前本身就是空的，未列入分類。
搜尋：舊 GET `index.php?module=search&keyword=` 會被 WAF 擋（403）；
改走站內搜尋表單 POST `/?module=tags&action=keyword`，分頁走回傳的
`/tags/<id>-<pg>.html`。
詳情：`/player/<id>.html` 內嵌 iframe `/embed/<id>.html`，內含 m3u8
（`2612.dadi2026.com`，HEAD／GET 皆 200）。
"""
import re

import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass

from html.parser import HTMLParser
from urllib.parse import urljoin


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


def _find_all(node, tag=None, cls=None):
    out = []
    for n in _walk(node):
        if tag is not None and n.tag != tag:
            continue
        if cls is not None and not n.has_cls(cls):
            continue
        out.append(n)
    return out


def _first(node, tag=None, cls=None):
    found = _find_all(node, tag, cls)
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
    HOST = "https://www.jieav.com"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Referer": HOST + "/",
    }
    # (type_id, 顯示名, p1 路徑, 分頁路徑模板)
    CLASSES = (
        ("hot", "熱播", "/hot.html", "/hot-%d.html"),
        ("new", "最新", "/new.html", "/new-%d.html"),
        ("site/1/1", "一區", "/site/1/1.html", "/site/1/1-%d.html"),
        ("site/3/1", "三區", "/site/3/1.html", "/site/3/1-%d.html"),
        ("site/6/1", "六區", "/site/6/1.html", "/site/6/1-%d.html"),
        ("site/9/1", "精選短視頻", "/site/9/1.html", "/site/9/1-%d.html"),
        ("site/10/1", "JavHD", "/site/10/1.html", "/site/10/1-%d.html"),
    )

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend=""):
        return None

    def getName(self):
        return "jieav"

    def isVideoFormat(self, url):
        return str(url or "").lower().endswith((".m3u8", ".mp4"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _get(self, url):
        try:
            resp = self.session.get(url, timeout=20)
        except requests.RequestException:
            return ""
        if resp.status_code != 200:
            return ""
        return resp.text

    def _list(self, html):
        root = _parse(html)
        items = []
        seen = set()
        for box in _find_all(root, cls="list_box"):
            for a in _find_all(box, "a"):
                href = a.attrs.get("href", "")
                if not href.startswith("/player/"):
                    continue
                if href in seen:
                    continue
                title_el = _first(a, cls="title")
                title = _text(title_el)
                if not title:
                    continue
                seen.add(href)
                img = _first(a, "img")
                pic = ""
                if img is not None:
                    pic = img.attrs.get("img") or img.attrs.get("src") or ""
                    if "loading.gif" in pic:
                        pic = ""
                note = _first(a, cls="note")
                items.append({
                    "vod_id": urljoin(self.HOST, href),
                    "vod_name": title,
                    "vod_pic": urljoin(self.HOST, pic) if pic else "",
                    "vod_remarks": _text(note),
                })
        return items

    def homeContent(self, filter):
        classes = [{"type_id": tid, "type_name": name}
                   for tid, name, _, _ in self.CLASSES]
        return {"class": classes,
                "list": self._list(self._get(self.HOST)),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list(self._get(self.HOST)),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid or "hot")
        spec = None
        for row in self.CLASSES:
            if row[0] == tid:
                spec = row
                break
        if spec is None:
            spec = self.CLASSES[0]
        page = int(pg or 1)
        path = spec[2] if page <= 1 else (spec[3] % page)
        videos = self._list(self._get(urljoin(self.HOST, path)))
        return {"page": page, "pagecount": 9999, "limit": len(videos) or 20,
                "total": 999999, "list": videos, "parse": 0, "jx": 0}

    def _search_page(self, key, pg):
        from urllib.parse import quote
        if pg <= 1:
            try:
                resp = self.session.post(
                    self.HOST + "/?module=tags&action=keyword",
                    data={"keyword": key}, timeout=20)
            except requests.RequestException:
                return []
            if resp.status_code != 200:
                return []
            return self._list(resp.text)
        # 分頁：先 POST 拿第 1 頁，從分頁連結取出 tag id，再 GET /tags/<id>-<pg>.html
        try:
            resp = self.session.post(
                self.HOST + "/?module=tags&action=keyword",
                data={"keyword": key}, timeout=20)
        except requests.RequestException:
            return []
        if resp.status_code != 200:
            return []
        match = re.search(r'href="(/tags/\d+)-%d\.html"' % pg, resp.text)
        if not match:
            match = re.search(r'href="(/tags/\d+)-\d+\.html"', resp.text)
        if not match:
            return []
        return self._list(self._get(urljoin(self.HOST,
                                            "%s-%d.html" % (match.group(1), pg))))

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 20, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        page = int(pg or 1)
        videos = self._search_page(key, page)
        return {"page": page, "pagecount": 9999, "limit": len(videos) or 20,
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
        desc = ""
        for meta in _find_all(root, "meta"):
            if meta.attrs.get("name") == "description":
                desc = meta.attrs.get("content", "")
        return {"list": [{
            "vod_id": url,
            "vod_name": title,
            "vod_pic": "",
            "vod_content": desc,
            "vod_play_from": "jieav",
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
        html = self._get(detail_url)
        if not html:
            return ""
        root = _parse(html)
        embed_url = ""
        for iframe in _find_all(root, "iframe"):
            src = iframe.attrs.get("src", "")
            if src.startswith("/embed/"):
                embed_url = urljoin(self.HOST, src)
                break
        if not embed_url:
            return ""
        embed_html = self._get(embed_url)
        if not embed_html:
            return ""
        match = re.search(r'https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*', embed_html)
        return match.group(0) if match else ""
