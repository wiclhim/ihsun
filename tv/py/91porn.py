# coding: utf-8
import re
import sys
import urllib.parse
import requests
import json
from pyquery import PyQuery as pq
import time

sys.path.append('..')
from base.spider import Spider

class Spider(Spider):
    def __init__(self):
        self.name = '91pron'
        # 定義主域名列表，按優先級排序，請求失敗時會自動輪詢嘗試下一個
        self.hosts = [
            'https://0708.fs708.com/',
            'https://a.91kp.net/',
            'https://91porn.com/'
        ]
        self.host = self.hosts[0]  # 默認使用第一個有效域名
        
        # 1. 選用 PC 端標準 Chrome 請求頭，配合防抓取 Cookie
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
            'Referer': self.host,
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'same-origin',
            'Sec-Fetch-User': '?1',
            'Upgrade-Insecure-Requests': '1'
        }
        
        # 2. 初始化 Session 對象（可自動跨請求保持/累計 Cookie）
        self.session = requests.Session()
        
        # 3. 設置基礎初始化 Cookie
        self.cookies = {
            'language': 'cn_CN', 
            'over18': '1',
            'CLIPSHARE': '1'
        }
        # 將基礎 Cookie 寫入 session，確保後續請求全局生效
        self.session.cookies.update(self.cookies)

        self.class_map = {
            '最新': 'watch',
            '91原創': 'ori',
            '當前最熱': 'hot',
            '本月最熱': 'top',
            '10分鐘以上': 'long',
            '20分鐘以上': 'longer',
            '本月收藏': 'tf',
            '最近加精': 'rf',
            '高清': 'hd',
            '每月最熱': 'top_m',
            '本月討論': 'md',
            '收藏最多': 'mf'
        }

    def getName(self):
        return self.name

    def init(self, extend=""):
        pass

    def isVideoFormat(self, url):
        return any(ext in (url or '').lower() for ext in ['.m3u8', '.mp4', '.ts'])

    def manualVideoCheck(self):
        return False

    def _abs_href(self, href):
        if not href:
            return ''
        if href.startswith('http'):
            return href
        if href.startswith('//'):
            return f"https:{href}"
        return f"{self.host.rstrip('/')}/{href.lstrip('/')}"

    def _parse_video_items(self, data):
        vlist = []
        seen_ids = set()
        
        # 1. 從最外層 BootStrap 網格容器入手匹配
        # 正常渲染卡片帶有 col-lg-3，而幹擾/混淆卡片帶有 col-lg-8
        containers = data('div[class*="col-xs-12"]').items()
        
        for container in containers:
            try:
                # 核心修復 1：嚴格判斷最外層容器的類名，跳過 col-lg-8 混淆卡片和廣告項
                container_class = (container.attr('class') or '').lower()
                if 'col-lg-8' in container_class or 'ad' in container_class or 'sponsor' in container_class:
                    continue

                # 在安全的容器內部尋找卡片內容
                item = container('.well.well-sm, .videos-text-align')
                if not item:
                    item = container

                # 必須包含有效的 view_video.php 視頻播放鏈接
                a_elem = item('a[href*="view_video.php"]')
                if not a_elem:
                    continue
                
                href = self._abs_href(a_elem.attr('href'))
                
                # 核心修復 2：真實視頻鏈接必須包含 viewkey 參數，排除純廣告跳轉/錯誤鏈接
                if not href or 'viewkey=' not in href:
                    continue
                
                # 提取 viewkey 作爲唯一標識進行嚴格排重
                vk_match = re.search(r'viewkey=([a-zA-Z0-9]+)', href)
                vk_id = vk_match.group(1) if vk_match else href
                
                if vk_id in seen_ids:
                    continue

                # 提取標題
                title_elem = item('span[class*="video-title"], .video-title')
                title = title_elem.text().strip()
                if not title:
                    title = a_elem.attr('title') or a_elem.text().strip()
                if not title or any(ad_kw in title.lower() for ad_kw in ['廣告', 'sponsor', '推廣', '贊助']):
                    continue

                # 提取封面圖片地址
                pic = ''
                img_elem = item('img')
                if img_elem:
                    pic = (
                        img_elem.attr('data-src') or 
                        img_elem.attr('data-original') or 
                        img_elem.attr('src') or ''
                    )
                
                # 兜底：處理背景圖形式的圖片
                if not pic:
                    style = item('.img-responsive, .video-img, div[style*="background"]').attr('style') or ''
                    if 'background' in style and 'url(' in style:
                        bg_m = re.search(r'url\([\'"]?([^\'"\)]+)[\'"]?\)', style)
                        if bg_m:
                            pic = bg_m.group(1)

                # 過濾佔位圖或空圖片
                if 'loading' in pic or 'blank' in pic or 'default' in pic:
                    pic = ''
                    
                pic = self._abs_href(pic) if pic else ''

                # 提取時長
                duration = item('.duration').text().strip() or '未知'

                seen_ids.add(vk_id)
                vlist.append({
                    'vod_id': href,
                    'vod_name': title,
                    'vod_pic': pic,
                    'vod_remarks': duration
                })
            except Exception:
                continue
                
        return vlist

    def _parse_pagecount(self, data):
        try:
            nums = [int(m.group(1)) for a in data('a').items() 
                    if (m := re.search(r'[?&]page=(\d+)', a.attr('href') or ''))]
            if nums:
                return max(nums)
            page_nums = [int(a.text().strip()) 
                         for a in data('.pagination li a, .pagingnav a').items() 
                         if a.text().strip().isdigit()]
            return max(page_nums) if page_nums else 1
        except:
            return 1

    def homeContent(self, filter):
        result = {'class': [{'type_name': k, 'type_id': v} for k, v in self.class_map.items()]}
        try:
            html = self._fetch(f"{self.host}index.php").text
            result['list'] = self._parse_video_items(pq(html))
        except:
            result['list'] = []
        return result

    def homeVideoContent(self):
        return []

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        try:
            if tid == 'top_m':
                url = f"{self.host}v.php?category=top&m=-1&viewtype=basic&page={pg}"
            else:
                url = f"{self.host}v.php?category={tid}&viewtype=basic&page={pg}"
                
            html = self._fetch(url).text
            data = pq(html)
            return {
                'list': self._parse_video_items(data),
                'page': pg,
                'pagecount': self._parse_pagecount(data),
                'limit': 24,
                'total': 999999
            }
        except:
            return {'list': [], 'page': pg, 'pagecount': 1, 'limit': 0, 'total': 0}

    def _extract_video_url_from_html(self, html):
        """正確匹配並解碼 strencode2 中的百分號編碼 URL"""
        if not html:
            return None

        # 1. 精準提取 strencode2("...") 裡面的字符串參數並解碼
        encode_matches = re.findall(r'strencode2\((?:["\'])(.*?)(?:["\'])\)', html)
        for enc_str in encode_matches:
            decoded_tag = urllib.parse.unquote(enc_str)
            if src_m := re.search(r"src=['\"]([^'\"]+)['\"]", decoded_tag, re.I):
                real_url = src_m.group(1).replace('&amp;', '&').strip()
                if self.isVideoFormat(real_url):
                    return self._abs_href(real_url)

        # 黑名單列表：過濾廣告視頻及相關域名
        ad_keywords = ['ad-i18n-dsp', 'kwai.net', 'googleads', 'popads', 'doubleclick', 'analytics', 'preview', 'cover']

        # 2. 備用邏輯：直接正則尋找完整的視頻播放 CDN 鏈接
        all_urls = re.findall(r'https?://[^\s"\'<>]+\.(?:mp4|m3u8)[^\s"\'<>]*', html, re.I)
        for url in all_urls:
            url_clean = url.replace('&amp;', '&').strip()
            if any(ad in url_clean.lower() for ad in ad_keywords):
                continue
            if any(kw in url_clean.lower() for kw in ['st=', 'key=', 'secure=', 'token=', 'cdn', 'get_file']):
                return url_clean

        # 3. 兜底提取第一個非廣告的鏈接
        for url in all_urls:
            url_clean = url.replace('&amp;', '&').strip()
            if not any(ad in url_clean.lower() for ad in ad_keywords):
                return url_clean

        return None

    def _extract_vid(self, text):
        patterns = [
            r'viewkey=([a-zA-Z0-9]+)',
            r'/viewvideo\.php\?.*viewkey=([a-zA-Z0-9]+)',
            r'VID["\']?\s*[:=]\s*["\']?([a-zA-Z0-9]+)',
            r'/ev\.php\?VID=([a-zA-Z0-9]+)'
        ]
        for pattern in patterns:
            if m := re.search(pattern, text):
                return m.group(1)
        return None

    def _get_ev_url(self, html, detail_url):
        if m := re.search(r'<textarea[^>]*>\s*(https?://[^<]+/ev\.php\?VID=[^<\s]+)', html, re.I):
            return m.group(1).strip()
        if matches := re.findall(r'(https?://[^"\'\s<>]+/ev\.php\?VID=[a-zA-Z0-9]+)', html, re.I):
            return matches[0]
        if vid := self._extract_vid(html) or self._extract_vid(detail_url):
            return f"{self.host}ev.php?VID={vid}"
        return None

    def detailContent(self, ids):
        if not ids or not ids[0]:
            return {'list': []}
        vod_id = ids[0].strip()
        detail_url = vod_id if vod_id.startswith('http') else f"{self.host.rstrip('/')}/{vod_id.lstrip('/')}"
        
        try:
            resp = self._fetch(detail_url)
            html = resp.text
        except:
            return {'list': []}

        video_url = self._extract_video_url_from_html(html)

        if not video_url:
            ev_url = self._get_ev_url(html, detail_url)
            if ev_url:
                try:
                    ev_resp = self._fetch(ev_url, headers={**self.headers, 'Referer': self.host}, timeout=10)
                    video_url = self._extract_video_url_from_html(ev_resp.text)
                except:
                    pass

        if not video_url:
            video_url = detail_url

        data = pq(html)
        title = data('title').text().strip().split('- 91porn')[0].strip() or '未知標題'
        pic = (data('meta[property="og:image"]').attr('content') or
               data('video#player_one').attr('poster') or
               data('.video-pic img, img.img-responsive').attr('src') or '')
        pic = self._abs_href(pic) if pic else ''
        
        director = '91'
        views = '未知'
        duration = '未知'
        
        if m_dur := re.search(r'\d{2}:\d{2}:\d{2}|\d{2}:\d{2}', html):
            duration = m_dur.group(0)
            
        main_box = data('div[class*="col-md-8"], .col-xs-12')
        for span in main_box.find('span.info').items():
            txt = span.text()
            if '熱度' in txt or '觀看' in txt:
                if m := re.search(r'[\d]+', span.parent().text().strip()):
                    views = m.group(0)

        remarks = f"{duration} | 觀看:{views}" if views != '未知' else duration
        
        return {'list': [{
            'vod_id': vod_id,
            'vod_name': title,
            'vod_pic': pic,
            'vod_play_from': '91Porn',
            'vod_play_url': f'高清${video_url}',
            'vod_director': director,
            'vod_remarks': remarks,
            'vod_content': title
        }]}

    def searchContent(self, key, quick, pg=1):
        pg = int(pg or 1)
        if not key or not key.strip():
            return {'list': [], 'page': pg, 'pagecount': 1, 'limit': 0, 'total': 0}
        try:
            encoded_key = urllib.parse.quote(key.strip())
            url = f"{self.host}search_result.php?search_id={encoded_key}&search_type=search_videos&min_duration=&page={pg}"
            
            html = self._fetch(url).text
            data = pq(html)
            vlist = self._parse_video_items(data)
            
            if not vlist:
                return {'list': [], 'page': pg, 'pagecount': 1, 'limit': 0, 'total': 0}
                
            return {
                'list': vlist,
                'page': pg,
                'pagecount': self._parse_pagecount(data) or (pg + 1),
                'limit': len(vlist),
                'total': 999999
            }
        except:
            return {'list': [], 'page': pg, 'pagecount': 1, 'limit': 0, 'total': 0}

    def playerContent(self, flag, id, vipFlags):
        headers = {
            'User-Agent': self.headers.get('User-Agent'),
            'Referer': f"{self.host.rstrip('/')}/"
        }
        return {
            'parse': 0 if self.isVideoFormat(id) else 1,
            'url': id,
            'header': headers
        }

    def localProxy(self, param):
        return [404, 'text/plain', '']

    def _fetch(self, url, params=None, headers=None, timeout=15):
        """核心改進：使用 self.session 來發起請求，自動保存和攜帶服務端返回的所有 Cookie"""
        req_headers = (headers or self.headers).copy()

        for host in self.hosts:
            target_url = url
            for old_host in self.hosts:
                if old_host in target_url:
                    target_url = target_url.replace(old_host, host)
                    break
            else:
                if not target_url.startswith('http'):
                    target_url = f"{host.rstrip('/')}/{target_url.lstrip('/')}"

            for attempt in range(2):
                try:
                    # 使用 self.session 代替單次 requests，保證動態 Cookie 繼承
                    resp = self.session.get(
                        target_url,
                        headers=req_headers,
                        timeout=timeout,
                        allow_redirects=True,
                        params=params or {},
                        verify=False
                    )
                    if resp.status_code == 200 and len(resp.text.strip()) > 0:
                        self.host = host
                        self.headers['Referer'] = self.host
                        resp.encoding = resp.apparent_encoding or 'utf-8'
                        return resp
                except Exception:
                    if attempt < 1:
                        time.sleep(0.5)

        return type('obj', (object,), {
            'text': '', 'status_code': 404, 'headers': {},
            'content': b'', 'url': url, 'json': lambda: {}
        })()
