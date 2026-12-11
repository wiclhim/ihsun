# -*- coding: utf-8 -*-
"""AV6K current domain and HLS player for TVBox."""
from urllib.parse import quote, urljoin

import requests
from bs4 import BeautifulSoup

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    HOST = 'https://av6k.cc'
    CATEGORIES = (
        ('/rihanwuma/2', '日韓無碼'), ('/rihanyouma/3', '日韓有碼'),
        ('/jxny/11', '中文字幕'), ('/chinese-av-porn/17', '國產AV'),
        ('/fc2/8', 'FC2無碼'), ('/surenzipai/4', '自拍偷拍'),
        ('/oumeiwuma/1', '歐美無碼'), ('/chengrendongman/5', '成人動漫'),
    )

    def init(self, extend=''):
        self.session = requests.Session()
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 Chrome/124 Mobile Safari/537.36',
            'Referer': self.HOST + '/',
        }
        self.session.headers.update(self.headers)

    def getName(self):
        return 'AV6K'

    def isVideoFormat(self, url):
        return '.m3u8' in str(url or '')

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
        out = []
        seen = set()
        for card in soup.select('.listAC'):
            link = card.select_one('a[href]')
            image = card.select_one('img')
            if not link or not image:
                continue
            url = urljoin(self.HOST, link.get('href', ''))
            title = link.get('title') or image.get('alt') or link.get_text(' ', strip=True)
            if not title or url in seen:
                continue
            seen.add(url)
            out.append({'vod_id': url, 'vod_name': title.strip(),
                        'vod_pic': urljoin(self.HOST, image.get('data-src') or image.get('src') or ''),
                        'vod_remarks': ''})
        return out

    def homeContent(self, filter):
        return {'class': [{'type_id': k, 'type_name': v} for k, v in self.CATEGORIES],
                'list': self.homeVideoContent()['list']}

    def homeVideoContent(self):
        return {'list': self._list(self._get(self.HOST + '/'))}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        path = str(tid or '')
        if path not in {k for k, _ in self.CATEGORIES}:
            path = self.CATEGORIES[0][0]
        items = self._list(self._get(f'{self.HOST}{path}_{page}.html'))
        return {'list': items, 'page': page, 'pagecount': 9999 if items else page,
                'limit': len(items) or 12, 'total': 0}

    def searchContent(self, key, quick, pg='1'):
        page = max(1, int(pg or 1))
        url = f'{self.HOST}/search/{quote(str(key or ""))}.html'
        items = self._list(self._get(url)) if key else []
        return {'list': items, 'page': page, 'pagecount': 1,
                'limit': len(items), 'total': len(items)}

    def _play_page(self, detail_url):
        soup = BeautifulSoup(self._get(detail_url), 'html.parser')
        for link in soup.select('a[href]'):
            if '立即播放' in link.get_text(' ', strip=True):
                return urljoin(detail_url, link.get('href') or '')
        return ''

    def detailContent(self, ids):
        if not ids:
            return {'list': []}
        detail_url = urljoin(self.HOST, str(ids[0]))
        play_page = self._play_page(detail_url)
        if not play_page:
            return {'list': []}
        soup = BeautifulSoup(self._get(detail_url), 'html.parser')
        title = soup.select_one('meta[property="og:title"]') or soup.title
        image = soup.select_one('meta[property="og:image"]')
        return {'list': [{
            'vod_id': detail_url,
            'vod_name': (title.get('content') or title.get_text(' ', strip=True)) if title else '',
            'vod_pic': image.get('content', '') if image else '',
            'vod_play_from': 'AV6K',
            'vod_play_url': '播放$' + play_page,
        }]}

    def playerContent(self, flag, id, vipFlags):
        play_page = urljoin(self.HOST, str(id or ''))
        soup = BeautifulSoup(self._get(play_page), 'html.parser')
        video = soup.select_one('video[data-hls-src]')
        url = video.get('data-hls-src') or '' if video else ''
        if not self.isVideoFormat(url):
            return {'parse': 0, 'url': ''}
        return {'parse': 0, 'playUrl': '', 'url': url,
                'header': {'User-Agent': self.headers['User-Agent'], 'Referer': play_page}}
