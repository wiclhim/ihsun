import re
import sys
import urllib.parse
import threading
import time
import requests
from pyquery import PyQuery as pq

sys.path.append('..')
from base.spider import Spider

class Spider(Spider):
    def __init__(self):
        # 基礎配置
        self.name = '好色TV（優）'
        self.host = 'https://hsex.icu/'
        self.candidate_hosts = [
            "https://hsex.icu/",
            "https://hsex1.icu/",
            "https://hsex.tv/"
        ]
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Referer': self.host
        }
        self.timeout = 5000
        
        # 分類映射
        self.class_map = {
            '視頻': {'type_id': 'list', 'url_suffix': ''},
            '周榜': {'type_id': 'top7', 'url_suffix': 'top7'},
            '月榜': {'type_id': 'top', 'url_suffix': 'top'},
            '5分鐘+': {'type_id': '5min', 'url_suffix': '5min'},
            '10分鐘+': {'type_id': 'long', 'url_suffix': 'long'}
        }

    def getName(self):
        return self.name

    def init(self, extend=""):
        # 嘗試獲取最快可用域名
        self.host = self.get_fastest_host()
        self.headers['Referer'] = self.host

    def isVideoFormat(self, url):
        if not url:
            return False
        return any(fmt in url.lower() for fmt in ['.mp4', '.m3u8', '.flv', '.avi'])

    def manualVideoCheck(self):
        def check(url):
            if not self.isVideoFormat(url):
                return False
            try:
                resp = self.fetch(url, headers=self.headers, method='HEAD', timeout=3)
                return resp.status_code in (200, 302) and 'video' in resp.headers.get('Content-Type', '')
            except:
                return False
        return check

    def get_fastest_host(self):
        """測試候選域名，返回最快可用的"""
        results = {}
        threads = []

        def test_host(url):
            try:
                start_time = time.time()
                resp = requests.head(url, headers=self.headers, timeout=2, allow_redirects=False)
                if resp.status_code in (200, 301, 302):
                    delay = (time.time() - start_time) * 1000
                    results[url] = delay
                else:
                    results[url] = float('inf')
            except:
                results[url] = float('inf')

        for host in self.candidate_hosts:
            t = threading.Thread(target=test_host, args=(host,))
            threads.append(t)
            t.start()
        for t in threads:
            t.join()

        valid_hosts = [(h, d) for h, d in results.items() if d != float('inf')]
        return valid_hosts[0][0] if valid_hosts else self.candidate_hosts[0]

    def homeContent(self, filter):
        result = {}
        # 構造分類列表
        classes = []
        for name, info in self.class_map.items():
            classes.append({
                'type_name': name,
                'type_id': info['type_id']
            })
        result['class'] = classes
        
        try:
            # 獲取首頁內容
            html = self.fetch_with_retry(self.host, retry=2, timeout=5).text
            data = pq(html)
            
            # 提取視頻列表
            vlist = []
            items = data('.row .col-xs-6.col-md-3')
            for item in items.items():
                try:
                    title = item('h5').text().strip()
                    if not title:
                        continue
                    
                    # 提取圖片URL
                    style = item('.image').attr('style') or ''
                    pic_match = re.search(r'url\(["\']?([^"\']+)["\']?\)', style)
                    vod_pic = pic_match.group(1) if pic_match else ''
                    if vod_pic and not vod_pic.startswith('http'):
                        vod_pic = f"{self.host.rstrip('/')}/{vod_pic.lstrip('/')}"
                    
                    # 提取時長備註
                    desc = item('.duration').text().strip() or '未知'
                    
                    # 提取視頻ID
                    href = item('a').attr('href') or ''
                    if not href:
                        continue
                    vod_id = href.split('/')[-1]
                    if not vod_id.endswith('.htm'):
                        vod_id += '.htm'
                    
                    vlist.append({
                        'vod_id': vod_id,
                        'vod_name': title,
                        'vod_pic': vod_pic,
                        'vod_remarks': desc
                    })
                except Exception as e:
                    print(f"解析首頁視頻項失敗: {e}")
                    continue
            
            result['list'] = vlist
        except Exception as e:
            print(f"首頁解析失敗: {e}")
            result['list'] = []
        return result

    def homeVideoContent(self):
        return []

    def categoryContent(self, tid, pg, filter, extend):
        result = {}
        try:
            # 匹配分類信息
            cate_info = None
            for name, info in self.class_map.items():
                if info['type_id'] == tid:
                    cate_info = info
                    break
            
            if not cate_info:
                result['list'] = []
                return result
            
            # 關鍵修復：區分視頻分類與其他分類的URL格式
            if tid == 'list':  # 視頻分類（type_id爲list）
                url = f"{self.host}list-{pg}.htm"  # 格式：list-1.htm、list-2.htm
            else:  # 其他分類（周榜/月榜等）：xxx_list-{pg}.htm
                url = f"{self.host}{cate_info['url_suffix']}_list-{pg}.htm"
            
            # 請求分類頁
            html = self.fetch(url, headers=self.headers, timeout=8).text
            html = html.encode('utf-8', errors='ignore').decode('utf-8')
            data = pq(html)
            
            # 提取視頻列表
            vlist = []
            items = data('.row .col-xs-6.col-md-3')
            for item in items.items():
                try:
                    title = item('h5').text().strip()
                    if not title:
                        continue
                    
                    style = item('.image').attr('style') or ''
                    pic_match = re.search(r'url\(["\']?([^"\']+)["\']?\)', style)
                    vod_pic = pic_match.group(1) if pic_match else ''
                    if vod_pic and not vod_pic.startswith('http'):
                        vod_pic = f"{self.host.rstrip('/')}/{vod_pic.lstrip('/')}"
                    
                    desc = item('.duration').text().strip() or '未知'
                    
                    href = item('a').attr('href') or ''
                    if not href:
                        continue
                    vod_id = href.split('/')[-1]
                    if not vod_id.endswith('.htm'):
                        vod_id += '.htm'
                    
                    vlist.append({
                        'vod_id': vod_id,
                        'vod_name': title,
                        'vod_pic': vod_pic,
                        'vod_remarks': desc
                    })
                except Exception as e:
                    print(f"解析分類視頻項失敗: {e}")
                    continue
            
            # 提取總頁數
            pagecount = 1
            try:
                pagination = data('.pagination1 li a')
                page_nums = []
                for a in pagination.items():
                    text = a.text().strip()
                    if text.isdigit():
                        page_nums.append(int(text))
                if page_nums:
                    pagecount = max(page_nums)
            except:
                pagecount = 1
            
            result['list'] = vlist
            result['page'] = pg
            result['pagecount'] = pagecount
            result['limit'] = len(vlist)
            result['total'] = 999999
        except Exception as e:
            print(f"分類解析失敗: {e}")
            result['list'] = []
            result['page'] = pg
            result['pagecount'] = 1
            result['limit'] = 0
            result['total'] = 0
        return result

    def detailContent(self, ids):
        try:
            if not ids or not ids[0]:
                return {'list': []}
            
            vod_id = ids[0].strip()
            if not vod_id.endswith('.htm'):
                vod_id += '.htm'
            url = f"{self.host}{vod_id.lstrip('/')}"
            
            html = self.fetch_with_retry(url, retry=2, timeout=8).text
            html = html.encode('utf-8', errors='ignore').decode('utf-8')
            data = pq(html)
            
            # 提取標題
            title = data('.panel-title, .video-title, h1').text().strip() or '未知標題'
            
            # 提取封面圖
            vod_pic = ''
            poster_style = data('.vjs-poster').attr('style') or ''
            pic_match = re.search(r'url\(["\']?([^"\']+)["\']?\)', poster_style)
            if pic_match:
                vod_pic = pic_match.group(1)
            if not vod_pic:
                vod_pic = data('.video-pic img, .vjs-poster img, .thumbnail img').attr('src') or ''
            if vod_pic and not vod_pic.startswith('http'):
                vod_pic = f"{self.host}{vod_pic.lstrip('/')}"
            
            # 提取時長和觀看量
            duration = '未知'
            views = '未知'
            info_items = data('.panel-body .col-md-3, .video-info .info-item, .info p')
            for item in info_items.items():
                text = item.text().strip()
                if '時長' in text or 'duration' in text.lower():
                    duration = text.replace('時長：', '').replace('時長', '').strip()
                elif '觀看' in text or 'views' in text.lower():
                    views_match = re.search(r'(\d+\.?\d*[kK]?)次觀看', text)
                    if views_match:
                        views = views_match.group(1)
                    else:
                        views = text.replace('觀看：', '').replace('觀看', '').strip()
            remarks = f"{duration} | {views}"
            
            # 簡化版播放線路提取 - 直接基於找到的鏈接生成第二條線路
            video_urls = []
            
            # 首先嚐試提取任意一個m3u8鏈接
            found_url = None
            
            # 方法1: 從video標籤提取
            video_element = data('video#video-play_html5_api')
            if video_element:
                video_src = video_element.attr('src')
                if video_src and '.m3u8' in video_src:
                    found_url = video_src
                    print(f"從video標籤找到鏈接: {found_url}")
            
            # 方法2: 從source標籤提取
            if not found_url:
                source_element = data('source#video-source')
                if source_element:
                    source_src = source_element.attr('src')
                    if source_src and '.m3u8' in source_src:
                        found_url = source_src
                        print(f"從source標籤找到鏈接: {found_url}")
            
            # 方法3: 正則搜索
            if not found_url:
                m3u8_matches = re.findall(r'https?://[^\s"\']+\.m3u8[^\s"\']*', html)
                if m3u8_matches:
                    found_url = m3u8_matches[0]
                    print(f"通過正則找到鏈接: {found_url}")
            
            # 清理找到的URL
            if found_url:
                found_url = found_url.replace('\\/', '/').replace('\\u002F', '/').replace('\\"', '')
                if not found_url.startswith('http'):
                    found_url = f"https:{found_url}" if found_url.startswith('//') else f"https://{found_url}"
                
                # 關鍵修改：將HD線路放在前面
                if 'hdcdn.online' in found_url:
                    # 如果找到的是HD線路，直接添加，然後生成主線路
                    video_urls.append(found_url)
                    second_url = found_url.replace('hdcdn.online', 'hsex.tv')
                    video_urls.append(second_url)
                    print(f"生成主線路: {second_url}")
                elif 'hsex.tv' in found_url:
                    # 如果找到的是主線路，先生成HD線路，再添加主線路
                    second_url = found_url.replace('hsex.tv', 'hdcdn.online')
                    video_urls.append(second_url)  # HD線路在前
                    video_urls.append(found_url)   # 主線路在後
                    print(f"生成HD線路: {second_url}")
                else:
                    # 如果是其他域名，直接添加
                    video_urls.append(found_url)
                    video_urls.append(found_url)  # 複製一份作爲備用
                    print(f"複製備用線路: {found_url}")
            
            print(f"最終播放線路: {video_urls}")
            
            # 構建播放源信息 - 確保HD線路優先顯示
            play_from = []
            play_url = []
            
            for i, video_url in enumerate(video_urls):
                if 'hdcdn.online' in video_url:
                    line_name = 'HD線路'  # HD線路優先
                elif 'hsex.tv' in video_url:
                    line_name = '主線路'
                else:
                    line_name = f'線路{i+1}'
                
                play_from.append(line_name)
                play_url.append(f'正片${video_url}')
            
            # 如果沒有找到任何線路
            if not play_from:
                play_from = ['好色TV']
                play_url = ['正片$暫無播放地址']
            
            # 確保有兩條線路（即使只有一條也複製一份）
            if len(play_from) == 1:
                play_from.append(f'{play_from[0]}-備用')
                play_url.append(play_url[0])
            
            vod = {
                'vod_id': vod_id,
                'vod_name': title,
                'vod_pic': vod_pic,
                'vod_remarks': remarks,
                'vod_play_from': '$$$'.join(play_from),
                'vod_play_url': '$$$'.join(play_url)
            }
            return {'list': [vod]}
        except Exception as e:
            print(f"詳情解析失敗: {e}")
            import traceback
            traceback.print_exc()
            return {'list': []}

    def searchContent(self, key, quick, pg=1):
        try:
            # 關鍵詞合法性校驗
            if not key.strip():
                print("搜索關鍵詞不能爲空")
                return {'list': [], 'page': int(pg), 'pagecount': 1, 'limit': 0, 'total': 0}
            
            # 編碼關鍵詞
            encoded_key = urllib.parse.quote(key.strip(), encoding='utf-8', errors='replace')
            
            # 修復搜索翻頁：根據頁碼構造正確的搜索URL
            if int(pg) == 1:
                # 第一頁：/search.htm?search=關鍵詞
                search_url = f"{self.host}search.htm"
            else:
                # 第二頁及以後：/search-頁碼.htm?search=關鍵詞  
                search_url = f"{self.host}search-{pg}.htm"
            
            # 搜索參數
            params = {
                'search': encoded_key
            }
            
            # 發起請求
            resp = self.fetch(
                url=search_url,
                headers=self.headers,
                params=params,
                timeout=8
            )
            
            if resp.status_code not in (200, 302):
                print(f"搜索頁面請求失敗，URL：{resp.url}，狀態碼：{resp.status_code}")
                return {'list': [], 'page': int(pg), 'pagecount': 1, 'limit': 0, 'total': 0}
            
            # 處理頁面內容
            html = resp.text.encode('utf-8', errors='ignore').decode('utf-8')
            data = pq(html)
            
            # 檢測無結果場景
            no_result_texts = ['沒有找到相關視頻', '無搜索結果', 'No results found', '未找到匹配內容']
            no_result = any(data(f'div:contains("{text}"), p:contains("{text}")').text() for text in no_result_texts)
            if no_result:
                print(f"搜索關鍵詞「{key}」第{pg}頁無結果")
                return {'list': [], 'page': int(pg), 'pagecount': 1, 'limit': 0, 'total': 0}
            
            # 解析搜索結果
            vlist = []
            items = data('.row .col-xs-6.col-md-3')
            for item in items.items():
                try:
                    title = item('h5').text().strip()
                    if not title:
                        continue
                    
                    style = item('.image').attr('style') or ''
                    pic_match = re.search(r'url\(["\']?([^"\']+)["\']?\)', style)
                    vod_pic = pic_match.group(1) if pic_match else ''
                    if vod_pic and not vod_pic.startswith(('http://', 'https://')):
                        vod_pic = f"{self.host.rstrip('/')}/{vod_pic.lstrip('/')}"
                    
                    desc = item('.duration').text().strip() or '未知時長'
                    
                    href = item('a').attr('href') or ''
                    if not href:
                        continue
                    vod_id = href.split('/')[-1]
                    if not vod_id.endswith('.htm'):
                        vod_id += '.htm'
                    
                    vlist.append({
                        'vod_id': vod_id,
                        'vod_name': title,
                        'vod_pic': vod_pic,
                        'vod_remarks': desc
                    })
                except Exception as e:
                    print(f"解析單條搜索結果失敗：{e}（跳過該條）")
                    continue
            
            # 解析總頁數
            pagecount = 1
            try:
                pagination = data('.pagination1 li a')
                page_nums = []
                for a in pagination.items():
                    text = a.text().strip()
                    if text.isdigit():
                        page_nums.append(int(text))
                if page_nums:
                    pagecount = max(page_nums)
                print(f"搜索關鍵詞「{key}」分頁解析完成，共{pagecount}頁")
            except Exception as e:
                print(f"解析分頁失敗（默認單頁）：{e}")
                pagecount = 1
            
            # 返回結果
            total = len(vlist) * pagecount
            print(f"搜索關鍵詞「{key}」第{pg}頁處理完成，結果{len(vlist)}條，總頁數{pagecount}")
            return {
                'list': vlist,
                'page': int(pg),
                'pagecount': pagecount,
                'limit': len(vlist),
                'total': total
            }
        except Exception as e:
            print(f"搜索功能整體異常：{e}")
            return {
                'list': [],
                'page': int(pg),
                'pagecount': 1,
                'limit': 0,
                'total': 0
            }

    def playerContent(self, flag, id, vipFlags):
        headers = self.headers.copy()
        headers.update({
            'Referer': self.host,
            'Origin': self.host.rstrip('/'),
            'Host': urllib.parse.urlparse(self.host).netloc,
        })
        
        return {
            'parse': 1,
            'url': id,
            'header': headers,
            'double': True
        }

    def localProxy(self, param):
        try:
            url = param['url']
            if url and not url.startswith(('http://', 'https://')):
                url = f"{self.host.rstrip('/')}/{url.lstrip('/')}"
            
            img_headers = self.headers.copy()
            img_headers.update({'Accept': 'image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8'})
            
            res = self.fetch(url, headers=img_headers, timeout=10)
            content_type = res.headers.get('Content-Type', 'image/jpeg')
            
            return [200, content_type, res.content]
        except Exception as e:
            print(f"圖片代理失敗: {e}")
            return [200, 'image/jpeg', b'']

    def fetch_with_retry(self, url, retry=2, timeout=5):
        for i in range(retry + 1):
            try:
                resp = self.fetch(url, headers=self.headers, timeout=timeout)
                if resp.status_code in (200, 301, 302):
                    return resp
                print(f"請求{url}返回狀態碼{resp.status_code}，重試中...")
            except Exception as e:
                print(f"第{i+1}次請求{url}失敗: {e}")
            if i < retry:
                time.sleep(0.5)
        return type('obj', (object,), {'text': '', 'status_code': 404})

    def fetch(self, url, headers=None, timeout=5, method='GET', params=None):
        headers = headers or self.headers
        params = params or {}
        try:
            # 直接請求目標URL
            if method.upper() == 'GET':
                resp = requests.get(
                    url,
                    headers=headers, 
                    timeout=timeout, 
                    allow_redirects=True,
                    params=params
                )
            elif method.upper() == 'HEAD':
                resp = requests.head(
                    url,
                    headers=headers, 
                    timeout=timeout, 
                    allow_redirects=False,
                    params=params
                )
            else:
                resp = requests.get(
                    url,
                    headers=headers, 
                    timeout=timeout, 
                    allow_redirects=True,
                    params=params
                )
            
            # 自動適配編碼，避免中文亂碼
            if 'charset' in resp.headers.get('Content-Type', '').lower():
                resp.encoding = resp.apparent_encoding
            else:
                resp.encoding = 'utf-8'
            return resp
        except Exception as e:
            print(f"網絡請求失敗({url}): {e}")
            return type('obj', (object,), {
                'text': '', 
                'status_code': 500, 
                'headers': {},
                'url': url
            })