# -*- coding: utf-8 -*-
"""Hanime1 video listing with fresh quality-specific MP4 URLs."""
from urllib.parse import quote, urljoin

import requests
from bs4 import BeautifulSoup

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    HOST = 'https://hanime1.me'
    CATEGORIES = ('全部', '裡番', '泡麵番', 'Motion Anime',
                  '3D動畫', '同人作品', 'Cosplay')

    def init(self, extend=''):
        self.session = requests.Session()
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 Chrome/124 Mobile Safari/537.36',
            'Referer': self.HOST + '/',
        }
        self.session.headers.update(self.headers)

    def getName(self):
        return 'Hanime1'

    def isVideoFormat(self, url):
        return '.mp4' in str(url or '')

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _get(self, url):
        for _ in range(2):
            try:
                response = self.session.get(url, timeout=15)
                if response.status_code == 200:
                    return response.text
            except requests.RequestException:
                pass
        return ''

    def _list(self, html):
        soup = BeautifulSoup(html or '', 'html.parser')
        out = []
        seen = set()
        for card in soup.select('.video-item-container'):
            link = card.select_one('a.video-link[href*="/watch?v="]')
            if not link:
                continue
            url = urljoin(self.HOST, link.get('href', ''))
            if url in seen:
                continue
            title = card.select_one('.title')
            image = card.select_one('img.main-thumb')
            if not title:
                continue
            seen.add(url)
            duration = card.select_one('.duration')
            out.append({
                'vod_id': url,
                'vod_name': title.get_text(' ', strip=True),
                'vod_pic': urljoin(self.HOST, image.get('src') or '') if image else '',
                'vod_remarks': duration.get_text(' ', strip=True) if duration else '',
            })
        return out

    def homeContent(self, filter):
        return {'class': [{'type_id': name, 'type_name': name} for name in self.CATEGORIES],
                'list': self.homeVideoContent()['list']}

    def homeVideoContent(self):
        return {'list': self._list(self._get(self.HOST + '/search?sort=最新上市'))}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        term = '' if tid == '全部' else quote(str(tid or ''))
        url = f'{self.HOST}/search?query={term}&sort=最新上市&page={page}'
        items = self._list(self._get(url))
        return {'list': items, 'page': page, 'pagecount': 9999 if items else page,
                'limit': len(items) or 60, 'total': 0}

    def searchContent(self, key, quick, pg='1'):
        page = max(1, int(pg or 1))
        url = f'{self.HOST}/search?query={quote(str(key or ""))}&page={page}'
        items = self._list(self._get(url)) if key else []
        return {'list': items, 'page': page, 'pagecount': 9999 if items else page,
                'limit': len(items), 'total': 0}

    def _sources(self, page_url):
        soup = BeautifulSoup(self._get(page_url), 'html.parser')
        sources = {}
        for source in soup.select('#player source[src]'):
            quality = source.get('size') or ''
            media = source.get('src') or ''
            if quality.isdigit() and self.isVideoFormat(media):
                sources[quality] = urljoin(page_url, media)
        return soup, sources

    def detailContent(self, ids):
        if not ids:
            return {'list': []}
        page_url = urljoin(self.HOST, str(ids[0]))
        soup, sources = self._sources(page_url)
        if not sources:
            return {'list': []}
        title = soup.select_one('meta[property="og:title"]') or soup.title
        image = soup.select_one('meta[property="og:image"]')
        episodes = [f'{q}P${page_url}|{q}' for q in sorted(sources, key=int, reverse=True)]
        return {'list': [{
            'vod_id': page_url,
            'vod_name': (title.get('content') or title.get_text(' ', strip=True)) if title else '',
            'vod_pic': image.get('content', '') if image else '',
            'vod_play_from': 'Hanime1',
            'vod_play_url': '#'.join(episodes),
        }]}

    def playerContent(self, flag, id, vipFlags):
        value = str(id or '')
        if '|' not in value:
            return {'parse': 0, 'url': ''}
        page_url, quality = value.rsplit('|', 1)
        _, sources = self._sources(page_url)
        url = sources.get(quality, '')
        if not url:
            return {'parse': 0, 'url': ''}
        return {'parse': 0, 'playUrl': '', 'url': url,
                'header': {'User-Agent': self.headers['User-Agent'], 'Referer': page_url}}
