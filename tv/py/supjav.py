# -*- coding: utf-8 -*-
# SupJav 頻道（依 jable.py 的寫法：requests + 正則）
# 播放鏈：詳情頁 data-link -> lk1.supremejav.com/supjav.php?l=.. -> ?c=反轉(l) -> 解 p.a.c.k.e.d -> m3u8
import html as html_lib
import json
import re
import urllib.parse
import requests

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    BASE_URL = "https://supjav.com"
    FALLBACK_URLS = ["https://supjav.com"]
    LANG = "/zh"  # 官網中文頁提供中文清單與詳情標題
    PLAYER_HOST = "https://lk1.supremejav.com"
    UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    HEADERS = {
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Referer": BASE_URL + LANG + "/",
    }
    MAX_UNPACK_DICT = 20000

    def __init__(self):
        super().__init__()
        self.name = "SupJav"
        self.last_error = ""
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def init(self, extend="{}"):
        return None

    def getName(self):
        return self.name

    # ---------- 首頁 / 分類 / 搜尋 ----------
    def homeContent(self, filter):
        html = self._get(self._url(""))
        return {"class": self._classes(), "filters": {}, "list": self._parse_list(html) or [self._diagnostic()], "parse": 0, "jx": 0}

    def homeVideoContent(self):
        return {"list": self._parse_list(self._get(self._url(""))) or [self._diagnostic()]}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._to_int(pg, 1)
        path = str(tid or "popular").strip("/")
        url = self._url(path if page <= 1 else path + "/page/" + str(page))
        html = self._get(url)
        data = self._parse_list(html) or [self._diagnostic()]
        pagecount = self._max_page(html) or (page if len(data) < 10 else page + 1)
        return {"page": page, "pagecount": pagecount, "limit": 20, "total": 99999, "list": data, "parse": 0, "jx": 0}

    def searchContent(self, key, quick, pg="1"):
        page = self._to_int(pg, 1)
        q = urllib.parse.quote(str(key))
        path = "" if page <= 1 else "page/" + str(page)
        url = self._url(path) + "?s=" + q if page <= 1 else self._url(path) + "/?s=" + q
        data = self._parse_list(self._get(url)) or [self._diagnostic()]
        return {"page": page, "pagecount": page if len(data) < 10 else page + 1, "limit": 20, "total": 99999, "list": data, "parse": 0, "jx": 0}

    # ---------- 詳情 ----------
    def detailContent(self, ids):
        result = {"list": [], "parse": 0, "jx": 0}
        if not ids:
            return result
        raw = str(ids[0])
        if raw.startswith("__supjav_error__:"):
            error = urllib.parse.unquote(raw.split(":", 1)[1])
            opened = self._open_verify_dialog()
            hint = "已開啟驗證視窗。完成驗證後按返回鍵，回到頻道重新整理。" if opened else "無法在此版本的 OK 影視開啟內建驗證視窗。"
            return {"list": [{"vod_id": raw, "vod_name": "SupJav 連線狀態", "vod_content": error + "\n" + hint, "vod_play_from": "", "vod_play_url": ""}], "parse": 0, "jx": 0}
        url = raw if raw.startswith("http") else urllib.parse.urljoin(self.BASE_URL + "/", raw.lstrip("/"))
        html = self._get(url)
        if not html:
            return result
        name = self._clean(self._match(html, r'<h1[^>]*>(.*?)</h1>') or self._match(html, r'<title>(.*?)</title>'))
        pic = (
            self._match(html, r'<div[^>]+class=["\']post-meta[^>]*>\s*<img[^>]+src=["\']([^"\']+)["\']')
            or self._match(html, r'player-wrap[^>]+url\(([^)]+)\)')
        ).strip("'\" ")
        cat = self._extract_links_text(self._match(html, r'<p[^>]+class=["\']cat["\'][^>]*>(.*?)</p>'))
        maker = self._extract_links_text(self._match(html, r'Maker\s*:\s*</span>(.*?)</p>'))
        cast = self._extract_links_text(self._match(html, r'Cast\s*:\s*</span>(.*?)</p>'))
        tags = ",".join(
            t for t in (self._clean(x) for x in re.findall(r'<a[^>]+rel=["\']tag["\'][^>]*>(.*?)</a>', html, re.S | re.I)) if t
        )
        views = self._clean(self._match(html, r'<span[^>]+class=["\']views["\'][^>]*>(.*?)</span>'))
        play_items = []
        for tag, label in re.findall(r'(<a\b[^>]*>)(.*?)</a>', html, re.S | re.I):
            if not self._has_class(tag, "btn-server"):
                continue
            link = self._match(tag, r'data-link=["\']([^"\']+)["\']')
            srv_name = self._clean(label).replace("$", "").replace("#", "")
            if link and srv_name:
                play_items.append(srv_name + "$" + link)
        play = "#".join(play_items)
        result["list"].append({
            "vod_id": url,
            "vod_name": name,
            "vod_pic": urllib.parse.urljoin(self.BASE_URL + "/", pic) if pic else "",
            "type_name": cat or tags,
            "vod_year": "",
            "vod_area": "日本",
            "vod_remarks": views,
            "vod_actor": cast,
            "vod_director": maker,
            "vod_content": tags or name,
            "vod_play_from": "SupJav" if play else "",
            "vod_play_url": play,
        })
        return result

    # ---------- 播放 ----------
    def playerContent(self, flag, id, vipFlags):
        header = {"User-Agent": self.UA, "Referer": self.PLAYER_HOST + "/", "Origin": self.PLAYER_HOST}
        result = {"parse": 0, "playUrl": "", "url": "", "jx": 0, "header": header}
        if not id:
            return result
        sid = str(id).strip()
        if ".m3u8" in sid or ".mp4" in sid:
            result["url"] = sid
            return result
        try:
            m3u8, referer, origin, player_page = self._resolve(sid)
        except Exception:
            m3u8, referer, origin, player_page = "", "", "", ""
        if m3u8:
            result["url"] = m3u8
            result["header"] = {"User-Agent": self.UA, "Referer": referer, "Origin": origin}
        else:
            # 直連失敗時，讓 App 嗅探真正的播放器，而非只含 iframe 的轉址頁。
            result["url"] = player_page or self.PLAYER_HOST + "/supjav.php?l=" + urllib.parse.quote(sid, safe="") + "&bg=undefined"
            result["parse"] = 1
            result["header"] = {"User-Agent": self.UA, "Referer": self.PLAYER_HOST + "/" if player_page else self.BASE_URL + "/"}
        return result

    def _resolve(self, link):
        outer = self.PLAYER_HOST + "/supjav.php?l=" + urllib.parse.quote(link, safe="") + "&bg=undefined"
        page, outer_final = self._raw_get(outer, self.BASE_URL + "/")
        m = re.search(r"var\s+OLID\s*=\s*['\"]([0-9a-fA-F]+)['\"]", page)
        olid = (m.group(1) if m else link)[::-1]
        base_host = self._origin(outer_final) or self.PLAYER_HOST
        inner_url = base_host + "/supjav.php?c=" + urllib.parse.quote(olid, safe="")
        inner, inner_final = self._raw_get(inner_url, outer_final or outer)
        if not inner:
            return "", "", "", ""
        final_ref = inner_final or inner_url
        final_origin = self._origin(final_ref) or base_host
        referer_root = final_origin + "/"
        stream = self._stream_api(final_ref, final_origin)
        if stream:
            return stream, referer_root, final_origin, final_ref
        code = self._unpack(inner) + "\n" + inner
        for key in ("hls4", "hls3", "hls2", "hls1", "hls"):
            match = re.search(r'"%s"\s*:\s*"([^"]+)"' % key, code)
            if not match:
                continue
            candidate = urllib.parse.urljoin(final_ref, self._decode_js_url(match.group(1)))
            if self._valid_manifest(candidate, final_ref, final_origin):
                return candidate, referer_root, final_origin, final_ref
        m = re.search(r'(https?:\\?/\\?/[^"\'\s]+\.m3u8[^"\'\s]*)', code)
        if m:
            candidate = self._decode_js_url(m.group(1))
            if self._valid_manifest(candidate, final_ref, final_origin):
                return candidate, referer_root, final_origin, final_ref
        return "", "", "", final_ref

    def _valid_manifest(self, url, referer, origin):
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme != "https" or not parsed.netloc or not parsed.path.endswith((".m3u8", ".txt")):
            return False
        try:
            response = self.session.get(
                url,
                headers={"User-Agent": self.UA, "Referer": referer, "Origin": origin},
                timeout=10,
            )
            return response.status_code == 200 and response.text.lstrip().startswith("#EXTM3U")
        except requests.RequestException:
            return False

    def _stream_api(self, page_url, origin):
        path = urllib.parse.urlparse(page_url).path.rstrip("/")
        match = re.fullmatch(r"/e/([A-Za-z0-9_-]{6,64})", path)
        if not match or not origin.startswith("https://"):
            return ""
        try:
            response = self.session.post(
                origin + "/api/stream",
                json={"filecode": match.group(1), "device": "android", "codecs": []},
                headers={"User-Agent": self.UA, "Referer": page_url, "Origin": origin, "Accept": "application/json"},
                timeout=15,
            )
            if response.status_code >= 400:
                return ""
            stream = str(response.json().get("streaming_url") or "")
            parsed = urllib.parse.urlparse(stream)
            return stream if parsed.scheme == "https" and parsed.netloc and parsed.path.endswith((".m3u8", ".mp4")) else ""
        except (requests.RequestException, ValueError, TypeError):
            return ""

    def _decode_js_url(self, raw):
        if not raw:
            return ""
        try:
            return json.loads('"' + raw + '"')
        except Exception:
            text = raw.replace("\\/", "/")
            return re.sub(r'\\u([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1), 16)), text)

    def _unpack(self, html):
        pattern = re.compile(
            r"eval\(function\(p,a,c,k,e,d\)\{.*?\}\('((?:\\.|[^'\\])*)',\s*(\d+),\s*(\d+),\s*'((?:\\.|[^'\\])*)'\.split\('\|'\)",
            re.S,
        )
        digits = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        outputs = []
        for m in pattern.finditer(html or ""):
            p, a, c, raw_k = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
            if not (2 <= a <= len(digits)) or not (0 <= c <= self.MAX_UNPACK_DICT):
                continue
            k = self._unescape_js_str(raw_k).split("|")

            def enc(n, base=a):
                return (enc(n // base, base) if n >= base else "") + digits[n % base]

            table = {}
            for i in range(c - 1, -1, -1):
                key = enc(i)
                table[key] = k[i] if i < len(k) and k[i] else key
            p = self._unescape_js_str(p)
            outputs.append(re.sub(r"\b\w+\b", lambda x, t=table: t.get(x.group(0), x.group(0)), p))
        return "\n".join(outputs)

    def _unescape_js_str(self, s):
        return (s or "").replace("\\'", "'").replace('\\"', '"').replace("\\\\", "\\")

    # ---------- 解析 ----------
    def _classes(self):
        return [
            {"type_id": "popular", "type_name": "熱門"},
            {"type_id": "category/censored-jav", "type_name": "有碼"},
            {"type_id": "category/uncensored-jav", "type_name": "無碼"},
            {"type_id": "category/amateur", "type_name": "素人"},
            {"type_id": "category/chinese-subtitles", "type_name": "中文字幕"},
            {"type_id": "category/reducing-mosaic", "type_name": "減碼"},
            {"type_id": "category/english-subtitles", "type_name": "英文字幕"},
        ]

    def _parse_list(self, html):
        data, seen = [], set()
        blocks = re.split(r'<div[^>]+class=["\']post["\'][^>]*>', html or "", flags=re.I)[1:]
        for raw_item in blocks:
            meta_end = re.search(r'<div[^>]+class=["\']meta["\'][^>]*>[\s\S]*?</div>\s*</div>\s*</div>', raw_item, re.I)
            if meta_end:
                item = raw_item[:meta_end.end()]
            else:
                tail_stop = re.search(r'<div[^>]+class=["\'][^"\']*(?:pagination|footer)[^"\']*["\']|<footer\b|</body\b', raw_item, re.I)
                item = raw_item[:tail_stop.start()] if tail_stop else raw_item[:3000]
            href = self._match(item, r'<a[^>]+href=["\']((?:https?://[^"\']*)?/\d+\.html)["\']')
            if not href:
                continue
            full = urllib.parse.urljoin(self.BASE_URL + "/", href)
            if full in seen:
                continue
            name = self._clean(
                self._match(item, r'<h3[^>]*>\s*<a[^>]*>(.*?)</a>')
                or self._match(item, r'title=["\']([^"\']+)["\']')
            )
            img_tag = self._match(item, r'(<img\b[^>]*>)')
            pic = (
                self._match(img_tag, r'\sdata-original=["\']([^"\']+)["\']')
                or self._match(img_tag, r'\sdata-src=["\']([^"\']+)["\']')
                or self._match(img_tag, r'\ssrc=["\']([^"\']+)["\']')
            )
            if pic.startswith("data:"):
                pic = ""
            date = self._clean(self._match(item, r'<div[^>]+class=["\']meta["\'][^>]*>\s*([^<]+)'))
            views = self._clean(self._match(item, r'<span[^>]+class=["\']date["\'][^>]*>(.*?)</span>'))
            thumb_part = re.split(r'<div[^>]+class=["\']con["\']', item, maxsplit=1, flags=re.I)[0]
            tag4k = "4K " if self._has_class(thumb_part, "s4k") else ""
            if not name:
                continue
            seen.add(full)
            data.append({
                "vod_id": full,
                "vod_name": name,
                "vod_pic": urllib.parse.urljoin(self.BASE_URL + "/", pic) if pic else "",
                "vod_remarks": (tag4k + date + " " + views).strip(),
            })
        return data

    def _has_class(self, html_fragment, target):
        t = target.lower()
        for cls_val in re.findall(r'class=["\']([^"\']*)["\']', html_fragment or "", re.I):
            if t in cls_val.lower().split():
                return True
        return False

    def _max_page(self, html):
        pager = self._match(html, r'(<div[^>]+class=["\'][^"\']*pagination[^"\']*["\'][\s\S]*?</div>)')
        nums = [int(x) for x in re.findall(r'/page/(\d+)', pager or html or "")]
        return max(nums) if nums else 0

    def _extract_links_text(self, fragment):
        if not fragment:
            return ""
        links = [t for t in (self._clean(x) for x in re.findall(r'<a\b[^>]*>(.*?)</a>', fragment, re.S | re.I)) if t]
        return ", ".join(links) if links else self._clean(fragment)

    # ---------- 工具 ----------
    def _url(self, path):
        path = str(path or "").strip("/")
        return self.BASE_URL + self.LANG + "/" + path if path else self.BASE_URL + self.LANG + "/"

    def _origin(self, url):
        p = urllib.parse.urlparse(url or "")
        return (p.scheme + "://" + p.netloc) if p.scheme and p.netloc else ""

    def _blocked(self, text):
        return "Just a moment" in text or "cf-browser-verification" in text or "__cf_chl" in text

    def _get(self, url):
        p = urllib.parse.urlparse(url)
        cands = [url] + [h + p.path + ("?" + p.query if p.query else "") for h in self.FALLBACK_URLS if h not in url]
        errors = []
        headers = dict(self.HEADERS)
        headers.update(self._webview_headers())
        for real in cands:
            try:
                r = self.session.get(real, headers=headers, timeout=15)
                r.encoding = "utf-8"
                if r.status_code < 400 and not self._blocked(r.text):
                    self.last_error = ""
                    return r.text
                errors.append("HTTP %s%s" % (r.status_code, " Cloudflare" if self._blocked(r.text) else ""))
            except requests.RequestException as exc:
                errors.append(type(exc).__name__)
        self.last_error = "；".join(errors) or "無法取得網站頁面"
        if "Cookie" in headers:
            self.last_error += "（內建瀏覽器已驗證，程式仍被擋）"
        return ""

    def _diagnostic(self):
        error = self.last_error or "頁面解析失敗"
        return {"vod_id": "__supjav_error__:" + urllib.parse.quote(error, safe=""), "vod_name": "SupJav 暫無資料，點此開啟驗證", "vod_pic": "", "vod_remarks": error}

    def _webview_headers(self):
        """只使用同一支裝置內 WebView 的驗證，不儲存或公佈 Cookie。"""
        try:
            from java import jclass
            cookie = jclass("android.webkit.CookieManager").getInstance().getCookie(self.BASE_URL)
            if not cookie or "cf_clearance=" not in str(cookie):
                return {}
            context = jclass("android.app.ActivityThread").currentApplication()
            ua = jclass("android.webkit.WebSettings").getDefaultUserAgent(context)
            return {"Cookie": str(cookie), "User-Agent": str(ua)}
        except Exception:
            return {}

    def _open_verify_dialog(self):
        try:
            from java import jclass, dynamic_proxy
            Runnable = jclass("java.lang.Runnable")
            thread = jclass("android.app.ActivityThread").currentActivityThread()
            field = thread.getClass().getDeclaredField("mActivities")
            field.setAccessible(True)
            activity = None
            for record in field.get(thread).values().toArray():
                record_class = record.getClass()
                paused = record_class.getDeclaredField("paused")
                paused.setAccessible(True)
                if not paused.getBoolean(record):
                    active = record_class.getDeclaredField("activity")
                    active.setAccessible(True)
                    activity = active.get(record)
                    break
            if activity is None:
                return False

            class Show(dynamic_proxy(Runnable)):
                def __init__(self):
                    super().__init__()

                def run(self):
                    try:
                        dialog = jclass("android.app.Dialog")(activity)
                        webview = jclass("android.webkit.WebView")(activity)
                        settings = webview.getSettings()
                        settings.setJavaScriptEnabled(True)
                        settings.setDomStorageEnabled(True)
                        webview.setWebViewClient(jclass("android.webkit.WebViewClient")())
                        cookies = jclass("android.webkit.CookieManager").getInstance()
                        cookies.setAcceptCookie(True)
                        cookies.setAcceptThirdPartyCookies(webview, True)
                        dialog.setContentView(webview)
                        dialog.show()
                        window = dialog.getWindow()
                        if window:
                            window.setLayout(-1, -1)
                        webview.loadUrl(Spider.BASE_URL + "/")
                    except Exception:
                        pass

            activity.runOnUiThread(Show())
            return True
        except Exception:
            return False

    def _raw_get(self, url, referer):
        try:
            h = dict(self.HEADERS)
            h["Referer"] = referer
            r = self.session.get(url, headers=h, timeout=15)
            r.encoding = "utf-8"
            return (r.text, r.url) if r.status_code < 400 else ("", "")
        except Exception:
            return "", ""

    def _match(self, text, pattern):
        m = re.search(pattern, text or "", re.S | re.I)
        return m.group(1).strip() if m else ""

    def _clean(self, text):
        text = html_lib.unescape(re.sub(r'<.*?>', '', text or ''))
        return re.sub(r'\s+', ' ', text).strip()

    def _to_int(self, value, default=0):
        try:
            return int(value)
        except Exception:
            return default
