# coding=utf-8
import re
from urllib.parse import urljoin
from base.spider import Spider

class Spider(Spider):
    def getName(self):
        return "PaPa視頻"

    def init(self, extend=""):
        # 建議動態配置或確保此 host 正確
       # 地址發佈http://5zmcsxkys1.744tv.com
        self.host = "http://202601.duduo.vip" 
        self.headers = {
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
            "Referer": self.host
        }

    def homeContent(self, filter):
        # 根據圖片 1000202100.jpg 準確提取分類 ID
        result = {}
        classes = [
            {'type_name': '國產', 'type_id': '20'},
            {'type_name': '無碼', 'type_id': '21'},
            {'type_name': '字幕', 'type_id': '22'},
            {'type_name': '歐美', 'type_id': '23'},
            {'type_name': '三級', 'type_id': '24'},
            {'type_name': '動漫', 'type_id': '25'}
        ]
        result['class'] = classes
        return result

    def _parse_vod_list(self, root):
        """公共解析邏輯：根據圖片 1000202101.jpg 的 stui-vodlist 結構"""
        videos = []
        # 定位 li 容器，類名爲 stui-vodlist__item
        items = root.xpath("//li[contains(@class,'stui-vodlist__item')]")
        for item in items:
            try:
                # 1. 提取標題：從 h4 標籤下的 a 標籤獲取
                name = item.xpath(".//h4[contains(@class,'title')]/a/text()")[0].strip()
                
                # 2. 提取鏈接並截取 ID：從 href="/6/index.php/vod/play/id/116255..." 中提取 116255
                href = item.xpath(".//h4[contains(@class,'title')]/a/@href")[0]
                vid = re.search(r'id/(\d+)', href).group(1)
                
                # 3. 提取圖片：優先獲取 data-original (懶加載地址)
                pic = item.xpath(".//a[contains(@class,'thumb')]/@data-original")
                if not pic:
                    pic = item.xpath(".//a[contains(@class,'thumb')]/@src")
                pic_url = urljoin(self.host, pic[0]) if pic else ""
                
                # 4. 提取副標題/備註（如：點擊播放 或 時長）
                remark = item.xpath(".//span[contains(@class,'pic-text')]/text()")
                
                videos.append({
                    "vod_id": vid,
                    "vod_name": name,
                    "vod_pic": pic_url,
                    "vod_remarks": remark[0].strip() if remark else ""
                })
            except Exception:
                continue
        return videos

    def homeVideoContent(self):
        # 首頁通常展示最新更新
        rsp = self.fetch(f"{self.host}/6/index.php", headers=self.headers)
        root = self.html(self.cleanText(rsp.text))
        return {'list': self._parse_vod_list(root)}

    def categoryContent(self, tid, pg, filter, extend):
        # 根據圖片 1000202100.jpg 的鏈接格式拼接
        # 格式示例：/6/index.php/vod/type/id/20.html
        url = f"{self.host}/6/index.php/vod/type/id/{tid}/page/{pg}.html"
        rsp = self.fetch(url, headers=self.headers)
        root = self.html(self.cleanText(rsp.text))
        return {'list': self._parse_vod_list(root), 'page': pg}

    def detailContent(self, array):
        vid = array[0]
        # 直接構造播放頁地址 (根據圖片 1000202101.jpg 邏輯)
        # 蘋果CMS通常播放地址是 /vod/play/id/{vid}/sid/1/nid/1.html
        play_url = f"{self.host}/6/index.php/vod/play/id/{vid}/sid/1/nid/1.html"
        
        # 詳情頁信息通常需要再次請求 vid 對應的 detail 頁面，這裡簡單處理直接跳播放
        vod = {
            "vod_id": vid,
            "vod_name": "視頻詳情",
            "vod_play_from": "PaPa線路",
            "vod_play_url": f"點擊播放${play_url}"
        }
        return {'list': [vod]}

    def searchContent(self, key, quick, pg):
        url = f"{self.host}/6/index.php/vod/search/page/{pg}/wd/{key}.html"
        rsp = self.fetch(url, headers=self.headers)
        root = self.html(self.cleanText(rsp.text))
        return {'list': self._parse_vod_list(root), 'page': pg}

    def playerContent(self, flag, id, vipFlags):
        # 此類網站通常需要 web 嗅探
        return {
            "parse": 1, 
            "url": id,
            "header": self.headers
        }
