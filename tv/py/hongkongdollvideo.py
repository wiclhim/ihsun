# -*- coding: utf-8 -*-
"""Public listing pages for HongKongDollVideo; playback uses page sniffing."""
from urllib.parse import quote, urljoin

import requests
from bs4 import BeautifulSoup

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    HOST = 'https://hongkongdollvideo.com'
    CATEGORIES = (
        ('latest', '最新'),
        ('hot/yesterday', '熱門'),
        ('麻豆传媒映画', '傳媒學院'),
        ('tag/乱伦', '標籤'),
    )

    def init(self, extend=''):
        self.session = requests.Session()
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 Chrome/124.0.0.0 Mobile Safari/537.36',
            'Referer': self.HOST + '/',
        }
        self.session.headers.update(self.headers)

    def getName(self):
        return '玩偶姐姐'

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _get(self, url):
        try:
            response = self.session.get(url, timeout=15)
            return response.text if response.status_code == 200 else ''
        except requests.RequestException:
            return ''

    def _list(self, html):
        soup = BeautifulSoup(html or '', 'html.parser')
        videos = []
        seen = set()
        for card in soup.select('.video-item'):
            link = card.select_one('a.video-title[href*="/video/"]') or card.select_one('a[href*="/video/"]')
            if not link:
                continue
            url = urljoin(self.HOST, link.get('href', ''))
            if url in seen:
                continue
            seen.add(url)
            image = card.select_one('img')
            title = link.get('title') or link.get_text(' ', strip=True) or (image.get('alt') if image else '')
            if not title:
                continue
            pic = (image.get('data-src') or image.get('src') or '') if image else ''
            duration = card.select_one('.duration')
            videos.append({
                'vod_id': url,
                'vod_name': title.strip(),
                'vod_pic': urljoin(self.HOST, pic),
                'vod_remarks': duration.get_text(strip=True) if duration else '',
            })
        return videos

    def homeContent(self, filter):
        return {
            'class': [{'type_id': key, 'type_name': name} for key, name in self.CATEGORIES],
            'list': self.homeVideoContent()['list'],
        }

    def homeVideoContent(self):
        return {'list': self._list(self._get(self.HOST + '/'))}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        category = str(tid or 'latest')
        if category not in {key for key, _ in self.CATEGORIES}:
            return {'list': [], 'page': page, 'pagecount': page}
        path = '/'.join(quote(part) for part in category.split('/'))
        videos = self._list(self._get(f'{self.HOST}/{path}/{page}.html'))
        return {'list': videos, 'page': page, 'pagecount': page + 1 if videos else page,
                'limit': len(videos), 'total': 0}

    def searchContent(self, key, quick, pg='1'):
        page = max(1, int(pg or 1))
        if not key:
            return {'list': [], 'page': page, 'pagecount': page}
        url = f'{self.HOST}/search/{quote(str(key))}/'
        if page > 1:
            url += f'{page}.html'
        videos = self._list(self._get(url))
        return {'list': videos, 'page': page, 'pagecount': page + 1 if videos else page,
                'limit': len(videos), 'total': 0}

    def detailContent(self, ids):
        if not ids:
            return {'list': []}
        page_url = urljoin(self.HOST, str(ids[0]))
        soup = BeautifulSoup(self._get(page_url), 'html.parser')
        title = soup.select_one('meta[property="og:title"]') or soup.select_one('h1')
        image = soup.select_one('meta[property="og:image"]')
        name = (title.get('content') or title.get_text(' ', strip=True)) if title else ''
        if not name:
            return {'list': []}
        return {'list': [{
            'vod_id': page_url,
            'vod_name': name,
            'vod_pic': urljoin(self.HOST, image.get('content', '') if image else ''),
            'vod_play_from': '網站',
            'vod_play_url': f'播放${page_url}',
        }]}

    def playerContent(self, flag, id, vipFlags):
        page_url = urljoin(self.HOST, str(id or ''))
        return {'parse': 1, 'url': page_url, 'header': self.headers}
