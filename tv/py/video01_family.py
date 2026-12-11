# -*- coding: utf-8 -*-
"""Shared TVBox spider for the current Jiujiu and Video01 layouts."""
from urllib.parse import quote, urljoin

import requests
from bs4 import BeautifulSoup

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    HOSTS = {
        'https://www.jiujiu.one': ('久久網', 'ul#w5 li a[href]'),
        'https://www.video01.org': ('第一色情網', 'ul#w4 li a[href]'),
    }

    def init(self, extend=''):
        candidate = extend.get('host', '') if isinstance(extend, dict) else str(extend or '')
        self.host = candidate.rstrip('/') if candidate.rstrip('/') in self.HOSTS else 'https://www.jiujiu.one'
        self.name, self.category_selector = self.HOSTS[self.host]
        self.session = requests.Session()
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 Chrome/124 Mobile Safari/537.36',
            'Referer': self.host + '/',
        }
        self.session.headers.update(self.headers)

    def getName(self):
        return self.name

    def isVideoFormat(self, url):
        return '.m3u8' in str(url or '') or '.mp4' in str(url or '')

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
        for card in soup.select('#videos .card'):
            link = card.select_one('a[href]')
            image = card.select_one('img')
            if not link or not image:
                continue
            url = urljoin(self.host, link.get('href', ''))
            title = image.get('alt') or link.get_text(' ', strip=True)
            if not url or not title or url in seen:
                continue
            seen.add(url)
            out.append({
                'vod_id': url,
                'vod_name': title.strip(),
                'vod_pic': urljoin(self.host, image.get('data-src') or image.get('src') or ''),
                'vod_remarks': '',
            })
        return out

    def homeContent(self, filter):
        html = self._get(self.host + '/')
        soup = BeautifulSoup(html, 'html.parser')
        classes = [{'type_id': '/', 'type_name': '最新'}]
        seen = {'/'}
        for link in soup.select(self.category_selector):
            href = link.get('href', '')
            name = link.get_text(' ', strip=True)
            if href.startswith('/') and name and href not in seen:
                seen.add(href)
                classes.append({'type_id': href, 'type_name': name})
        return {'class': classes, 'list': self._list(html)}

    def homeVideoContent(self):
        return {'list': self._list(self._get(self.host + '/'))}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        path = str(tid or '/')
        if not path.startswith('/'):
            path = '/'
        separator = '&' if '?' in path else '?'
        url = self.host + path + separator + 'page=' + str(page)
        items = self._list(self._get(url))
        return {'list': items, 'page': page, 'pagecount': 9999 if items else page,
                'limit': len(items) or 40, 'total': 0}

    def searchContent(self, key, quick, pg='1'):
        page = max(1, int(pg or 1))
        if not key:
            return {'list': [], 'page': page, 'pagecount': 1, 'limit': 0, 'total': 0}
        word = quote(str(key))
        if self.host.endswith('jiujiu.one'):
            path = f'/q/{word}?category_id=&page={page}'
        else:
            path = f'/word/{word}/p/{page}?category_id='
        items = self._list(self._get(self.host + path))
        return {'list': items, 'page': page, 'pagecount': 9999 if items else page,
                'limit': len(items), 'total': 0}

    def detailContent(self, ids):
        if not ids:
            return {'list': []}
        page_url = urljoin(self.host, str(ids[0]))
        html = self._get(page_url)
        soup = BeautifulSoup(html, 'html.parser')
        source = soup.select_one('video source[src], video[src]')
        if not source:
            return {'list': []}
        title = soup.select_one('h1') or soup.title
        image = soup.select_one('meta[property="og:image"]')
        return {'list': [{
            'vod_id': page_url,
            'vod_name': title.get_text(' ', strip=True) if title else '',
            'vod_pic': image.get('content', '') if image else '',
            'vod_play_from': self.name,
            'vod_play_url': '播放$' + page_url,
        }]}

    def playerContent(self, flag, id, vipFlags):
        page_url = urljoin(self.host, str(id or ''))
        soup = BeautifulSoup(self._get(page_url), 'html.parser')
        source = soup.select_one('video source[src], video[src]')
        url = urljoin(page_url, source.get('src') or '') if source else ''
        if not self.isVideoFormat(url):
            return {'parse': 0, 'url': ''}
        return {'parse': 0, 'playUrl': '', 'url': url,
                'header': {'User-Agent': self.headers['User-Agent'], 'Referer': page_url}}
