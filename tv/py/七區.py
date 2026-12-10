# coding=utf-8
#!/usr/bin/python
import sys
sys.path.append('..')
from base.spider import Spider
import json
import time
import urllib.parse
import re
import requests
from lxml import etree
from urllib.parse import urljoin

class Spider(Spider):
    
    def getName(self):
        return "蘋果視頻"
    
    def init(self, extend=""):
        self.host = "https://618636.xyz"
        self.api_host = "https://h5.xxoo168.org"
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Referer': self.host
        }
        # 定義特殊分區ID列表
        self.special_categories = ['37', '43', '40', '49', '44', '41', '39', '45', '42', '38', '66', '46', '48', '47']
        self.log(f"蘋果視頻爬蟲初始化完成，主站: {self.host}")

    def html(self, content):
        """將HTML內容轉換爲可查詢的對象"""
        try:
            return etree.HTML(content)
        except:
            self.log("HTML解析失敗")
            return None

    def regStr(self, pattern, string, index=1):
        """正則表達式提取字符串"""
        try:
            match = re.search(pattern, string, re.IGNORECASE)
            if match and len(match.groups()) >= index:
                return match.group(index)
        except:
            pass
        return ""

    def isVideoFormat(self, url):
        pass

    def manualVideoCheck(self):
        pass

    def homeContent(self, filter):
        """獲取首頁內容和分類"""
        result = {}
        # 分類定義
        classes = [
            {'type_id': '618636.xyz_37', 'type_name': '國產AV'},
            {'type_id': '618636.xyz_43', 'type_name': '探花AV'},
            {'type_id': '618636.xyz_40', 'type_name': '網黃UP主'},
            {'type_id': '618636.xyz_49', 'type_name': '綠帽淫妻'},
            {'type_id': '618636.xyz_44', 'type_name': '國產傳媒'},
            {'type_id': '618636.xyz_41', 'type_name': '福利姬'},
            {'type_id': '618636.xyz_39', 'type_name': '字幕'},
            {'type_id': '618636.xyz_45', 'type_name': '水果派'},
            {'type_id': '618636.xyz_42', 'type_name': '主播直播'},
            {'type_id': '618636.xyz_38', 'type_name': '歐美'},
            {'type_id': '618636.xyz_66', 'type_name': 'FC2'},
            {'type_id': '618636.xyz_46', 'type_name': '性愛教學'},
            {'type_id': '618636.xyz_48', 'type_name': '三及片'},
            {'type_id': '618636.xyz_47', 'type_name': '動漫'}
        ]
        result['class'] = classes
        
        try:
            rsp = self.fetch(self.host, headers=self.headers)
            if not rsp or rsp.status_code != 200:
                self.log("首頁請求失敗")
                result['list'] = []
                return result
                
            doc = self.html(rsp.text)
            if not doc:
                self.log("首頁HTML解析失敗")
                result['list'] = []
                return result
                
            videos = self._get_videos(doc, limit=20)
            result['list'] = videos
        except Exception as e:
            self.log(f"首頁獲取出錯: {str(e)}")
            result['list'] = []
        return result

    def homeVideoContent(self):
        """分類定義 - 兼容性方法"""
        return {
            'class': [
                {'type_id': '618636.xyz_37', 'type_name': '國產AV'},
                {'type_id': '618636.xyz_43', 'type_name': '探花AV'},
                {'type_id': '618636.xyz_40', 'type_name': '網黃UP主'},
                {'type_id': '618636.xyz_49', 'type_name': '綠帽淫妻'},
                {'type_id': '618636.xyz_44', 'type_name': '國產傳媒'},
                {'type_id': '618636.xyz_41', 'type_name': '福利姬'},
                {'type_id': '618636.xyz_39', 'type_name': '字幕'},
                {'type_id': '618636.xyz_45', 'type_name': '水果派'},
                {'type_id': '618636.xyz_42', 'type_name': '主播直播'},
                {'type_id': '618636.xyz_38', 'type_name': '歐美'},
                {'type_id': '618636.xyz_66', 'type_name': 'FC2'},
                {'type_id': '618636.xyz_46', 'type_name': '性愛教學'},
                {'type_id': '618636.xyz_48', 'type_name': '三及片'},
                {'type_id': '618636.xyz_47', 'type_name': '動漫'}
            ]
        }

    def categoryContent(self, tid, pg, filter, extend):
        """分類內容 - 修復版"""
        try:
            domain, type_id = tid.split('_')
            url = f"https://{domain}/index.php/vod/type/id/{type_id}.html"
            if pg and pg != '1':
                url = url.replace('.html', f'/page/{pg}.html')
                
            self.log(f"訪問分類URL: {url}")
            rsp = self.fetch(url, headers=self.headers)
            if not rsp or rsp.status_code != 200:
                self.log("分類頁面請求失敗")
                return {'list': []}
                
            doc = self.html(rsp.text)
            if not doc:
                self.log("分類頁面HTML解析失敗")
                return {'list': []}
                
            videos = self._get_videos(doc, category_id=type_id, limit=20)
            
            # 嘗試從分頁元素中提取真實的分頁信息
            pagecount = 5  # 默認值
            total = 100    # 默認值
            
            # 查找分頁信息
            page_elements = doc.xpath('//ul[@class="pagination"]/li/a')
            if page_elements:
                try:
                    # 查找尾頁鏈接
                    last_page = None
                    for elem in page_elements:
                        if '尾' in elem.text or 'last' in elem.text.lower():
                            href = elem.xpath('./@href')[0]
                            page_match = re.search(r'/page/(\d+)\.html', href)
                            if page_match:
                                pagecount = int(page_match.group(1))
                                total = pagecount * 20
                                break
                except:
                    pass
            
            return {
                'list': videos,
                'page': int(pg),
                'pagecount': pagecount,
                'limit': 20,
                'total': total
            }
        except Exception as e:
            self.log(f"分類內容獲取出錯: {str(e)}")
            return {'list': []}

    def searchContent(self, key, quick, pg="1"):
        """搜索功能 - 修復版"""
        try:
            # 構造搜索URL
            search_url = f"{self.host}/index.php/vod/search/wd/{urllib.parse.quote(key)}/page/{pg}.html"
            self.log(f"搜索URL: {search_url}")
            
            rsp = self.fetch(search_url, headers=self.headers)
            if not rsp or rsp.status_code != 200:
                self.log("搜索請求失敗")
                return {'list': []}
            
            doc = self.html(rsp.text)
            if not doc:
                self.log("搜索頁面解析失敗")
                return {'list': []}
            
            videos = self._get_videos(doc, limit=20)
            
            # 分頁信息
            pagecount = 5
            total = 100
            
            return {
                'list': videos,
                'page': int(pg),
                'pagecount': pagecount,
                'limit': 20,
                'total': total
            }
        except Exception as e:
            self.log(f"搜索出錯: {str(e)}")
            return {'list': []}

    def detailContent(self, ids):
        """詳情頁面 - 修復版"""
        try:
            vid = ids[0]
            
            # 檢查是否是特殊分區的鏈接
            if vid.startswith('special_'):
                parts = vid.split('_')
                if len(parts) >= 4:
                    category_id = parts[1]
                    video_id = parts[2]
                    encoded_url = '_'.join(parts[3:])
                    play_url = urllib.parse.unquote(encoded_url)
                    
                    self.log(f"特殊分區視頻，直接使用鏈接: {play_url}")
                    
                    # 從播放鏈接中提取視頻URL
                    parsed_url = urllib.parse.urlparse(play_url)
                    query_params = urllib.parse.parse_qs(parsed_url.query)
                    video_url = query_params.get('v', [''])[0]
                    pic_url = query_params.get('b', [''])[0]
                    title_encrypted = query_params.get('m', [''])[0]
                    
                    # 解碼標題
                    title = self._decrypt_title(title_encrypted)
                    
                    return {
                        'list': [{
                            'vod_id': vid,
                            'vod_name': title,
                            'vod_pic': pic_url,
                            'vod_remarks': '',
                            'vod_year': '',
                            'vod_play_from': '直接播放',
                            'vod_play_url': f"第1集${play_url}"
                        }]
                    }
            
            # 常規處理
            if '_' in vid and len(vid.split('_')) > 2:
                domain, category_id, video_id = vid.split('_')
            else:
                domain, video_id = vid.split('_')
            
            detail_url = f"https://{domain}/index.php/vod/detail/id/{video_id}.html"
            
            self.log(f"訪問詳情URL: {detail_url}")
            rsp = self.fetch(detail_url, headers=self.headers)
            if not rsp or rsp.status_code != 200:
                self.log("詳情頁面請求失敗")
                return {'list': []}
                
            doc = self.html(rsp.text)
            if not doc:
                self.log("詳情頁面HTML解析失敗")
                return {'list': []}
                
            video_info = self._get_detail(doc, rsp.text, vid)
            return {'list': [video_info]} if video_info else {'list': []}
        except Exception as e:
            self.log(f"詳情獲取出錯: {str(e)}")
            return {'list': []}

    def playerContent(self, flag, id, vipFlags):
        """播放鏈接 - 修復版"""
        try:
            self.log(f"獲取播放鏈接: flag={flag}, id={id}")
            
            # 檢查是否是特殊分區的鏈接
            if id.startswith('special_'):
                parts = id.split('_')
                if len(parts) >= 4:
                    category_id = parts[1]
                    video_id = parts[2]
                    encoded_url = '_'.join(parts[3:])
                    play_url = urllib.parse.unquote(encoded_url)
                    
                    self.log(f"特殊分區視頻，直接使用鏈接: {play_url}")
                    
                    # 從播放鏈接中提取視頻URL
                    parsed_url = urllib.parse.urlparse(play_url)
                    query_params = urllib.parse.parse_qs(parsed_url.query)
                    video_url = query_params.get('v', [''])[0]
                    
                    if video_url:
                        if video_url.startswith('//'):
                            video_url = 'https:' + video_url
                        elif not video_url.startswith('http'):
                            video_url = urljoin(self.host, video_url)
                        
                        self.log(f"從特殊鏈接中提取到視頻地址: {video_url}")
                        return {'parse': 0, 'playUrl': '', 'url': video_url}
            
            # 檢查傳入的ID是否爲完整URL
            if id.startswith('http'):
                self.log("ID 是一個完整URL，直接解析參數")
                parsed_url = urllib.parse.urlparse(id)
                query_params = urllib.parse.parse_qs(parsed_url.query)
                
                video_url = query_params.get('v', [''])[0]
                if not video_url:
                    for key in query_params:
                        if key in ['url', 'src', 'file']:
                            video_url = query_params[key][0]
                            break
                
                if video_url:
                    video_url = urllib.parse.unquote(video_url)
                    if video_url.startswith('//'):
                        video_url = 'https:' + video_url
                    elif not video_url.startswith('http'):
                        video_url = urljoin(self.host, video_url)
                    
                    self.log(f"從 URL 參數中提取到視頻地址: {video_url}")
                    return {'parse': 0, 'playUrl': '', 'url': video_url}
                else:
                    self.log("URL 中沒有找到視頻參數，嘗試從頁面提取")
                    rsp = self.fetch(id, headers=self.headers)
                    if rsp and rsp.status_code == 200:
                        video_url = self._extract_direct_video_url(rsp.text)
                        if video_url:
                            self.log(f"從頁面提取到視頻地址: {video_url}")
                            return {'parse': 0, 'playUrl': '', 'url': video_url}
                    
                    self.log("無法從頁面提取視頻鏈接，返回原始URL")
                    return {'parse': 1, 'playUrl': '', 'url': id}

            # 從 id 格式中提取視頻ID和分類ID
            if id.count('_') >= 2:
                parts = id.split('_')
                video_id = parts[-1]
                category_id = parts[1]
            else:
                video_id = id.split('_')[-1]
                category_id = ''
            
            self.log(f"視頻ID: {video_id}, 分類ID: {category_id}")
            
            # 對於特殊分類，使用直接解析播放頁面的方式
            if category_id in self.special_categories:
                self.log("特殊分類，嘗試從詳情頁提取直接播放鏈接")
                play_page_url = f"{self.host}/index.php/vod/play/id/{video_id}.html"
                
                rsp = self.fetch(play_page_url, headers=self.headers)
                if rsp and rsp.status_code == 200:
                    video_url = self._extract_direct_video_url(rsp.text)
                    if video_url:
                        self.log(f"從播放頁面提取到視頻地址: {video_url}")
                        return {'parse': 0, 'playUrl': '', 'url': video_url}
                
                self.log("從播放頁面提取失敗，嘗試API方式")
                return self._get_video_by_api(id, video_id)
            else:
                self.log("使用API方式獲取視頻地址")
                return self._get_video_by_api(id, video_id)
                
        except Exception as e:
            self.log(f"播放鏈接獲取出錯: {str(e)}")
            if '_' in id:
                domain, play_id = id.split('_')
                play_url = f"https://{domain}/html/kkyd.html?m={play_id}"
            else:
                play_url = f"{self.host}/html/kkyd.html?m={id}"
            return {'parse': 1, 'playUrl': '', 'url': play_url}

    def _get_video_by_api(self, id, video_id):
        """通過API獲取視頻地址"""
        try:
            api_url = f"{self.api_host}/api/v2/vod/reqplay/{video_id}"
            self.log(f"請求API獲取視頻地址: {api_url}")
            
            api_headers = self.headers.copy()
            api_headers.update({
                'Referer': f"{self.host}/",
                'Origin': self.host,
                'X-Requested-With': 'XMLHttpRequest'
            })
            
            api_response = self.fetch(api_url, headers=api_headers)
            if api_response and api_response.status_code == 200:
                data = api_response.json()
                self.log(f"API響應: {data}")
                
                if data.get('retcode') == 3:
                    video_url = data.get('data', {}).get('httpurl_preview', '')
                else:
                    video_url = data.get('data', {}).get('httpurl', '')
                
                if video_url:
                    video_url = video_url.replace('?300', '')
                    self.log(f"從API獲取到視頻地址: {video_url}")
                    return {'parse': 0, 'playUrl': '', 'url': video_url}
                else:
                    self.log("API響應中沒有找到視頻地址")
            else:
                self.log(f"API請求失敗，狀態碼: {api_response.status_code if api_response else '無響應'}")
                
            if '_' in id:
                domain, play_id = id.split('_')
                play_url = f"https://{domain}/html/kkyd.html?m={play_id}"
            else:
                play_url = f"{self.host}/html/kkyd.html?m={id}"
            self.log(f"API請求失敗，回退到播放頁面: {play_url}")
            return {'parse': 1, 'playUrl': '', 'url': play_url}
            
        except Exception as e:
            self.log(f"API方式獲取視頻出錯: {str(e)}")
            if '_' in id:
                domain, play_id = id.split('_')
                play_url = f"https://{domain}/html/kkyd.html?m={play_id}"
            else:
                play_url = f"{self.host}/html/kkyd.html?m={id}"
            return {'parse': 1, 'playUrl': '', 'url': play_url}

    def _extract_direct_video_url(self, html_content):
        """從HTML內容中提取直接播放鏈接"""
        try:
            patterns = [
                r'v=([^&]+\.(?:m3u8|mp4))',
                r'"url"\s*:\s*["\']([^"\']+\.(?:mp4|m3u8))["\']',
                r'src\s*=\s*["\']([^"\']+\.(?:mp4|m3u8))["\']',
                r'http[^\s<>"\'?]+\.(?:mp4|m3u8)'
            ]
            
            for pattern in patterns:
                matches = re.findall(pattern, html_content, re.IGNORECASE)
                for match in matches:
                    if isinstance(match, tuple):
                        match = match[0]
                    extracted_url = match.replace('\\', '')
                    extracted_url = urllib.parse.unquote(extracted_url)
                    
                    if extracted_url.startswith('//'):
                        extracted_url = 'https:' + extracted_url
                    elif extracted_url.startswith('http'):
                        return extracted_url
            
            return None
        except Exception as e:
            self.log(f"提取直接播放URL出錯: {str(e)}")
            return None

    def _get_videos(self, doc, category_id=None, limit=None):
        """獲取影片列表 - 根據實際網站結構修復"""
        try:
            videos = []
            # 修復XPath選擇器，匹配實際的HTML結構
            elements = doc.xpath('//ul[@class="thumbnail-group"]//a[@class="thumbnail"]')
            if not elements:
                # 嘗試其他可能的選擇器
                elements = doc.xpath('//a[contains(@class, "thumbnail")]')
                
            self.log(f"找到 {len(elements)} 個視頻元素")
            
            for elem in elements:
                video = self._extract_video(elem, category_id)
                if video:
                    videos.append(video)
                    
            return videos[:limit] if limit and videos else videos
        except Exception as e:
            self.log(f"獲取影片列表出錯: {str(e)}")
            return []

    def _extract_video(self, element, category_id=None):
        """提取影片信息 - 修復版"""
        try:
            # 獲取鏈接
            link = element.xpath('./@href')[0]
            if link.startswith('/'):
                link = self.host + link
            
            # 檢查是否是特殊分區的鏈接
            is_special_link = '/html/28k.html' in link or '/html/ar.html' in link
            
            # 對於特殊分區，直接使用鏈接本身作爲ID
            if is_special_link and category_id in self.special_categories:
                # 從鏈接中提取視頻ID
                parsed_url = urllib.parse.urlparse(link)
                query_params = urllib.parse.parse_qs(parsed_url.query)
                video_url = query_params.get('v', [''])[0]
                
                if video_url:
                    video_id_match = re.search(r'/([a-f0-9-]+)/[^/]+\.m3u8', video_url)
                    if video_id_match:
                        video_id = video_id_match.group(1)
                    else:
                        video_id = str(hash(link) % 1000000)
                else:
                    video_id = str(hash(link) % 1000000)
                
                final_vod_id = f"special_{category_id}_{video_id}_{urllib.parse.quote(link)}"
            else:
                # 常規處理
                vod_id = self.regStr(r'/id/(\d+)\.html', link)
                if not vod_id:
                    vod_id = str(hash(link) % 1000000)
                
                final_vod_id = f"618636.xyz_{vod_id}"
                if category_id:
                    final_vod_id = f"618636.xyz_{category_id}_{vod_id}"
            
            # 提取標題 - 修復選擇器
            title_elem = element.xpath('.//span[@class="title km-script"]/text()')
            if not title_elem:
                title_elem = element.xpath('.//span[contains(@class, "title")]/text()')
            if not title_elem:
                title_elem = element.xpath('.//p[contains(@class, "title")]/text()')
            if not title_elem:
                title_elem = element.xpath('.//h3/text()')
            if not title_elem:
                title_elem = element.xpath('.//h4/text()')
            if not title_elem:
                self.log("未找到標題元素，跳過該視頻")
                return None
            
            title_encrypted = title_elem[0].strip()
            title = self._decrypt_title(title_encrypted)
            
            # 提取圖片 - 修復選擇器
            pic_elem = element.xpath('.//img/@data-original')
            if not pic_elem:
                pic_elem = element.xpath('.//img/@src')
            pic = pic_elem[0] if pic_elem else ''
            
            if pic:
                if pic.startswith('//'):
                    pic = 'https:' + pic
                elif pic.startswith('/'):
                    pic = self.host + pic
            
            return {
                'vod_id': final_vod_id,
                'vod_name': title,
                'vod_pic': pic,
                'vod_remarks': '',
                'vod_year': ''
            }
        except Exception as e:
            self.log(f"提取影片信息出錯: {str(e)}")
            return None

    def _decrypt_title(self, encrypted_text):
        """解密標題"""
        try:
            decrypted_chars = []
            for char in encrypted_text:
                code_point = ord(char)
                decrypted_code = code_point ^ 128
                decrypted_char = chr(decrypted_code)
                decrypted_chars.append(decrypted_char)
            
            decrypted_text = ''.join(decrypted_chars)
            return decrypted_text
        except Exception as e:
            self.log(f"標題解密失敗: {str(e)}")
            return encrypted_text

    def _get_detail(self, doc, html_content, vid):
        """獲取詳情信息 - 修復版"""
        try:
            title = self._get_text(doc, ['//h1/text()', '//title/text()'])
            pic = self._get_text(doc, ['//div[contains(@class,"dyimg")]//img/@src', '//img[contains(@class,"poster")]/@src'])
            if pic and pic.startswith('/'):
                pic = self.host + pic
            desc = self._get_text(doc, ['//div[contains(@class,"yp_context")]/text()', '//div[contains(@class,"introduction")]//text()'])
            actor = self._get_text(doc, ['//span[contains(text(),"主演")]/following-sibling::*/text()'])
            director = self._get_text(doc, ['//span[contains(text(),"導演")]/following-sibling::*/text()'])

            play_from = []
            play_urls = []
            
            # 修復播放鏈接提取邏輯
            player_link_patterns = [
                r'href="(/html/28k\.html[^"]*)"',
                r'href="(/html/ar\.html[^"]*)"',
                r'href="(/html/kkyd\.html[^"]*)"'
            ]
            
            player_links = []
            for pattern in player_link_patterns:
                matches = re.findall(pattern, html_content)
                player_links.extend(matches)
            
            if player_links:
                episodes = []
                for link in player_links:
                    full_url = urljoin(self.host, link)
                    episodes.append(f"第1集${full_url}")

                if episodes:
                    play_from.append("默認播放源")
                    play_urls.append('#'.join(episodes))

            if not play_from:
                self.log("未找到播放源，使用默認播放方式")
                play_from.append("默認播放源")
                play_urls.append(f"第1集${vid}")

            return {
                'vod_id': vid,
                'vod_name': title,
                'vod_pic': pic,
                'type_name': '',
                'vod_year': '',
                'vod_area': '',
                'vod_remarks': '',
                'vod_actor': actor,
                'vod_director': director,
                'vod_content': desc,
                'vod_play_from': '$$$'.join(play_from),
                'vod_play_url': '$$$'.join(play_urls)
            }
        except Exception as e:
            self.log(f"獲取詳情出錯: {str(e)}")
            return None

    def _get_text(self, doc, selectors):
        """通用文本提取"""
        for selector in selectors:
            try:
                texts = doc.xpath(selector)
                for text in texts:
                    if text and text.strip():
                        return text.strip()
            except:
                continue
        return ''

    def log(self, message):
        """日誌輸出"""
        print(f"[蘋果視頻] {message}")

    def fetch(self, url, headers=None, method='GET', data=None, timeout=10):
        """網絡請求"""
        try:
            if headers is None:
                headers = self.headers
            if method == 'GET':
                response = requests.get(url, headers=headers, timeout=timeout, verify=False)
            else:
                response = requests.post(url, headers=headers, data=data, timeout=timeout, verify=False)
            return response
        except Exception as e:
            self.log(f"網絡請求失敗: {url}, 錯誤: {str(e)}")
            return None

# 註冊爬蟲
if __name__ == '__main__':
    from base.spider import Spider as BaseSpider
    BaseSpider.register(Spider())