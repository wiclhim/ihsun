# -*- coding: utf-8 -*-
import base64
import json
import os
import re
import socket
import ssl
import struct
import urllib.parse
import requests

try:
    import urllib3
    urllib3.disable_warnings()
except Exception:
    pass

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    BASE_URL = "https://beeg.com"
    STORE_API = "https://store.externulls.com"
    THUMBS_API = "https://thumbs.externulls.com"
    VIDEO_API = "https://video.beeg.com"
    SEARCH_HOST = "search.externulls.com"
    PAGE_LIMIT = 24
    UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    HEADERS = {
        "User-Agent": UA,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Origin": BASE_URL,
        "Referer": BASE_URL + "/",
    }

    def __init__(self):
        super().__init__()
        self.name = "Beeg"
        self.last_error = ""
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)
        self._class_cache = None

    def init(self, extend="{}"):
        return None

    def getName(self):
        return self.name

    def homeContent(self, filter):
        data = self._fetch_tag_videos("index", 1)
        return {
            "class": self._classes(),
            "filters": {},
            "list": data or [self._diagnostic()],
            "parse": 0,
            "jx": 0,
        }

    def homeVideoContent(self):
        data = self._fetch_tag_videos("index", 1)
        return {"list": data or [self._diagnostic()]}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, self._to_int(pg, 1))
        slug = str(tid or "index").strip("/").lower() or "index"
        data = self._fetch_tag_videos(slug, page)
        if not data and page == 1:
            return {
                "page": page,
                "pagecount": page,
                "limit": self.PAGE_LIMIT,
                "total": 1,
                "list": [self._diagnostic()],
                "parse": 0,
                "jx": 0,
            }
        pagecount = page if len(data) < self.PAGE_LIMIT else page + 1
        return {
            "page": page,
            "pagecount": pagecount,
            "limit": self.PAGE_LIMIT,
            "total": 99999,
            "list": data,
            "parse": 0,
            "jx": 0,
        }

    def searchContent(self, key, quick, pg="1"):
        page = max(1, self._to_int(pg, 1))
        keyword = str(key or "").strip()
        if not keyword:
            return {"page": page, "pagecount": page, "limit": self.PAGE_LIMIT, "total": 0, "list": [], "parse": 0, "jx": 0}

        candidates = self._ws_search_slugs(keyword)
        alnum_slug = re.sub(r'[^a-z0-9]+', '', keyword.lower())
        dash_slug = re.sub(r'[^a-z0-9]+', '-', keyword.lower()).strip('-')
        for extra in (alnum_slug, dash_slug):
            if extra and extra not in candidates:
                candidates.append(extra)

        data = []
        for slug in candidates:
            data = self._fetch_tag_videos(slug, page)
            if data:
                break

        pagecount = page if len(data) < self.PAGE_LIMIT else page + 1
        return {
            "page": page,
            "pagecount": pagecount,
            "limit": self.PAGE_LIMIT,
            "total": 99999 if data else 0,
            "list": data,
            "parse": 0,
            "jx": 0,
        }

    def detailContent(self, ids):
        result = {"list": [], "parse": 0, "jx": 0}
        if not ids:
            return result
        raw = str(ids[0])
        if raw.startswith("__beeg_error__:"):
            error = urllib.parse.unquote(raw.split(":", 1)[1])
            return {
                "list": [{
                    "vod_id": raw,
                    "vod_name": "Beeg 連線狀態",
                    "vod_content": error,
                    "vod_play_from": "",
                    "vod_play_url": "",
                }],
                "parse": 0,
                "jx": 0,
            }

        fid = self._extract_fid(raw)
        if not fid:
            return result

        item = self._get_json(f"{self.STORE_API}/facts/file/{fid}")
        if not isinstance(item, dict) or not item.get("file"):
            return result

        file_info = item.get("file") or {}
        tags_raw = item.get("tags") or []
        all_tags = []
        actors = []
        for t in tags_raw:
            if not isinstance(t, dict):
                continue
            tg_name = self._clean(t.get("tg_name") or t.get("tg_slug") or "")
            if tg_name and tg_name not in all_tags:
                all_tags.append(tg_name)
                if t.get("is_person"):
                    actors.append(tg_name)

        name = self._pick_title(item, fid)
        thumb_offset = self._pick_thumb_offset(item)
        pic = f"{self.THUMBS_API}/videos/{fid}/{thumb_offset}.webp?size=720x405"
        remarks = self._format_remarks(file_info)
        story = self._pick_data_field(file_info, ("sf_story", "sf_desc"))
        type_name = ", ".join(all_tags)
        actor = ", ".join(actors) if actors else type_name
        content = story or (f"{name}（{type_name}）" if type_name else name)

        result["list"].append({
            "vod_id": fid,
            "vod_name": name,
            "vod_pic": pic,
            "type_name": type_name,
            "vod_year": "",
            "vod_area": "",
            "vod_remarks": remarks,
            "vod_actor": actor,
            "vod_director": "",
            "vod_content": content,
            "vod_play_from": "Beeg",
            "vod_play_url": "正片$" + fid,
        })
        return result

    def playerContent(self, flag, id, vipFlags):
        play_headers = {
            "User-Agent": self.UA,
            "Referer": self.BASE_URL + "/",
            "Origin": self.BASE_URL,
        }
        result = {"parse": 0, "playUrl": "", "url": id or "", "jx": 0, "header": play_headers}
        if not id:
            return result
        raw = str(id).strip()
        if ".m3u8" in raw or ".mp4" in raw:
            return result

        fid = self._extract_fid(raw)
        if not fid:
            result["parse"] = 1
            return result

        play_path = (self._get_text(f"{self.STORE_API}/video/play_url/{fid}") or "").strip().lstrip("/")
        if play_path and (".m3u8" in play_path or ".mp4" in play_path or "media=" in play_path):
            result["url"] = f"{self.VIDEO_API}/{play_path}"
            return result

        result["url"] = f"{self.BASE_URL}/{fid}"
        result["parse"] = 1
        return result

    def _classes(self):
        if self._class_cache:
            return self._class_cache
        self._class_cache = [
            {"type_id": "index", "type_name": "最新熱門"},
            {"type_id": "4k", "type_name": "4K 超清"},
            {"type_id": "1080p", "type_name": "1080P 高清"},
            {"type_id": "japanese", "type_name": "日本"},
            {"type_id": "asian", "type_name": "亞洲"},
            {"type_id": "amateur", "type_name": "素人"},
            {"type_id": "homemade", "type_name": "自拍"},
            {"type_id": "pov", "type_name": "第一視角"},
            {"type_id": "massage", "type_name": "按摩"},
            {"type_id": "cosplay", "type_name": "角色扮演"},
            {"type_id": "blonde", "type_name": "金髮"},
            {"type_id": "brunette", "type_name": "黑髮"},
            {"type_id": "latina", "type_name": "拉丁"},
            {"type_id": "milf", "type_name": "熟女"},
        ]
        return self._class_cache

    def _fetch_tag_videos(self, slug, page):
        offset = max(0, (page - 1) * self.PAGE_LIMIT)
        safe_slug = urllib.parse.quote(str(slug).strip("/").lower(), safe="")
        url = f"{self.STORE_API}/tag/videos/{safe_slug}?limit={self.PAGE_LIMIT}&offset={offset}"
        items = self._get_json(url)
        if not isinstance(items, list):
            return []
        return self._parse_items(items)

    def _parse_items(self, items):
        data, seen = [], set()
        for item in items or []:
            if not isinstance(item, dict):
                continue
            file_info = item.get("file") or {}
            fid = str(file_info.get("id") or "").strip()
            if not fid or fid in seen:
                continue
            seen.add(fid)
            name = self._pick_title(item, fid)
            thumb_offset = self._pick_thumb_offset(item)
            pic = f"{self.THUMBS_API}/videos/{fid}/{thumb_offset}.webp?size=480x270"
            remarks = self._format_remarks(file_info)
            data.append({
                "vod_id": fid,
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": remarks,
            })
        return data

    def _pick_data_field(self, file_info, columns):
        rows = file_info.get("data") or []
        for col in columns:
            for row in rows:
                if isinstance(row, dict) and row.get("cd_column") == col:
                    val = self._clean(row.get("cd_value") or "")
                    if val:
                        return val
        return ""

    def _pick_title(self, item, fid):
        file_info = item.get("file") or {}
        title = self._pick_data_field(file_info, ("sf_name",))
        if title:
            return title
        for row in file_info.get("data") or []:
            if isinstance(row, dict):
                val = self._clean(row.get("cd_value") or "")
                if val:
                    return val
        for tag in item.get("tags") or []:
            if isinstance(tag, dict):
                tg_name = self._clean(tag.get("tg_name") or tag.get("tg_slug") or "")
                if tg_name:
                    return f"{tg_name} #{fid}"
        return f"Beeg {fid}"

    def _pick_thumb_offset(self, item):
        for fact in item.get("fc_facts") or []:
            if isinstance(fact, dict):
                thumbs = fact.get("fc_thumbs") or []
                if thumbs:
                    return str(thumbs[0])
        return "0"

    def _format_remarks(self, file_info):
        parts = []
        height = self._to_int(file_info.get("fl_height"), 0)
        if height >= 2160:
            parts.append("4K")
        elif height >= 1080:
            parts.append("1080P")
        elif height >= 720:
            parts.append("720P")

        dur = self._to_int(file_info.get("fl_duration"), 0)
        if dur > 0:
            hours, rem = divmod(dur, 3600)
            mins, secs = divmod(rem, 60)
            if hours > 0:
                parts.append(f"{hours}:{mins:02d}:{secs:02d}")
            else:
                parts.append(f"{mins:02d}:{secs:02d}")
        return " ".join(parts)

    def _extract_fid(self, raw):
        s = str(raw or "").strip()
        if s.isdigit():
            return s
        m = re.search(r'(?:/-|/videos?/|/)(\d{6,})(?:[/?#]|$)', s)
        if m:
            return m.group(1)
        m = re.search(r'(\d{6,})', s)
        return m.group(1) if m else ""

    def _ws_search_slugs(self, keyword):
        slugs = []
        for verify_cert in (True, False):
            conn = None
            try:
                ctx = ssl.create_default_context() if verify_cert else ssl._create_unverified_context()
                raw = socket.create_connection((self.SEARCH_HOST, 443), timeout=8)
                conn = ctx.wrap_socket(raw, server_hostname=self.SEARCH_HOST)
                conn.settimeout(8)

                ws_key = base64.b64encode(os.urandom(16)).decode("ascii")
                req = (
                    "GET / HTTP/1.1\r\n"
                    f"Host: {self.SEARCH_HOST}\r\n"
                    "Upgrade: websocket\r\n"
                    "Connection: Upgrade\r\n"
                    f"Sec-WebSocket-Key: {ws_key}\r\n"
                    "Sec-WebSocket-Version: 13\r\n"
                    f"Origin: {self.BASE_URL}\r\n"
                    f"User-Agent: {self.UA}\r\n\r\n"
                )
                conn.sendall(req.encode("ascii"))

                resp = b""
                while b"\r\n\r\n" not in resp:
                    chunk = conn.recv(4096)
                    if not chunk:
                        break
                    resp += chunk
                head, buf = (resp.split(b"\r\n\r\n", 1) + [b""])[:2]
                if b"101" not in head.split(b"\r\n", 1)[0]:
                    continue

                payload = json.dumps({
                    "type": "search",
                    "ignore_stats": True,
                    "payload": {"Search_string": keyword, "offset": 0, "limit": 10},
                }).encode("utf-8")
                self._ws_send_frame(conn, 0x1, payload)

                msg_bytes = self._ws_recv_message(conn, buf)
                if msg_bytes:
                    items = json.loads(msg_bytes.decode("utf-8", errors="ignore"))
                    if isinstance(items, list):
                        for item in items:
                            if not isinstance(item, dict):
                                continue
                            slug = str(item.get("tg_slug") or "").strip().lower()
                            if slug and slug not in slugs:
                                slugs.append(slug)
                            if len(slugs) >= 5:
                                break
                return slugs
            except ssl.SSLError:
                continue
            except Exception:
                return slugs
            finally:
                if conn is not None:
                    try:
                        conn.close()
                    except Exception:
                        pass
        return slugs

    def _ws_send_frame(self, conn, opcode, payload):
        mask = os.urandom(4)
        n = len(payload)
        header = bytearray([0x80 | (opcode & 0x0F)])
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", n))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", n))
        header.extend(mask)
        masked = bytes(payload[i] ^ mask[i % 4] for i in range(n))
        conn.sendall(bytes(header) + masked)

    def _ws_recv_message(self, conn, init_buf):
        buf = init_buf

        def read_exact(k):
            nonlocal buf
            while len(buf) < k:
                chunk = conn.recv(4096)
                if not chunk:
                    raise EOFError()
                buf += chunk
            out, buf = buf[:k], buf[k:]
            return out

        chunks = []
        while True:
            b1, b2 = read_exact(2)
            fin = (b1 & 0x80) != 0
            opcode = b1 & 0x0F
            masked = (b2 & 0x80) != 0
            plen = b2 & 0x7F
            if plen == 126:
                plen = struct.unpack("!H", read_exact(2))[0]
            elif plen == 127:
                plen = struct.unpack("!Q", read_exact(8))[0]
            mask_key = read_exact(4) if masked else b""
            data = read_exact(plen) if plen > 0 else b""
            if masked:
                data = bytes(data[i] ^ mask_key[i % 4] for i in range(plen))

            if opcode == 0x8:
                break
            if opcode == 0x9:
                self._ws_send_frame(conn, 0xA, data)
                continue
            if opcode == 0xA:
                continue
            if opcode in (0x0, 0x1, 0x2):
                chunks.append(data)
                if fin:
                    return b"".join(chunks)
        return b""

    def _get_json(self, url):
        text = self._get_text(url)
        if not text:
            return None
        try:
            return json.loads(text)
        except Exception as exc:
            self.last_error = f"JSON 解析失敗: {type(exc).__name__}"
            return None

    def _get_text(self, url):
        try:
            r = self.session.get(url, headers=self.HEADERS, timeout=15, verify=False)
            r.encoding = "utf-8"
            if r.status_code < 400:
                if "Just a moment" in r.text or "cf-browser-verification" in r.text:
                    self.last_error = "HTTP %s Cloudflare" % r.status_code
                    return ""
                self.last_error = ""
                return r.text
            self.last_error = "HTTP %s" % r.status_code
        except requests.RequestException as exc:
            self.last_error = type(exc).__name__
        return ""

    def _diagnostic(self):
        error = self.last_error or "頁面解析失敗"
        return {
            "vod_id": "__beeg_error__:" + urllib.parse.quote(error, safe=""),
            "vod_name": "Beeg 暫無資料",
            "vod_pic": "",
            "vod_remarks": error,
        }

    def _clean(self, text):
        text = re.sub(r'<.*?>', '', str(text or ''))
        text = text.replace('&nbsp;', ' ').replace('&amp;', '&').replace('&#038;', '&').replace('&quot;', '"')
        return re.sub(r'\s+', ' ', text).strip()

    def _to_int(self, value, default=0):
        try:
            return int(value)
        except Exception:
            return default
