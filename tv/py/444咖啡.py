# -*- coding: utf-8 -*-
"""444咖啡（www.444.coffee）的 TVBox py spider。

版型：WordPress，列表 `.Thumbnail_List li:has(img)`，標題 `.title`，
圖片 `img&&src`，分類 `/page/{pg}?order={cateId}`。
詳情頁內嵌 video.520cc.cc 的 player444G.php iframe，影片位址需再走
iframe 內的 get3G.php（回傳的字元位移編碼 JS 內含 m3u8）。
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
    HOST = "https://www.444.coffee"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Referer": HOST + "/",
    }
    CLASSES = (("newest", "最新"), ("views", "最多人看"), ("rate", "評分"))

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend=""):
        return None

    def getName(self):
        return "444咖啡"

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
        for container in _find_all(root, cls="Thumbnail_List"):
            for li in _find_all(container, "li"):
                img = _first(li, "img")
                if img is None:
                    continue
                a = _first(li, "a")
                if a is None:
                    continue
                title_el = _first(li, cls="title")
                title = _text(title_el) or a.attrs.get("title", "") or _text(a)
                href = a.attrs.get("href", "")
                if not title or not href:
                    continue
                added = _first(li, cls="added")
                views = _first(li, cls="post-views")
                remarks = _text(added)
                if views is not None:
                    remarks = (remarks + " 👁️" + _text(views)).strip()
                items.append({
                    "vod_id": urljoin(self.HOST, href),
                    "vod_name": title,
                    "vod_pic": urljoin(self.HOST, img.attrs.get("src", "")),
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
        tid = str(tid or "newest")
        if tid not in ("newest", "views", "rate"):
            tid = "newest"
        page = int(pg or 1)
        url = "%s/page/%d?order=%s" % (self.HOST, page, tid)
        videos = self._list(self._get(url))
        return {"page": page, "pagecount": 9999, "limit": len(videos) or 20,
                "total": 999999, "list": videos, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 20, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        url = "%s/?post_type=post&s=%s" % (self.HOST, quote(key))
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
        for meta in _find_all(root, "meta"):
            if meta.attrs.get("property") == "og:image":
                og_pic = meta.attrs.get("content", "")
        return {"list": [{
            "vod_id": url,
            "vod_name": title,
            "vod_pic": og_pic,
            "vod_play_from": "444咖啡",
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
        """詳情頁 → player444G.php iframe → get3G.php 編碼 JS → m3u8。"""
        html = self._get(detail_url)
        if not html:
            return ""
        iframe_src = ""
        for frame in _find_all(_parse(html), "iframe"):
            src = frame.attrs.get("src", "")
            if "player444G.php" in src:
                iframe_src = src
                break
        if not iframe_src:
            return ""
        iframe_url = urljoin("https://video.520cc.cc/", iframe_src)
        try:
            resp = self.session.get(iframe_url, timeout=15)
        except requests.RequestException:
            return ""
        if resp.status_code != 200:
            return ""
        match = re.search(r'get3G\.php\?[^"\'\s&]+(?:&[^"\'\s]+)*', resp.text)
        if not match:
            return ""
        api_url = urljoin("https://video.520cc.cc/", match.group(0))
        try:
            api_resp = self.session.get(
                api_url, headers={"Referer": iframe_url}, timeout=15)
        except requests.RequestException:
            return ""
        if api_resp.status_code != 200:
            return ""
        cmd = re.search(r"var ccsJsCmds = '((?:\\'|[^'])*)';",
                        api_resp.text, re.S)
        if not cmd:
            return ""
        # 字元位移編碼（每字元 -1），且位移層數不固定（1–3 層），
        # 逐層試解，直到出現 m3u8 為止
        raw = cmd.group(1).replace("\\'", "'")
        for shift in range(1, 6):
            decoded = "".join(chr(ord(ch) - shift) for ch in raw)
            found = re.findall(
                r'https?://[^\s"\'<>\\]+?\.m3u8[^\s"\'<>\\]*',
                requests.utils.unquote(decoded))
            if found:
                return found[0]
        return ""
