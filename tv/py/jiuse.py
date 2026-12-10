# coding: utf-8
import sys
import html
import json
import re
from urllib.parse import quote_plus
from bs4 import BeautifulSoup
from base.spider import Spider

sys.path.append('..')

class Spider(Spider):
    headers = {
        'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Mobile/15E148 Safari/604.1'
    }
    
    site_url = 'https://jiuse6.asia'

    def getName(self):
        return "九色"

    def init(self, extend=""):
        pass

    def isVideoFormat(self, url):
        pass

    def manualVideoCheck(self):
        pass

    def homeContent(self, filter):
        result = {}
        cate_names = "最近更新&高清視頻&最近加精&當前最熱&最近得分&非付費&91原創&10分鐘以上&20分鐘以上&本月討論&本月收藏&收藏最多&本月最熱&上月最熱".split("&")
        cate_ids = "latest&hd&recent-favorite&hot-list&recent-rating&nonpaid&ori&long-list&longer-list&month-discuss&top-favorite&most-favorite&top-list&top-last".split("&")
        
        classes = []
        for name, cid in zip(cate_names, cate_ids):
            classes.append({
                'type_name': name,
                'type_id': cid
            })
            
        result['class'] = classes
        
        try:
            url = f"{self.site_url}/video"
            rsp = self.fetch(url, headers=self.headers)
            soup = BeautifulSoup(rsp.text, 'html.parser')
            
            videos = []
            container = soup.select_one('#rd5')
            if container:
                articles = container.select('article')
                for article in articles:
                    vod = self._parse_article(article)
                    if vod:
                        videos.append(vod)
            result['list'] = videos
        except Exception as e:
            result['list'] = []
            
        return result

    def homeVideoContent(self):
        return self.homeContent(False)

    def categoryContent(self, tid, pg, filter, extend):
        result = {}
        if not pg or pg == '0':
            pg = '1'
            
        url = f"{self.site_url}/video/category/{tid}/{pg}"
        try:
            rsp = self.fetch(url, headers=self.headers)
            soup = BeautifulSoup(rsp.text, 'html.parser')
            
            videos = []
            container = soup.select_one('#rd5')
            if container:
                articles = container.select('article')
                for article in articles:
                    vod = self._parse_article(article)
                    if vod:
                        videos.append(vod)
                        
            result['list'] = videos
            result['page'] = int(pg)
            result['pagecount'] = int(pg) + 1
            result['limit'] = 20
            result['total'] = 999
        except Exception as e:
            result['list'] = []

        return result

    def _extract_m3u8(self, html_text):
        # 站方把播放資訊放在 window.$avdt：
        # {hls: '/s/<時間戳>/<token>/hls/<id>/index.m3u8', cdns: ['cdn2.jiuse3.cloud', ...]}
        # 直連 = https://<cdns[0]>/<hls>；需登入的影片 hls 為空、cdns 為空，取不到
        try:
            m = re.search(r'\$avdt\s*=\s*(\{[^<]*\})', html_text or '')
            if m:
                avdt = json.loads(m.group(1))
                hls = (avdt.get('hls') or '').strip()
                cdns = avdt.get('cdns') or []
                if hls and cdns:
                    return 'https://' + cdns[0] + '/' + hls.lstrip('/')
        except Exception:
            pass
        return None

    def detailContent(self, array):
        vod_id = array[0]
        page_url = vod_id if vod_id.startswith('http') else f"{self.site_url}{vod_id}"
        
        vod = {
            'vod_id': vod_id,
            'vod_name': '視頻詳情',
            'vod_pic': '',
            'vod_remarks': '',
            'vod_content': '',
            'vod_play_from': '九色直連',
            'vod_play_url': f'高清原畫${page_url}' # 默認兜底，如果解析成功會替換
        }
        
        try:
            rsp = self.fetch(page_url, headers=self.headers)
            html_text = rsp.text
            soup = BeautifulSoup(html_text, 'html.parser')
            
            # 1. 基礎 Meta 信息解析
            meta_title = soup.select_one('meta[property="og:title"]')
            if meta_title and meta_title.get('content'):
                vod['vod_name'] = meta_title['content'].strip()
            else:
                h1_node = soup.select_one('h1') or soup.select_one('.video-title')
                if h1_node:
                    vod['vod_name'] = h1_node.get_text(strip=True)

            meta_img = soup.select_one('meta[property="og:image"]')
            if meta_img and meta_img.get('content'):
                vod['vod_pic'] = meta_img['content']

            meta_desc = soup.select_one('meta[property="og:description"]')
            if meta_desc and meta_desc.get('content'):
                vod['vod_content'] = meta_desc['content'].strip()

            # 2. 【核心優化】在詳情頁提前解析出真實 m3u8 播放地址，實現秒播
            real_m3u8 = None
            video_tag = soup.select_one('video#video-play') or soup.select_one('video[data-src]')
            if video_tag and video_tag.get('data-src'):
                real_m3u8 = video_tag.get('data-src')

            if not real_m3u8:
                match = re.search(r'id=["\']video-play["\'][^>]*data-src=["\']([^"\']+)["\']', html_text)
                if not match:
                    match = re.search(r'data-src=["\']([^"\']+\.m3u8[^"\']*)["\']', html_text)
                if match:
                    real_m3u8 = match.group(1)

            if not real_m3u8:
                # 從 window.$avdt 取直連 m3u8（免登入影片才有 hls/cdns）
                real_m3u8 = self._extract_m3u8(html_text)

            if real_m3u8:
                real_m3u8 = html.unescape(real_m3u8)
                # 如果成功獲取 m3u8 直鏈，直接寫入 play_url，省去 playerContent 的二次請求
                vod['vod_play_url'] = f'高清原畫${real_m3u8}'

        except Exception as e:
            pass
            
        return {'list': [vod]}

    def searchContent(self, key, quick, pg="1"):
        encoded_key = quote_plus(key)
        url = f"{self.site_url}/search?keywords={encoded_key}"

        result = {}
        try:
            rsp = self.fetch(url, headers=self.headers)
            soup = BeautifulSoup(rsp.text, 'html.parser')

            videos = []
            # 搜尋頁的卡片不在 #rd5 裡，直接取全部 article
            container = soup.select_one('#rd5')
            articles = container.select('article') if container else []
            if not articles:
                articles = soup.select('article.card')
            for article in articles:
                vod = self._parse_article(article)
                if vod:
                    videos.append(vod)
            result['list'] = videos
        except Exception as e:
            result['list'] = []

        return result

    def playerContent(self, flag, id, vipFlags):
        # 如果詳情頁未能提前解析出直鏈，id 會傳過來頁面鏈接，這裡保留兜底解析
        play_url = id if id.startswith('http') else f"{self.site_url}{id}"
        
        result = {
            "parse": 0,
            "playUrl": "",
            "url": "",
            "header": {
                'User-Agent': self.headers['User-Agent'],
                'Referer': self.site_url
            }
        }
        
        # 如果 id 本身已經是 m3u8 地址，直接返回播放
        if '.m3u8' in play_url:
            result["url"] = play_url
            return result

        # 兜底：如果傳來的還是網頁鏈接，則再次嘗試解析
        try:
            rsp = self.fetch(play_url, headers=self.headers)
            html_text = rsp.text
            soup = BeautifulSoup(html_text, 'html.parser')
            
            real_m3u8 = None
            video_tag = soup.select_one('video#video-play') or soup.select_one('video[data-src]')
            if video_tag and video_tag.get('data-src'):
                real_m3u8 = video_tag.get('data-src')

            if not real_m3u8:
                match = re.search(r'id=["\']video-play["\'][^>]*data-src=["\']([^"\']+)["\']', html_text)
                if not match:
                    match = re.search(r'data-src=["\']([^"\']+\.m3u8[^"\']*)["\']', html_text)
                if match:
                    real_m3u8 = match.group(1)

            if not real_m3u8:
                # 從 window.$avdt 取直連 m3u8（免登入影片才有 hls/cdns）
                real_m3u8 = self._extract_m3u8(html_text)

            if real_m3u8:
                result["url"] = html.unescape(real_m3u8)
            else:
                result["parse"] = 1
                result["url"] = play_url
                
        except Exception as e:
            result["parse"] = 1
            result["url"] = play_url

        return result

    def localProxy(self, param):
        pass

    def _parse_article(self, article):
        try:
            title_node = article.select_one('h4 a')
            if not title_node:
                return None
            title = title_node.get_text(strip=True)
            
            a_node = article.select_one('a')
            if not a_node or not a_node.get('href'):
                return None
            href = a_node['href']
            
            if '/viewhd/' in href:
                href = href.replace('/viewhd/', '/view/')
                
            link = f"{self.site_url}{href}" if not href.startswith('http') else href
            
            img_node = article.select_one('img')
            pic = img_node.get('src', '') if img_node else ''
            
            duration_node = article.select_one('.duration')
            time_node = article.select_one('time')
            
            duration = duration_node.get_text(strip=True) if duration_node else ''
            pub_time = time_node.get_text(strip=True) if time_node else ''
            
            remarks = f"⏱️{duration} 📆{pub_time}".strip()
            
            return {
                'vod_id': link,
                'vod_name': title,
                'vod_pic': pic,
                'vod_remarks': remarks
            }
        except Exception:
            return None
