# -*- coding: utf-8 -*-
"""Javrate listing and playback links for TVBox."""
import re
from html import unescape
from urllib.parse import quote, urljoin

import requests
from bs4 import BeautifulSoup

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    HOST = 'https://www.javrate.com'
    CATEGORIES = (
        ('new', '最新更新'),
        ('uncensored', '無碼A片'),
        ('censored', '日本A片'),
        ('chinese', '國產AV'),
    )

    def init(self, extend=''):
        self.session = requests.Session()
        self.last_fetch = '尚未請求網站'
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 Chrome/124.0.0.0 Mobile Safari/537.36',
            'Referer': self.HOST + '/',
            'Accept-Language': 'zh-TW,zh;q=0.9,en;q=0.8',
        }
        self.session.headers.update(self.headers)

    def getName(self):
        return '鑑黃師'

    def isVideoFormat(self, url):
        return '.m3u8' in str(url or '')

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.session.close()

    def _get(self, url):
        try:
            response = self.session.get(url, timeout=15)
            title = BeautifulSoup(response.text[:20000], 'html.parser').title
            page_title = title.get_text(' ', strip=True)[:60] if title else ''
            self.last_fetch = f'HTTP {response.status_code}；頁面標題：{page_title or "無"}'
            return response.text if response.status_code == 200 else ''
        except requests.RequestException as exc:
            self.last_fetch = f'連線失敗：{type(exc).__name__}'
            return ''

    def _status_item(self):
        return {'vod_id': 'status://javrate',
                'vod_name': '鑑黃師連線狀態：' + self.last_fetch,
                'vod_pic': '', 'vod_remarks': '請回報此訊息'}

    def _list(self, html):
        soup = BeautifulSoup(html or '', 'html.parser')
        videos = []
        seen = set()
        for link in soup.select('a.movie-card-link[href*="/movie/detail/"]'):
            url = urljoin(self.HOST, link.get('href', ''))
            if url in seen:
                continue
            seen.add(url)
            image = link.select_one('img')
            title = link.get('title') or (image.get('alt') if image else '') or link.get_text(' ', strip=True)
            if not title:
                continue
            videos.append({
                'vod_id': url,
                'vod_name': title.strip(),
                'vod_pic': urljoin(self.HOST, image.get('src') or image.get('data-src') or '') if image else '',
                'vod_remarks': '',
            })
        return videos

    def homeContent(self, filter):
        return {
            'class': [{'type_id': key, 'type_name': name} for key, name in self.CATEGORIES],
            'list': self.homeVideoContent()['list'],
        }

    def homeVideoContent(self):
        videos = self._list(self._get(self.HOST + '/movie/new'))
        return {'list': videos or [self._status_item()]}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        category = str(tid or 'new')
        if category == 'new':
            path = '/movie/new' if page == 1 else f'/movie/new/{page}-2-2'
        elif category in ('uncensored', 'censored', 'chinese'):
            path = f'/menu/{category}' if page == 1 else f'/menu/{category}/5-2-{page}'
        else:
            return {'list': [], 'page': page, 'pagecount': page}
        videos = self._list(self._get(self.HOST + path))
        if not videos and page == 1:
            videos = [self._status_item()]
        return {'list': videos, 'page': page, 'pagecount': page + 1 if videos else page,
                'limit': len(videos), 'total': 0}

    def searchContent(self, key, quick, pg='1'):
        page = max(1, int(pg or 1))
        if not key:
            return {'list': [], 'page': page, 'pagecount': page}
        url = f'{self.HOST}/search/{quote(str(key))}/?tab=movie&page={page}'
        videos = self._list(self._get(url))
        return {'list': videos, 'page': page, 'pagecount': page + 1 if videos else page,
                'limit': len(videos), 'total': 0}

    @staticmethod
    def _media_url(html):
        for raw in re.findall(r'https?://[^\s"\'<>]+?\.m3u8(?:\?[^\s"\'<>]*)?', html or '', re.I):
            url = unescape(raw.replace('\\/', '/'))
            if url.startswith('https://'):
                return url
        return ''

    def detailContent(self, ids):
        if not ids:
            return {'list': []}
        if str(ids[0]) == 'status://javrate':
            return {'list': [{'vod_id': str(ids[0]), 'vod_name': '鑑黃師連線狀態',
                              'vod_content': self.last_fetch, 'vod_play_from': '',
                              'vod_play_url': ''}]}
        page_url = urljoin(self.HOST, str(ids[0]))
        html = self._get(page_url)
        if not html:
            return {'list': []}
        soup = BeautifulSoup(html, 'html.parser')
        title = soup.select_one('meta[property="og:title"]')
        image = soup.select_one('meta[property="og:image"]')
        heading = soup.select_one('h1')
        name = (title.get('content') if title else '') or (heading.get_text(' ', strip=True) if heading else '')
        pic = image.get('content', '') if image else ''
        if not name:
            return {'list': []}
        return {'list': [{
            'vod_id': page_url,
            'vod_name': name,
            'vod_pic': urljoin(self.HOST, pic),
            'vod_play_from': '直連$$$網頁',
            'vod_play_url': f'播放${page_url}$$$播放${page_url}',
        }]}

    def playerContent(self, flag, id, vipFlags):
        page_url = urljoin(self.HOST, str(id or ''))
        if flag == '網頁':
            return {'parse': 1, 'url': page_url, 'header': self.headers}
        media = self._media_url(self._get(page_url))
        if not media:
            return {'parse': 0, 'url': ''}
        return {'parse': 0, 'playUrl': '', 'url': media,
                'header': {'User-Agent': self.headers['User-Agent'], 'Referer': page_url}}
