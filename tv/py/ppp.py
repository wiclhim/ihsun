# -*- coding: utf-8 -*-
"""
作者：飛魚
ppp.porn 爬蟲 (XYQHiker 規則轉換 Python 適配版)
適配殼子: PeekPro(羊殼) / TVBox / 影視殼 / 貓影視
"""
import sys
import re
import json
import requests
import urllib3
import time
import html
from urllib.parse import quote, urljoin, unquote

urllib3.disable_warnings()
sys.path.append('..')
from base.spider import Spider as BaseSpider


class Spider(BaseSpider):
    host = 'https://ppp.porn'
    session = requests.Session()
    _debug = True
    _categories = []

    # 廣告過濾詞與域名黑名單
    AD_TITLE_FILTER = ['廣告', '推廣', 'APP', '下載', '註冊', '菠菜', '博彩', '棋牌']
    AD_DOMAIN_FILTER = ['doubleclick', 'adservice', 'adsystem', 'adnxs', 'casalemedia', 'fluxtrck']

    def _log(self, msg):
        if self._debug:
            print(f'[ppp.porn] {msg}')

    def getName(self):
        return 'PPP-Porn'

    def isVideoFormat(self, url):
        return url and ('.m3u8' in url or '.mp4' in url or '.ts' in url)

    def manualVideoCheck(self):
        return False

    def destroy(self):
        if hasattr(self, 'session'):
            try:
                self.session.close()
            except:
                pass
            self.session = None

    # ---------- 清洗文本與 HTML 實體 (解決字符亂碼/轉義問題) ----------
    def _clean_text(self, text):
        if not text:
            return ''
        clean = re.sub(r'<[^>]+>', '', text)
        clean = re.sub(r'&#(\d+);', lambda m: chr(int(m.group(1))), clean)
        clean = re.sub(r'&#x([0-9a-fA-F]+);', lambda m: chr(int(m.group(1), 16)), clean)
        clean = html.unescape(clean)
        clean = html.unescape(clean)
        clean = re.sub(r'\s+', ' ', clean).strip()
        return clean

    def _get_headers(self, referer=None):
        return {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Referer': referer or self.host + '/'
        }

    def _fetch(self, url, referer=None, retries=2):
        for attempt in range(retries):
            try:
                if attempt > 0:
                    time.sleep(1)
                r = self.session.get(url, headers=self._get_headers(referer), timeout=(10, 15), verify=False)
                r.encoding = 'utf-8'
                if r.status_code == 200:
                    return r.text
            except Exception as e:
                self._log(f'請求異常 {e} -> {url}')
                continue
        return ''

    # ---------- 初始化與分類/篩選 ----------
    def init(self, extend=''):
        self._log('正在初始化...')
        self.session = requests.Session()
        self._categories = [
            {'type_id': 'new', 'type_name': '最新'},
            {'type_id': 'hot', 'type_name': '🔥熱門🔥'},
            {'type_id': 'categories/china-av', 'type_name': '系列'},
            {'type_id': 'categories/china', 'type_name': '地區'},
            {'type_id': 'categories/cosplay', 'type_name': '主題'},
            {'type_id': 'categories/office-lady', 'type_name': '衣着'}
        ]

    def _get_filters(self):
        return {
            "categories/china-av": [
                {"key": "cateId", "name": "系列", "value": [
                    {"v": "categories/china-av", "n": "中國AV"},
                    {"v": "categories/japan-producer", "n": "日本片商"},
                    {"v": "categories/amateur", "n": "素人自拍"}
                ]}
            ],
            "categories/china": [
                {"key": "cateId", "name": "地區", "value": [
                    {"v": "categories/china", "n": "中國"},
                    {"v": "categories/taiwan", "n": "臺灣"},
                    {"v": "categories/japan", "n": "日本"},
                    {"v": "categories/se-asia", "n": "東南亞"},
                    {"v": "categories/korea", "n": "韓國"},
                    {"v": "categories/hongkong", "n": "香港"}
                ]}
            ],
            "categories/cosplay": [
                {"key": "cateId", "name": "主題", "value": [
                    {"v": "categories/cosplay", "n": "Cosplay"},
                    {"v": "categories/streamer", "n": "主播"},
                    {"v": "categories/first-person-pov", "n": "主觀視角"},
                    {"v": "categories/bdsm", "n": "凌辱"},
                    {"v": "categories/drama", "n": "劇情"},
                    {"v": "categories/threesome", "n": "多P"},
                    {"v": "categories/91-tanhua", "n": "探花"},
                    {"v": "categories/leaked", "n": "流出"},
                    {"v": "categories/uncensored", "n": "無碼"},
                    {"v": "categories/lesbian", "n": "百合"},
                    {"v": "categories/exhibitionists", "n": "野外露出"}
                ]}
            ],
            "categories/office-lady": [
                {"key": "cateId", "name": "衣着", "value": [
                    {"v": "categories/office-lady", "n": "OL"},
                    {"v": "categories/acg", "n": "動漫"},
                    {"v": "categories/costume", "n": "古裝"},
                    {"v": "categories/maid", "n": "女僕"},
                    {"v": "categories/student", "n": "學生"},
                    {"v": "categories/cheongsam", "n": "旗袍"},
                    {"v": "categories/kemonomimi", "n": "獸耳"},
                    {"v": "categories/yoga-pants", "n": "瑜伽褲"},
                    {"v": "categories/dolfin-shorts", "n": "真理褲"},
                    {"v": "categories/flight-attendant", "n": "空姐"},
                    {"v": "categories/pantyhose", "n": "絲襪"},
                    {"v": "categories/nurse", "n": "護士"},
                    {"v": "categories/knee-socks", "n": "過膝襪"}
                ]}
            ]
        }

    # ---------- 解析網頁 HTML 卡片列表 ----------
    def _parse_item_list(self, html_str, is_home=False):
        items = []
        if not html_str:
            return items

        # 1. 截取卡片包含區域
        if is_home:
            container_match = re.search(r'class="[^"]*max-width-lg[^"]*"[^>]*>(.*?)(?=<footer|</body>|$)', html_str, re.S)
        else:
            container_match = re.search(r'class="[^"]*padding-bottom-md[^"]*"[^>]*>(.*?)(?=<footer|</body>|$)', html_str, re.S)
        
        target_html = container_match.group(1) if container_match else html_str

        # 2. 提取原始視頻卡片塊 (.item)
        raw_blocks = re.findall(r'<div[^>]+class="[^"]*item[^"]*"[^>]*>(.*?)(?=<div[^>]+class="[^"]*item[^"]*"|$)', target_html, re.S)

        # 3. 拆分卡片內嵌套的 end-sc 隱藏層廣告
        sub_blocks = []
        for b in raw_blocks:
            if 'end-sc' in b:
                parts = re.split(r'<style>\s*\.end-sc\s*~\s*\*[^}]*</style>', b)
                sub_blocks.extend(parts)
            else:
                sub_blocks.append(b)

        # 4. 解析每個獨立卡片
        for block in sub_blocks:
            link_match = re.search(r'<a[^>]+href="([^"]+)"[^>]*>', block)
            title_match = re.search(r'<h4[^>]*>(.*?)</h4>', block, re.S)

            if not link_match or not title_match:
                continue

            href = link_match.group(1).strip()
            title = self._clean_text(title_match.group(1))

            # --- 過濾規則 1：必須包含 /v/ 或爲內部相對路徑，排除外鏈廣告 ---
            if not href.startswith('/v/') and not ('ppp.porn/v/' in href):
                continue

            # --- 過濾規則 2：精準提取 figcaption 時長，爲 AD 時過濾 ---
            duration_match = re.search(r'class="[^"]*card-video__duration[^"]*"[^>]*>(.*?)</figcaption>', block, re.S)
            duration_text = self._clean_text(duration_match.group(1)) if duration_match else ''
            if duration_text.upper() == 'AD' or 'AD' in duration_text.upper():
                continue

            # --- 過濾規則 3：標題黑名單 ---
            if any(k in title for k in self.AD_TITLE_FILTER):
                continue

            # 封面圖提取
            img_match = re.search(r'<img[^>]+data-src="([^"]*)"', block)
            if not img_match:
                img_match = re.search(r'<img[^>]+src="([^"]*)"', block)
            img = img_match.group(1) if img_match else ''
            if img and not img.startswith('http'):
                img = urljoin(self.host, img)

            # --- 準確解析副標題 (⏱️時長 👁️觀看量 ❤️點贊數) ---
            remarks_parts = []

            if duration_text:
                remarks_parts.append(f"⏱️{duration_text}")

            nums_raw = re.findall(r'<span[^>]+class="num"[^>]*>(.*?)</span>', block, re.S)
            nums = [self._clean_text(n) for n in nums_raw if self._clean_text(n)]

            if len(nums) >= 2:
                remarks_parts.append(f"👁️{nums[0]}")
                remarks_parts.append(f"❤️{nums[1]}")
            elif len(nums) == 1:
                remarks_parts.append(f"👁️{nums[0]}")
            else:
                stat_match = re.search(r'(\d+(?:\.\d+)?[kmKM]?)\s*觀看', block)
                if stat_match:
                    remarks_parts.append(f"👁️{stat_match.group(1)}")

            remarks = ' '.join(remarks_parts)
            vod_id = href.lstrip('/')

            items.append({
                'vod_id': str(vod_id),
                'vod_name': str(title),
                'vod_pic': str(img),
                'vod_remarks': str(remarks)
            })

        return items

    # ---------- 首頁數據 ----------
    def homeContent(self, filter=False):
        try:
            if not self._categories:
                self.init()
            html_str = self._fetch(self.host)
            items = self._parse_item_list(html_str, is_home=True)
            res = {
                'class': self._categories,
                'list': items[:20]
            }
            if filter:
                res['filters'] = self._get_filters()
            return res
        except Exception as e:
            self._log(f'homeContent 異常: {e}')
            return {'class': [], 'list': []}

    def homeVideoContent(self):
        html_str = self._fetch(self.host)
        return {'list': self._parse_item_list(html_str, is_home=True)[:20]}

    # ---------- 分類列表 ----------
    def categoryContent(self, tid, pg, filter=False, extend=None):
        try:
            page = int(pg) if pg else 1
            cate_id = tid

            if extend and isinstance(extend, dict) and 'cateId' in extend:
                cate_id = extend['cateId']

            if cate_id in ('new', 'hot'):
                url = f"{self.host}/{cate_id}/{page}/" if page > 1 else f"{self.host}/{cate_id}/"
            else:
                url = f"{self.host}/{cate_id}/{page}/"

            html_str = self._fetch(url)
            items = self._parse_item_list(html_str, is_home=False)

            total_pages = page + 1 if len(items) >= 10 else page

            return {
                'list': items,
                'page': page,
                'pagecount': total_pages,
                'limit': 20,
                'total': 999
            }
        except Exception as e:
            self._log(f'categoryContent 異常: {e}')
            return {'list': [], 'page': int(pg) if pg else 1, 'pagecount': 1}

    # ---------- 播放直鏈提取算法 ----------
    def _parse_real_video_url(self, html_str, page_url):
        if not html_str:
            return ''

        stream_match = re.search(r"var\s+stream\s*=\s*['\"]([^'\"]+\.m3u8[^'\"]*)['\"]", html_str)
        if stream_match:
            real_url = stream_match.group(1).replace('\\/', '/')
            return urljoin(page_url, real_url)

        source_match = re.findall(r'<(?:source|video)[^>]+src=["\']([^"\']+)["\']', html_str, re.I)
        for src in source_match:
            src = unquote(src).replace('\\/', '/')
            if '.m3u8' in src or '.mp4' in src:
                return urljoin(page_url, src)

        js_urls = re.findall(r'["\'](https?://[^\s"\'<>]+\.(?:m3u8|mp4)[^\s"\' architectural]*)["\']', html_str)
        for u in js_urls:
            u = u.replace('\\/', '/')
            if not any(ad in u.lower() for ad in self.AD_DOMAIN_FILTER):
                return u

        iframe_match = re.findall(r'<iframe[^>]+src=["\']([^"\']+)["\']', html_str, re.I)
        for iframe_src in iframe_match:
            iframe_url = urljoin(page_url, iframe_src)
            if '.m3u8' in iframe_url or '.mp4' in iframe_url:
                return iframe_url
            
            iframe_html = self._fetch(iframe_url, referer=page_url)
            if iframe_html:
                sub_url = self._parse_real_video_url(iframe_html, iframe_url)
                if sub_url:
                    return sub_url

        return ''

    # ---------- 【重構強化版】詳情頁數據解析 ----------
    def detailContent(self, ids):
        try:
            vod_id = ids[0] if isinstance(ids, list) else ids
            clean_id = vod_id.lstrip('/')
            url = f"{self.host}/{clean_id}" if not clean_id.startswith('http') else clean_id

            html_str = self._fetch(url)

            if not html_str:
                return {'list': [{'vod_id': str(vod_id), 'vod_name': '加載失敗', 'vod_play_from': '手動嗅探', 'vod_play_url': f'正片${url}'}]}

            # 1. 解析標題
            title_m = re.search(r'<h1[^>]*>(.*?)</h1>', html_str, re.S)
            if title_m:
                title = self._clean_text(title_m.group(1))
            else:
                meta_title = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]+)"', html_str)
                title = self._clean_text(meta_title.group(1)) if meta_title else '視頻詳情'

            # 2. 解析封面圖
            cover_m = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', html_str)
            cover = cover_m.group(1) if cover_m else ''

            # 3. 解析【地區】(從 /categories/taiwan/ 或 video:tag 匹配)
            area_list = ['臺灣', '中國', '日本', '東南亞', '韓國', '香港']
            vod_area = ""
            for area in area_list:
                if f'content="{area}"' in html_str or f'>{area}</a>' in html_str:
                    vod_area = area
                    break

            # 4. 解析【演員/模特】(從 /s/模特名/ 鏈接提取，如“斑斑”)
            actor_m = re.findall(r'<a[^>]+href=["\']/s/([^/"]+)/?["\'][^>]*>(.*?)</a>', html_str, re.S)
            actors = [self._clean_text(a[1]) for a in actor_m if self._clean_text(a[1])]
            vod_actor = " / ".join(list(set(actors))) if actors else "未知"

            # 5. 解析【類型/標籤】
            tags = re.findall(r'<a[^>]+href=["\']/categories/[^"]+["\'][^>]*>(.*?)</a>', html_str, re.S)
            clean_tags = [self._clean_text(t) for t in tags if self._clean_text(t) and self._clean_text(t) != vod_area]
            vod_type = " / ".join(list(set(clean_tags))) if clean_tags else "未知"

            # 6. 解析發佈時間/年份
            time_m = re.search(r'(\d{4}-\d{2}-\d{2}|\d+\s*(?:天|小時|分鐘|月|年)前)', html_str)
            pub_year = time_m.group(1) if time_m else ""

            # 7. 解析劇情簡介 (如果網站只有標語則友好標註)
            desc_m = re.search(r'<meta[^>]+name="description"[^>]+content="([^"]+)"', html_str)
            meta_desc = self._clean_text(desc_m.group(1)) if desc_m else ""
            
            # 拼接更豐富的詳情描述
            vod_content = f"【簡介】{meta_desc}\n【模特】{vod_actor}\n【地區】{vod_area if vod_area else '未知'}\n【標籤】{vod_type}"

            # 8. 獲取實際播放直鏈
            real_play_url = self._parse_real_video_url(html_str, url)

            if real_play_url:
                vod_play_from = "📽️直鏈播放📺"
                vod_play_url = f"正片${real_play_url}"
            else:
                vod_play_from = "📽️官方嗅探📺"
                vod_play_url = f"正片${url}"

            return {'list': [{
                'vod_id': str(vod_id),
                'vod_name': str(title),
                'vod_pic': str(cover),
                'vod_type_name': str(vod_type),         # 類型 (如: 素人自拍 / 劇情 / OL / 絲襪)
                'vod_area': str(vod_area),               # 地區 (如: 臺灣)
                'vod_actor': str(vod_actor),             # 演員/模特 (如: 斑斑)
                'vod_director': '暫無',                  # 網頁源碼未提供導演字段
                'vod_year': str(pub_year),               # 發佈年份/相對時間
                'vod_remarks': f"模特:{vod_actor} | 地區:{vod_area}", # 殼子列表展現的標記
                'vod_content': str(vod_content),         # 完整的劇情與元數據簡介
                'vod_play_from': vod_play_from,
                'vod_play_url': vod_play_url
            }]}
        except Exception as e:
            self._log(f'detailContent 異常: {e}')
            return {'list': []}

    # ---------- 播放 Header 支持 ----------
    def playerContent(self, flag, id, vipFlags=None):
        if id.startswith('http') and ('.m3u8' in id or '.mp4' in id):
            return {
                'parse': 0,
                'url': id,
                'header': {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                    'Referer': self.host + '/'
                }
            }

        return {
            'parse': 1,
            'url': id,
            'header': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Referer': self.host + '/'
            }
        }

    # ---------- 搜索 ----------
    def searchContent(self, key, quick, pg='1'):
        try:
            page = int(pg) if pg else 1
            url = f"{self.host}/search/{quote(key)}/"
            if page > 1:
                url = f"{self.host}/search/{quote(key)}/{page}/"

            html_str = self._fetch(url)
            items = self._parse_item_list(html_str, is_home=False)

            return {
                'list': items,
                'page': page,
                'pagecount': page + 1 if len(items) >= 10 else page
            }
        except Exception as e:
            self._log(f'searchContent 異常: {e}')
            return {'list': [], 'page': 1, 'pagecount': 1}
