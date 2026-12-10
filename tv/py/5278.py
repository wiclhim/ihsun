# -*- coding: utf-8 -*-
"""5278（我愛78論壇，5278.cc）的 TVBox py spider。

版型：Discuz 論壇。首頁／分類用 fid 瀑布流
`forum.php?mod=forumdisplay&fid={fid}&page={pg}`，列表 `#waterfall li`，
標題取 `a&&title`，圖片取帖子封面。
詳情是帖子頁，播放走帖子內嵌的 Player.php iframe
（player.hboav.com/v4/public/Player.php?key=…），內含 m3u8。
論壇搜尋需登入，本 spider 不提供搜尋（searchContent 回空列表）。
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
    HOST = "https://5278.cc"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Referer": HOST + "/",
    }
    CLASSES = (("23", "成人直播一區"), ("42", "性感影片區"))
    # fid=23 的 typeid 篩選（設定檔筛选数据原值）
    TYPEIDS_23 = (
        ("", "全部"), ("1109", "華語自拍"), ("1357", "亞洲自拍"),
        ("1359", "視訊直播"), ("1350", "日韓自拍"), ("1358", "偷拍盜攝"),
        ("31", "歐美自拍"), ("34", "日韓無碼"), ("431", "中文字幕"),
        ("50", "業餘素人"), ("55", "超美少女"), ("49", "女子校生"),
        ("61", "幼齒蘿莉"), ("48", "亂交群交"), ("62", "女大學生"),
        ("46", "企畫劇情"), ("44", "近親相姦"), ("43", "熟女人妻"),
        ("45", "中出內射"), ("42", "巨奶美乳"), ("41", "精選女優"),
        ("37", "癡女藝人"), ("36", "野外露出"), ("51", "凌辱拘束"),
        ("53", "顏面騎乘"), ("60", "家教老師"), ("59", "醫生護士"),
        ("58", "辦公ＯＬ"), ("57", "變態癡漢"), ("56", "噴汁潮吹"),
        ("52", "俏臀美尻"), ("47", "多片合輯"), ("39", "女女同女"),
        ("38", "ＳＭ虐待"), ("294", "戀癖口交"), ("54", "成人動畫"),
        ("33", "其他"),
    )
    # 置頂版規帖，列表中排除
    SKIP_TITLES = ("瀏覽器支援", "線上一區上傳影片版規", "線上直播區版規")

    def __init__(self):
        super().__init__()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend=""):
        return None

    def getName(self):
        return "5278"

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
        waterfall = _first(root, id="waterfall")
        if waterfall is None:
            return []
        items = []
        seen = set()
        for li in _find_all(waterfall, "li"):
            a = _first(li, "a")
            if a is None:
                continue
            href = a.attrs.get("href", "")
            if "thread-" not in href or href in seen:
                continue
            title = a.attrs.get("title", "") or _text(a)
            if not title:
                continue
            if any(skip in title for skip in self.SKIP_TITLES):
                continue
            seen.add(href)
            img = _first(li, "img")
            pic = img.attrs.get("src", "") if img is not None else ""
            auth = _first(li, cls="auth")
            remarks = _text(auth)
            items.append({
                "vod_id": urljoin(self.HOST + "/", href),
                "vod_name": title,
                "vod_pic": urljoin(self.HOST, pic),
                "vod_remarks": remarks,
            })
        return items

    def _forum_url(self, fid, page, typeid=""):
        if typeid:
            return ("%s/forum.php?mod=forumdisplay&fid=%s"
                    "&filter=typeid&typeid=%s&page=%d"
                    % (self.HOST, fid, typeid, page))
        return "%s/forum.php?mod=forumdisplay&fid=%s&page=%d" % (
            self.HOST, fid, page)

    def homeContent(self, filter):
        classes = [{"type_id": tid, "type_name": name}
                   for tid, name in self.CLASSES]
        filters = {
            "23": [{"key": "class", "name": "分類",
                    "value": [{"n": label, "v": value}
                              for value, label in self.TYPEIDS_23]}],
        }
        return {"class": classes, "filters": filters,
                "list": self._list(self._get(self._forum_url("23", 1))),
                "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._list(self._get(self._forum_url("23", 1))),
                "parse": 0, "jx": 0}

    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid or "23")
        if tid not in ("23", "42"):
            tid = "23"
        page = int(pg or 1)
        typeid = ""
        if isinstance(extend, dict):
            typeid = str(extend.get("class") or "")
        videos = self._list(self._get(self._forum_url(tid, page, typeid)))
        return {"page": page, "pagecount": 9999, "limit": len(videos) or 20,
                "total": 999999, "list": videos, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        # 論壇搜尋需登入，不提供搜尋
        return {"page": 1, "pagecount": 1, "limit": 20, "total": 0,
                "list": [], "parse": 0, "jx": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": [], "parse": 0, "jx": 0}
        url = str(ids[0])
        if not url.startswith("http"):
            url = urljoin(self.HOST + "/", url)
        html = self._get(url)
        if not html:
            return {"list": [], "parse": 0, "jx": 0}
        root = _parse(html)
        h1 = _first(root, "h1")
        title = _text(h1)
        return {"list": [{
            "vod_id": url,
            "vod_name": title,
            "vod_pic": "",
            "vod_play_from": "5278論壇",
            "vod_play_url": "播放$" + url,
        }], "parse": 0, "jx": 0}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "")
        if not url.startswith("http"):
            url = urljoin(self.HOST + "/", url)
        m3u8 = self._resolve_m3u8(url)
        if m3u8:
            return {"parse": 0, "playUrl": "", "url": m3u8,
                    "header": {"User-Agent": self.HEADERS["User-Agent"],
                               "Referer": url}}
        # 無 Player.php iframe 的帖子（純圖帖等）：交給 TVBox 嗅探
        return {"parse": 1, "playUrl": "", "url": url,
                "header": {"User-Agent": self.HEADERS["User-Agent"]}}

    def _resolve_m3u8(self, thread_url):
        """帖子頁 → Player.php iframe → 內含 m3u8。"""
        html = self._get(thread_url)
        if not html:
            return ""
        player_src = ""
        for frame in _find_all(_parse(html), "iframe"):
            src = frame.attrs.get("src", "")
            if "Player.php" in src:
                player_src = src
                break
        if not player_src:
            return ""
        if player_src.startswith("//"):
            player_url = "https:" + player_src
        elif player_src.startswith("http"):
            player_url = player_src
        else:
            player_url = urljoin("https://player.hboav.com/", player_src)
        try:
            resp = self.session.get(
                player_url, headers={"Referer": thread_url}, timeout=15)
        except requests.RequestException:
            return ""
        if resp.status_code != 200:
            return ""
        found = re.findall(r'https?://[^\s"\'<>\\]+?\.m3u8[^\s"\'<>\\]*',
                           resp.text)
        return found[0] if found else ""
