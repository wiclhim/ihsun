# -*- coding: utf-8 -*-
import sys
import re
import requests
from urllib.parse import urljoin
from pyquery import PyQuery as pq
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

sys.path.append('..')
from base.spider import Spider

requests.packages.urllib3.disable_warnings()


class Spider(Spider):
    def __init__(self):
        super().__init__()
        # 網站基礎地址（無需重定向，直接使用）
        self.siteUrl = "https://aidjst.cc/888"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": self.siteUrl + "/"
        }
        self.session = self._create_session()
        self.debug = False  # 關閉調試輸出，提高速度

    def _create_session(self):
        session = requests.Session()
        adapter = HTTPAdapter(pool_connections=20, pool_maxsize=50, max_retries=Retry(total=2))
        session.mount('http://', adapter)
        session.mount('https://', adapter)
        session.headers.update(self.headers)
        return session

    def getName(self):
        return "AI頂級澀圖極簡版"

    def init(self, extend=""):
        pass

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def homeContent(self, filter):
        """
        返回分類列表（自定義一個“AI圖片”分類）
        """
        classes = [
            {"type_id": "ai_tu", "type_name": "🤖 AI圖片"}
        ]
        return {"class": classes, "filters": {}}

    def categoryContent(self, tid, pg, filter, extend):
        """
        獲取分類頁內容（實際是首頁，按頁碼翻頁）
        tid 暫時忽略，因爲只有一個分類
        pg: 頁碼，從1開始
        首頁第1頁：https://aidjst.cc/888/
        第2頁：https://aidjst.cc/888/index.php/page/2/
        第3頁：https://aidjst.cc/888/index.php/page/3/
        """
        pg = int(pg)
        if pg == 1:
            url = self.siteUrl
        else:
            url = f"{self.siteUrl}/index.php/page/{pg}"
        return self._parse_list(url, pg)

    def searchContent(self, key, quick, pg="1"):
        # 此網站沒有公開搜索接口，暫不支持
        return {"list": []}

    def _parse_list(self, url, pg):
        """解析列表頁（首頁/分類頁），提取每個圖集的鏈接、標題、封面"""
        try:
            resp = self.session.get(url, timeout=10)
            if resp.status_code != 200:
                return {"list": []}
            doc = pq(resp.text)

            videos = []
            # 每個圖集在 article.post 容器中（根據分類頁源碼）
            for article in doc('article.post').items():
                # 詳情頁鏈接
                link = article('.entry-title a')
                href = link.attr('href')
                if not href:
                    continue
                # 標題
                title = link.text().strip()
                # 封面圖（post-thumbnail 中的 img）
                img = article('.post-thumbnail img')
                img_url = img.attr('src')
                if not img_url:
                    # 如果沒有找到，嘗試其他選擇器
                    img = article('img')
                    img_url = img.attr('src')
                if img_url and img_url.startswith('//'):
                    img_url = 'https:' + img_url
                # 副標題（圖片數量，標題中可能包含 [xxP]）
                remarks = ""
                match = re.search(r'\[(\d+)P\]', title)
                if match:
                    remarks = f"{match.group(1)}P"
                else:
                    remarks = "AI套圖"
                # 構造 vod_id（存儲詳情頁 URL）
                vod_id = f"{href}@@@{title}@@@{img_url}"
                videos.append({
                    "vod_id": vod_id,
                    "vod_name": title,
                    "vod_pic": img_url,
                    "vod_remarks": remarks
                })

            # 不獲取最大頁數，固定返回 999 頁
            page_count = 999

            return {
                "list": videos,
                "page": pg,
                "pagecount": page_count,
                "limit": len(videos),
                "total": 999999
            }
        except Exception as e:
            return {"list": []}

    def detailContent(self, ids):
        """獲取詳情頁中的所有圖片"""
        try:
            if not ids:
                return {"list": []}
            parts = ids[0].split("@@@")
            url = parts[0]
            title = parts[1] if len(parts) > 1 else ""
            cover = parts[2] if len(parts) > 2 else ""

            resp = self.session.get(url, timeout=10)
            if resp.status_code != 200:
                return {"list": []}
            doc = pq(resp.text)

            # 提取文章內容中的所有圖片（.entry-content 下的 figure.wp-block-image img）
            image_urls = []
            for img in doc('.entry-content img').items():
                src = img.attr('src')
                if not src:
                    continue
                # 處理協議相對路徑
                if src.startswith('//'):
                    src = 'https:' + src
                elif src.startswith('/'):
                    src = urljoin(self.siteUrl, src)
                # 過濾掉 gif 廣告圖（可選）
                if src.endswith('.gif'):
                    continue
                image_urls.append(src)

            # 去重
            image_urls = list(dict.fromkeys(image_urls))

            # 構建播放 URL（直接返回圖片地址列表，無代理）
            play_url = "pics://" + "&&".join(image_urls) if image_urls else ""

            return {
                "list": [{
                    "vod_id": ids[0],
                    "vod_name": title,
                    "vod_pic": cover,
                    "type_name": "AI高清套圖",
                    "vod_actor": "AI頂級澀圖",
                    "vod_director": "AI生成",
                    "vod_content": f"共 {len(image_urls)} 張圖片",
                    "vod_play_from": "圖片閱覽",
                    "vod_play_url": f"全集瀏覽${play_url}"
                }]
            }
        except Exception as e:
            return {"list": []}

    def playerContent(self, flag, id, vipFlags):
        if id.startswith("pics://"):
            return {"parse": 0, "playUrl": "", "url": id, "header": ""}
        return {"parse": 0, "url": "", "header": ""}

    def localProxy(self, param):
        return [404, "text/plain", b"Proxy not needed"]