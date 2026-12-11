import requests
from bs4 import BeautifulSoup
import re
from base.spider import Spider
import sys
import json
import base64
import urllib.parse
from Crypto.Cipher import ARC4
from Crypto.Util.Padding import unpad
import binascii

sys.path.append('..')

xurl = "https://www.fullhd.xxx/zh/"

headerx = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/50.0.2661.87 Safari/537.36'
          }

pm = ''

class Spider(Spider):
    global xurl
    global headerx

    def getName(self):
        return "首頁"

    def init(self, extend):
        pass

    def isVideoFormat(self, url):
        pass

    def manualVideoCheck(self):
        pass

    def extract_middle_text(self, text, start_str, end_str, pl, start_index1: str = '', end_index2: str = ''):
        if pl == 3:
            plx = []
            while True:
                start_index = text.find(start_str)
                if start_index == -1:
                    break
                end_index = text.find(end_str, start_index + len(start_str))
                if end_index == -1:
                    break
                middle_text = text[start_index + len(start_str):end_index]
                plx.append(middle_text)
                text = text.replace(start_str + middle_text + end_str, '')
            if len(plx) > 0:
                purl = ''
                for i in range(len(plx)):
                    matches = re.findall(start_index1, plx[i])
                    output = ""
                    for match in matches:
                        match3 = re.search(r'(?:^|[^0-9])(\d+)(?:[^0-9]|$)', match[1])
                        if match3:
                            number = match3.group(1)
                        else:
                            number = 0
                        if 'http' not in match[0]:
                            output += f"#{'📽️' + match[1]}${number}{xurl}{match[0]}"
                        else:
                            output += f"#{'📽️' + match[1]}${number}{match[0]}"
                    output = output[1:]
                    purl = purl + output + "$$$"
                purl = purl[:-3]
                return purl
            else:
                return ""
        else:
            start_index = text.find(start_str)
            if start_index == -1:
                return ""
            end_index = text.find(end_str, start_index + len(start_str))
            if end_index == -1:
                return ""

        if pl == 0:
            middle_text = text[start_index + len(start_str):end_index]
            return middle_text.replace("\\", "")

        if pl == 1:
            middle_text = text[start_index + len(start_str):end_index]
            matches = re.findall(start_index1, middle_text)
            if matches:
                jg = ' '.join(matches)
                return jg

        if pl == 2:
            middle_text = text[start_index + len(start_str):end_index]
            matches = re.findall(start_index1, middle_text)
            if matches:
                new_list = [f'✨{item}' for item in matches]
                jg = '$$$'.join(new_list)
                return jg

    def homeContent(self, filter):
        result = {}
        result = {"class": [
        {"type_id": "latest-updates", "type_name": "最新視頻🌠"},
        {"type_id": "top-rated", "type_name": "最佳視頻🌠"},
        {"type_id": "most-popular", "type_name": "熱門影片🌠"},
        {"type_id": "networks/brazzers-com", "type_name": "Brazzers🌠"},
        {"type_id": "networks/tushy-com", "type_name": "Tushy🌠"},
        {"type_id": "networks/naughtyamerica-com", "type_name": "Naughtyamerica🌠"},
        {"type_id": "sites/sexmex", "type_name": "Sexmex🌠"},
        {"type_id": "sites/passion-hd", "type_name": "Passion-HD🌠"},
        {"type_id": "categories/animation", "type_name": "Animation🌠"},
        {"type_id": "categories/18-years-old", "type_name": "Teen🌠"},
        {"type_id": "categories/pawg", "type_name": "Pawg🌠"},
        {"type_id": "categories/thong", "type_name": "Thong🌠"},
        {"type_id": "categories/stockings", "type_name": "Stockings🌠"},
        {"type_id": "categories/jav-uncensored", "type_name": "JAV🌠"},
        {"type_id": "categories/pantyhose", "type_name": "Pantyhose🌠"}
                            ],
                 }
        return result

    def homeVideoContent(self):
        videos = []
        try:
            detail = requests.get(url=xurl, headers=headerx)
            detail.encoding = "utf-8"
            res = detail.text
            doc = BeautifulSoup(res, "lxml")

            # Get videos from different sections
            sections = {
                "latest-updates": "最新視頻",
                "top-rated": "最佳視頻",
                "most-popular": "熱門影片"
            }
            
            for section_id, section_name in sections.items():
                section = doc.find('div', id=f"list_videos_videos_watched_right_now_items")
                if not section:
                    continue
                    
                vods = section.find_all('div', class_="item")
                for vod in vods:
                    names = vod.find_all('a')
                    name = names[0]['title'] if names and 'title' in names[0].attrs else section_name

                    ids = vod.find_all('a')
                    id = ids[0].get('href', '') if ids else ""

                    # 獲取圖片 - 適配兩種不同的img標籤結構
                    pic = ""
                    # 第一種方式：查找帶有data-src屬性的img標籤
                    pics = vod.find('img', class_="lazyload")
                    if pics and pics.get('data-src'):
                        pic = pics['data-src']
                    # 第二種方式：查找帶有src屬性的img標籤
                    if not pic:
                        pics = vod.find('img', class_="thumb_img")
                        if pics and pics.get('src'):
                            pic = pics['src']
                    
                    # 如果找到了圖片但URL不完整，添加基礎URL
                    if pic and 'http' not in pic:
                        pic = xurl + pic

                    remarks = vod.find('span', class_="duration")
                    remark = remarks.text.strip() if remarks else ""

                    video = {
                        "vod_id": id,
                        "vod_name": name,
                        "vod_pic": pic,
                        "vod_remarks": remark
                    }
                    videos.append(video)

            result = {'list': videos}
            return result
        except Exception as e:
            print(f"Error in homeVideoContent: {str(e)}")
            return {'list': []}

    def categoryContent(self, cid, pg, filter, ext):
        result = {}
        videos = []
        try:
            if pg and int(pg) > 1:
                url = f'{xurl}/{cid}/{pg}/'
            else:
                url = f'{xurl}/{cid}/'

            detail = requests.get(url=url, headers=headerx)
            detail.encoding = "utf-8"
            res = detail.text
            doc = BeautifulSoup(res, "lxml")

            section = doc.find('div', class_="list-videos")
            if section:
                vods = section.find_all('div', class_="item")
                for vod in vods:
                    names = vod.find_all('a')
                    name = names[0]['title'] if names and 'title' in names[0].attrs else ""

                    ids = vod.find_all('a')
                    id = ids[0].get('href', '') if ids else ""

                    # 獲取圖片 - 適配兩種不同的img標籤結構
                    pic = ""
                    # 第一種方式：查找帶有data-src屬性的img標籤
                    pics = vod.find('img', class_="lazyload")
                    if pics and pics.get('data-src'):
                        pic = pics['data-src']
                    # 第二種方式：查找帶有src屬性的img標籤
                    if not pic:
                        pics = vod.find('img', class_="thumb_img")
                        if pics and pics.get('src'):
                            pic = pics['src']
                    
                    # 如果找到了圖片但URL不完整，添加基礎URL
                    if pic and 'http' not in pic:
                        pic = xurl + pic

                    remarks = vod.find('span', class_="duration")
                    remark = remarks.text.strip() if remarks else ""

                    video = {
                        "vod_id": id,
                        "vod_name": name,
                        "vod_pic": pic,
                        "vod_remarks": remark
                    }
                    videos.append(video)

        except Exception as e:
            print(f"Error in categoryContent: {str(e)}")

        result = {
            'list': videos,
            'page': pg,
            'pagecount': 9999,
            'limit': 90,
            'total': 999999
        }
        return result

    def detailContent(self, ids):
        global pm
        did = ids[0]
        result = {}
        videos = []
        playurl = ''
        if 'http' not in did:
            did = xurl + did
        res1 = requests.get(url=did, headers=headerx)
        res1.encoding = "utf-8"
        res = res1.text

        content = '👉' + self.extract_middle_text(res,'<h1>','</h1>', 0)

        yanuan = self.extract_middle_text(res, '<span>Pornstars:</span>','</div>',1, 'href=".*?">(.*?)</a>')

        bofang = did

        videos.append({
            "vod_id": did,
            "vod_actor": yanuan,
            "vod_director": '',
            "vod_content": content,
            "vod_play_from": '書生玩剣ⁱ·*₁＇',
            "vod_play_url": f"播放${bofang}"
                     })

        result['list'] = videos
        return result

    def playerContent(self, flag, id, vipFlags):
        # id 是詳情頁連結：先用 session 抓詳情頁拿 cookie，再從 <video><source> 取直連 mp4
        # 站方 get_file 連結不帶 cookie 直接回 410；帶上詳情頁 cookie 會 302 到簽名 CDN 連結。
        # 只驗證本站連結是否放行，不跟隨跳轉：跳轉後的簽名連結綁定請求方 IP 與時效，
        # 在 spider 這邊解開反而不能給手機用，留給 TVBox 播放器自己請求、自己拿簽名連結。
        try:
            if 'http' not in id:
                return {"parse": 1, "playUrl": '', "url": id, "header": headerx}
            session = requests.Session()
            session.headers.update(headerx)
            res = session.get(url=id, headers=headerx, timeout=15)
            res.encoding = "utf-8"
            soup = BeautifulSoup(res.text, 'html.parser')
            video = soup.find('video')
            sources = video.find_all('source') if video else []
            if not sources:
                return {"parse": 1, "playUrl": '', "url": id, "header": headerx}
            # 優先 selected（720p），其餘按原順序
            def _rank(s):
                if s.get('selected') is not None:
                    return 0
                if '720' in (s.get('label') or ''):
                    return 1
                return 2
            sources = sorted(sources, key=_rank)
            cookie = '; '.join(f"{c.name}={c.value}" for c in session.cookies)
            play_headers = dict(headerx)
            play_headers['Referer'] = id
            if cookie:
                play_headers['Cookie'] = cookie
            for source in sources:
                src_value = source.get('src')
                if not src_value:
                    continue
                try:
                    resp = session.head(src_value, headers=play_headers, allow_redirects=False, timeout=15)
                    if resp.status_code in (200, 206, 302):
                        return {"parse": 0, "playUrl": '', "url": src_value, "header": play_headers}
                except Exception:
                    continue
            return {"parse": 1, "playUrl": '', "url": id, "header": headerx}
        except Exception as e:
            print(f"Error in playerContent: {str(e)}")
            return {"parse": 1, "playUrl": '', "url": id, "header": headerx}

    def searchContentPage(self, key, quick, page):
        result = {}
        videos = []
        if not page:
            page = '1'
        if page == '1':
            url = f'{xurl}/search/{key}/'
        else:
            url = f'{xurl}/search/{key}/{str(page)}/'

        try:
            detail = requests.get(url=url, headers=headerx)
            detail.encoding = "utf-8"
            res = detail.text
            doc = BeautifulSoup(res, "lxml")

            section = doc.find('div', class_="list-videos")
            if section:
                vods = section.find_all('div', class_="item")
                for vod in vods:
                    names = vod.find_all('a')
                    name = names[0]['title'] if names and 'title' in names[0].attrs else ""

                    ids = vod.find_all('a')
                    id = ids[0].get('href', '') if ids else ""

                    # 獲取圖片 - 適配兩種不同的img標籤結構
                    pic = ""
                    # 第一種方式：查找帶有data-src屬性的img標籤
                    pics = vod.find('img', class_="lazyload")
                    if pics and pics.get('data-src'):
                        pic = pics['data-src']
                    # 第二種方式：查找帶有src屬性的img標籤
                    if not pic:
                        pics = vod.find('img', class_="thumb_img")
                        if pics and pics.get('src'):
                            pic = pics['src']
                    
                    # 如果找到了圖片但URL不完整，添加基礎URL
                    if pic and 'http' not in pic:
                        pic = xurl + pic

                    remarks = vod.find('span', class_="duration")
                    remark = remarks.text.strip() if remarks else ""

                    video = {
                        "vod_id": id,
                        "vod_name": name,
                        "vod_pic": pic,
                        "vod_remarks": remark
                    }
                    videos.append(video)
        except Exception as e:
            print(f"Error in searchContentPage: {str(e)}")

        result = {
            'list': videos,
            'page': page,
            'pagecount': 9999,
            'limit': 90,
            'total': 999999
        }
        return result

    def searchContent(self, key, quick, pg="1"):
        return self.searchContentPage(key, quick, pg)

    def localProxy(self, params):
        if params['type'] == "m3u8":
            return self.proxyM3u8(params)
        elif params['type'] == "media":
            return self.proxyMedia(params)
        elif params['type'] == "ts":
            return self.proxyTs(params)

        return None
