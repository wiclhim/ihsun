# -*- coding: utf-8 -*-
"""JustAV（justav.net）的 TVBox py spider。

版型：KVS，列表 `.list-videos .item`，標題 `a&&title`／`.title`，
圖片 `img&&data-original`，分類 `/{cateId}/{pg}/`。
站內搜尋不篩選關鍵字（`?s=` 與 `/search/?q=` 皆回最新列表），
故搜尋結果以標題含關鍵字在客戶端過濾。
詳情頁內嵌 get_file mp4：優先取播放器設定 video_url，退回 contentUrl，再取 v-acctoken 與影片 id 相符者（排除 event_reporting 追蹤連結）。
"""
import base64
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
    HOST = "https://justav.net"
    NAME = "JustAV"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Referer": HOST + "/",
    }
    CLASSES = (("latest-updates", "最新"),
               ("top-rated", "最受歡迎"),
               ("most-popular", "🔥熱門🔥"))
    SORTS = (("?sort_by=post_date", "最新"),
             ("?sort_by=video_viewed", "熱門"),
             ("?sort_by=rating", "最受歡迎"),
             ("?sort_by=duration", "時長"),
             ("?sort_by=most_commented", "評論"),
             ("?sort_by=most_favourited", "收藏"))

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
        for item in _find_all(root, cls="item"):
            if not item.has_cls("item"):
                continue
            a = _first(item, "a")
            if a is None:
                continue
            href = a.attrs.get("href", "")
            if not href or href in seen:
                continue
            title = a.attrs.get("title", "")
            if not title:
                title_el = _first(item, cls="title")
                title = _text(title_el) or _text(a)
            if not title:
                continue
            seen.add(href)
            img = _first(item, "img")
            pic = ""
            if img is not None:
                pic = (img.attrs.get("data-original")
                       or img.attrs.get("data-src")
                       or img.attrs.get("src") or "")
            dur = _first(item, cls="duration")
            views = _first(item, cls="views")
            remarks = _text(dur)
            if views is not None:
                remarks = (remarks + " 👁️" + _text(views)).strip()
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
        tid = str(tid or "latest-updates")
        valid = {t for t, _ in self.CLASSES}
        if tid not in valid:
            tid = "latest-updates"
        page = int(pg or 1)
        by = ""
        if isinstance(extend, dict):
            by = extend.get("by") or ""
        url = "%s/%s/%d/%s" % (self.HOST, tid, page, by)
        videos = self._list(self._get(url))
        return {"page": page, "pagecount": 9999, "limit": len(videos) or 20,
                "total": 999999, "list": videos, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        if not key:
            return {"page": 1, "pagecount": 1, "limit": 20, "total": 0,
                    "list": [], "parse": 0, "jx": 0}
        # 站內搜尋不篩選：先試正式搜尋表單目標，0 筆時退回 ?s=，再以標題過濾
        videos = self._list(self._get(
            "%s/search/?q=%s" % (self.HOST, quote(key))))
        if not videos:
            videos = self._list(self._get(
                "%s/?s=%s" % (self.HOST, quote(key))))
        filtered = [v for v in videos if key in v["vod_name"]]
        videos = filtered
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
            "vod_play_from": self.NAME,
            "vod_play_url": "播放$" + url,
        }], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "")
        if not url.startswith("http"):
            url = urljoin(self.HOST, url)
        mp4 = self._resolve_mp4(url)
        if mp4:
            # get_file 需攜帶造訪詳情頁時伺服器發的 Cookie（justav／雲老婆無 Cookie 回 403），
            # _resolve_mp4 已重抓詳情頁，session 內的 Cookie 是新鮮的
            header = {"User-Agent": self.HEADERS["User-Agent"],
                      "Referer": url}
            cookie = "; ".join("%s=%s" % (c.name, c.value)
                               for c in self.session.cookies)
            if cookie:
                header["Cookie"] = cookie
            return {"parse": 0, "playUrl": "", "url": mp4, "header": header}
        return {"parse": 1, "playUrl": "", "url": url,
                "header": {"User-Agent": self.HEADERS["User-Agent"]}}

    def _resolve_mp4(self, detail_url):
        """詳情頁 get_file mp4：優先取播放器設定 video_url（實測 206），
        退回 JSON-LD contentUrl，再取 v-acctoken 與影片 id 相符者。
        注意 event_reporting 追蹤連結的 token 也含影片 id，但回的是 GIF，
        必須排除。"""
        html = self._get(detail_url)
        if not html:
            return ""
        match = re.search(r"video_url:\s*'([^']+)'", html)
        if match and "/get_file/" in match.group(1):
            return match.group(1).replace("&amp;", "&")
        match = re.search(r'"contentUrl":\s*"([^"]+?\.mp4[^"]*)"', html)
        if match:
            return match.group(1)
        match = re.search(r"/video/(\d+)/", detail_url)
        vid = match.group(1) if match else ""
        found = re.findall(
            r'https?://[^\s"\'<>\\]+?\.mp4[^\s"\'<>\\]*', html)
        candidates = []
        for u in found:
            if "/get_file/" not in u or "preview" in u:
                continue
            if "event_reporting" in u:
                continue
            if u not in candidates:
                candidates.append(u)
        if not candidates:
            return ""
        for u in candidates:
            token = re.search(r"v-acctoken=([A-Za-z0-9_\-]+)", u)
            if token and vid:
                try:
                    raw = token.group(1)
                    raw += "=" * (-len(raw) % 4)
                    decoded = base64.urlsafe_b64decode(raw).decode(
                        "utf-8", "replace")
                    if decoded.split("|")[0] == vid:
                        return u
                except (ValueError, base64.binascii.Error):
                    continue
        return candidates[0]
