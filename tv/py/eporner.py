#author Kyle
import sys
import time
import json
import re
import urllib.parse
import requests
import html as html_lib
from base64 import b64decode, b64encode
sys.path.append('..')
from base.spider import Spider

class Spider(Spider):
    def init(self, extend=""):
        self.host = "https://www.eporner.com"
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Referer': self.host + '/',
            'Accept-Language': 'zh-TW,zh;q=0.9,en;q=0.8'
        }
        self.timeout = 15
        self.retries = 4
        self.cookies = {"EPRNS": "1"}

    def getName(self):
        return "EP澀"

    def isVideoFormat(self, url): 
        return True

    def manualVideoCheck(self): 
        return False

    def destroy(self): 
        pass

    def homeContent(self, filter):
        result = {}
        result['class'] = [
            {"type_id": "/cat/all/", "type_name": "最新"},
            {"type_id": "/best-videos/", "type_name": "最佳影片"},
            {"type_id": "/top-rated/", "type_name": "最高評分"},
            {"type_id": "/cat/4k-porn/", "type_name": "4K"},
        ]
        return result

    def homeVideoContent(self):
        result = {}
        videos = self._safe_api_search(query="all", page=1, order="latest", gay="0", per_page=20)
        if not videos:
            videos = self._html_list("/", 1)
        result['list'] = videos
        return result

    def categoryContent(self, tid, pg, filter, extend):
        result = {}
        params = self._map_tid_to_api(tid)
        videos = self._safe_api_search(page=int(pg), **params)
        if not videos:
            videos = self._html_list(tid, int(pg))
        result['list'] = videos
        result['page'] = pg
        result['pagecount'] = 9999
        result['limit'] = len(videos) or 20
        result['total'] = 999999
        return result

    def searchContent(self, key, quick, pg="1"):
        result = {}
        videos = self._safe_api_search(query=key or "all", page=int(pg), order="latest", gay="0")
        if not videos:
            videos = self._html_search(key or "all", int(pg))
        result['list'] = videos
        result['page'] = pg
        result['pagecount'] = 9999
        result['limit'] = len(videos) or 20
        result['total'] = 999999
        return result

    def detailContent(self, ids):
        result = {"list": []}
        if not ids:
            return result
        url = str(ids[0])
        if not url.startswith('http'): 
            url = self.host + url
        try:
            response = self.fetch(url, headers=self.headers)
        except requests.RequestException:
            return result
        if response.status_code >= 400:
            return result
        page = response.text
        title = self._meta_content(page, "property", "og:title").replace(' - EPORNER', '').strip()
        if not title:
            h1 = self._clean_html(self._match(page, r'<h1\b[^>]*>(.*?)</h1>'))
            title = re.sub(r"\s*(\d+\s*min.*)$", "", h1).strip() or "愛看影片"
        thumbnail = self._meta_content(page, "property", "og:image")
        desc_text = (self._meta_content(page, "name", "description")
                     or self._meta_content(page, "property", "og:description"))
        dur_match = re.search(r"Duration:\s*([0-9:]+)", desc_text)
        duration = dur_match.group(1) if dur_match else ""
        play_url = "#".join(
            label + "$" + self.e64(url + "|" + quality)
            for label, quality in (("最高至1080P", "1080"), ("HLS自動", "hls"), ("720P", "720"), ("480P", "480"))
        )
        vod = {
            "vod_id": url,
            "vod_name": title,
            "vod_pic": thumbnail,
            "vod_remarks": duration,
            "vod_content": desc_text.strip(),
            "vod_play_from": "書生玩剣ⁱ·*₁＇",
            "vod_play_url": play_url
        }
        result['list'] = [vod]
        return result

    def _meta_content(self, page, attribute, expected):
        for tag in re.findall(r'<meta\b[^>]*>', page or '', re.I | re.S):
            attrs = dict((key.lower(), html_lib.unescape(value)) for key, value in
                         re.findall(r'([\w:-]+)\s*=\s*["\'](.*?)["\']', tag, re.S))
            if attrs.get(attribute) == expected:
                return attrs.get('content', '')
        return ''

    def _match(self, page, pattern):
        match = re.search(pattern, page or '', re.I | re.S)
        return match.group(1) if match else ''

    def _clean_html(self, value):
        return html_lib.unescape(re.sub(r'<[^>]+>', '', value or '')).strip()

    def playerContent(self, flag, id, vipFlags):
        result = {"parse": 0, "url": ""}
        try:
            decoded = self.d64(id)
        except Exception:
            return result
        url, _, quality = decoded.partition("|")
        quality = quality or "1080"  # 舊版收藏的單一播放 ID 最高選到 1080P。
        if not url.startswith('http'):
            url = self.host + url
        try:
            page = self.fetch(url, headers=self.headers)
            match = re.search(
                r"vid\s*=\s*['\"]([^'\"]+)['\"];\s*[\w*.]+hash\s*=\s*['\"]([\da-f]{32})",
                page.text,
            )
            if not match:
                raise ValueError("找不到影片播放參數")
            vid, hash_val = match.groups()
            hash_code = ''.join(self.encode_base_n(int(hash_val[i:i + 8], 16), 36) for i in range(0, 32, 8))
            xhr_url = f"{self.host}/xhr/video/{vid}?" + urllib.parse.urlencode({
                "hash": hash_code, "device": "generic", "domain": "www.eporner.com",
                "fallback": "false", "embed": "false", "supportedFormats": "mp4,hls",
            })
            xhr_headers = {**self.headers, 'Referer': url, 'X-Requested-With': 'XMLHttpRequest',
                           'Accept': 'application/json, text/javascript, */*; q=0.01'}
            data = self.fetch(xhr_url, headers=xhr_headers).json()
            if not data.get("available", True):
                raise ValueError("影片來源暫不可用")
            blocks = data.get("sources") or {}
            mp4 = blocks.get("mp4") or {}
            hls = blocks.get("hls") or {}
            final_url = self._select_stream(mp4, hls, quality)
            if final_url:
                result["url"] = final_url
                result["header"] = {
                    'User-Agent': self.headers['User-Agent'], 'Referer': url,
                    'Origin': self.host, 'Accept': '*/*',
                }
        except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
            pass
        if not result["url"]:
            result.update({"parse": 1, "url": url, "header": {"User-Agent": self.headers['User-Agent']}})
        return result

    def _select_stream(self, mp4, hls, quality):
        hls_url = ""
        if isinstance(hls, dict):
            auto = hls.get("auto") or {}
            if isinstance(auto, dict):
                hls_url = auto.get("src") or ""
        elif isinstance(hls, list) and hls and isinstance(hls[0], dict):
            hls_url = hls[0].get("src") or ""
        if quality == "hls" and hls_url:
            return hls_url
        entries = []
        for label, source in (mp4.items() if isinstance(mp4, dict) else []):
            match = re.match(r"(\d+)p", label)
            if match and isinstance(source, dict) and source.get("src"):
                entries.append((int(match.group(1)), source["src"]))
        if not entries:
            return hls_url
        target = int(quality) if quality in ("480", "720", "1080") else 1080
        lower = [entry for entry in entries if entry[0] <= target]
        if not lower and hls_url:
            return hls_url
        return max(lower or entries, key=lambda entry: entry[0] if lower else -entry[0])[1]

    def encode_base_n(self, num, n, table=None):
        FULL_TABLE = '0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'
        if not table:
            table = FULL_TABLE[:n]
        if n > len(table):
            raise ValueError('base %d exceeds table length %d' % (n, len(table)))
        if num == 0:
            return table[0]
        ret = ''
        while num:
            ret = table[num % n] + ret
            num = num // n
        return ret

    def e64(self, text):
        return b64encode(text.encode()).decode()

    def d64(self, encoded_text):
        return b64decode(encoded_text.encode()).decode()

    def html(self, content):
        from lxml import etree
        return etree.HTML(content)

    def _is_age_gate(self, text):
        return bool(text) and ('agegate' in text or 'Verify your age to continue' in text)

    def fetch(self, url, headers=None, timeout=None):
        if headers is None:
            headers = self.headers
        if timeout is None:
            timeout = self.timeout
        last_resp = None
        for attempt in range(self.retries + 1):
            try:
                resp = requests.get(url, headers=headers, timeout=timeout, cookies=getattr(self, 'cookies', None))
                resp.encoding = 'utf-8'
                last_resp = resp
                # 站方會隨機回年齡驗證頁（200 但內容是 age gate）或 429，
                # 遇到就重試，不要把驗證頁當成正常內容回傳。
                if resp.status_code == 429 or self._is_age_gate(resp.text):
                    if attempt < self.retries:
                        time.sleep(1.0 * (attempt + 1))
                        continue
                return resp
            except requests.RequestException:
                if attempt == self.retries:
                    raise
            time.sleep(0.5 * (attempt + 1))
        return last_resp

    def _safe_api_search(self, **kwargs):
        try:
            return self._api_search(**kwargs)
        except Exception:
            return []

    def _html_list(self, path, pg):
        path = (path or '/').strip()
        if not path.startswith('/'):
            path = '/' + path
        if not path.endswith('/'):
            path += '/'
        if pg and int(pg) > 1:
            path = path + str(int(pg)) + '/'
        try:
            resp = self.fetch(self.host + path, headers=self.headers)
        except requests.RequestException:
            return []
        if resp is None or resp.status_code >= 400 or self._is_age_gate(resp.text):
            return []
        return self._parse_video_list(self.html(resp.text))

    def _html_search(self, key, pg):
        q = urllib.parse.quote(str(key).strip())
        if pg and int(pg) > 1:
            path = '/tag/%s/%d/' % (q, int(pg))
        else:
            path = '/search/%s/' % q
        try:
            resp = self.fetch(self.host + path, headers=self.headers)
        except requests.RequestException:
            return []
        if resp is None or resp.status_code >= 400 or self._is_age_gate(resp.text):
            return []
        return self._parse_video_list(self.html(resp.text))

    def _parse_video_list(self, root):
        videos = []
        items = root.xpath('//div[contains(@class, "mb") and @data-id]')
        for item in items:
            link = item.xpath('.//a[contains(@href, "/video-")]/@href')
            if not link: 
                continue
            vod_id = self.host + link[0]
            title = "".join(item.xpath('.//p[contains(@class, "mbtit")]//text()')).strip()
            img = item.xpath('.//img/@src')
            thumbnail = img[0] if img else ""
            duration = "".join(item.xpath('.//span[contains(@class,"mbtim")]/text()')).strip()
            videos.append({
                "vod_id": vod_id,
                "vod_name": title or "愛看AV",
                "vod_pic": thumbnail,
                "vod_remarks": duration
            })
        return videos

    def _map_tid_to_api(self, tid: str):
        params = {"query": "all", "order": "latest", "gay": "0", "per_page": 30}
        t = (tid or '').strip('/').lower()
        if t.startswith('best-videos'):
            params["order"] = "most-popular"
        elif t.startswith('top-rated'):
            params["order"] = "top-rated"
        elif t.startswith('cat/4k-porn'):
            params["query"] = "4k"
        elif t.startswith('cat/gay'):
            params["gay"] = "2"
            params["order"] = "latest"
        else:
            params["gay"] = "0"
        return params

    def _api_search(self, query="all", page=1, order="latest", gay="0", per_page=30, thumbsize="medium"):
        base = f"{self.host}/api/v2/video/search/"
        q = {
            "query": query,
            "per_page": per_page,
            "page": page,
            "thumbsize": thumbsize,
            "order": order,
            "format": "json"
        }
        if gay is not None:
            q["gay"] = gay
        url = base + "?" + urllib.parse.urlencode(q)
        r = self.fetch(url, headers={**self.headers, 'X-Requested-With': 'XMLHttpRequest'})
        data = json.loads(r.text)
        return self._parse_api_list(data)

    def _parse_api_list(self, data: dict):
        videos = []
        for v in (data or {}).get('videos', []):
            vurl = v.get('url') or ''
            title = v.get('title') or ''
            thumb = (v.get('default_thumb') or {}).get('src') or ''
            remarks = v.get('length_min') or ''
            videos.append({
                "vod_id": vurl if vurl.startswith('http') else (self.host + vurl),
                "vod_name": title or "愛看AV",
                "vod_pic": thumb,
                "vod_remarks": remarks
            })
        return videos
