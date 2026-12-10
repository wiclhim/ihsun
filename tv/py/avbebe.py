# -*- coding: utf-8 -*-
"""AVbebe（avbebe.com）的 TVBox py spider。

版型：WordPress，列表 `article:has(img)`，標題 `h3 a`，
圖片 `img&&data-src`，分類 `/archives/category/{cateId}/page/{pg}`，
搜尋 `/?s={wd}`。詳情頁 FV Flowplayer 的 `data-item` JSON 內含
52cute.com 的 m3u8（需帶 Referer 才回 200）。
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
    HOST = "https://avbebe.com"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Referer": HOST + "/",
    }
    # 分類名（繁體顯示）→ 分類 slug（設定檔原值，已 URL 編碼者照用）
    CLASSES = (
        ("new", "最新番劇"),
        ("h動畫影片", "動畫卡通"),
        ("3d動畫", "3D動畫"),
        ("泡麵番", "泡麵番"),
        ("高清中字", "高清中字"),
        ("高清素人", "高清素人"),
        ("無碼破解", "無碼破解"),
        ("華語av/華語av-素人", "華語AV素人"),
        ("華語av/華語av-片商", "華語AV片商"),
        ("綜合av", "綜合AV"),
    )

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend=""):
        return None

    def getName(self):
        return "AVbebe"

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
        for art in _find_all(root, "article"):
            img = _first(art, "img")
            if img is None:
                continue
            a = _first(art, "a")
            if a is None:
                continue
            href = a.attrs.get("href", "")
            if not href or href in seen:
                continue
            h3 = _first(art, "h3")
            h5 = _first(art, "h5")
            title = ""
            for cand in (h3, h5):
                title = _text(cand)
                if title:
                    break
            if not title:
                # 標題連結（縮圖連結本身無文字）
                for link in _find_all(art, "a"):
                    title = _text(link)
                    if title:
                        break
            title = title or a.attrs.get("title", "")
            if not title:
                continue
            seen.add(href)
            date = _first(art, cls="jeg_meta_date")
            cat = _first(art, cls="jeg_post_category")
            remarks = _text(date)
            if cat is not None:
                remarks = (remarks + " " + _text(cat)).strip()
            pic = (img.attrs.get("data-src") or img.attrs.get("src") or "")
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
        slug = quote(tid, safe="/%")
        url = "%s/archives/category/%s/page/%d" % (self.HOST, slug, page)
        videos = self._list(self._get(url))
        return {"page": page, "pagecount": 9999, "limit": len(videos) or 20,
                "total": 999999, "list": videos, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 20, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        url = "%s/?s=%s" % (self.HOST, quote(key))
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
            "vod_play_from": "AVbebe",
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
        """詳情頁 FV Flowplayer 的 data-item JSON 內含 m3u8。"""
        html = self._get(detail_url)
        if not html:
            return ""
        match = re.search(r'data-item="([^"]+)"', html)
        if match:
            try:
                import html as html_lib
                data = json.loads(html_lib.unescape(match.group(1)))
                sources = data.get("sources") or []
                for src in sources:
                    src_url = src.get("src", "")
                    if src_url.endswith(".m3u8"):
                        return src_url
            except (ValueError, AttributeError):
                pass
        found = re.findall(r'https?://[^\s"\'<>\\]+?\.m3u8[^\s"\'<>\\]*', html)
        return found[0] if found else ""
