# -*- coding: utf-8 -*-
"""MISSAV.app: HTML listing and fresh HLS URL for TVBox."""
import json
import re
from urllib.parse import quote, urljoin

import requests
from bs4 import BeautifulSoup

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass


class Spider(BaseSpider):
    HOST = 'https://missav.app'
    CATEGORIES = (
        ('20', '國產'), ('21', '日本有碼'), ('22', '日本無碼'),
        ('28', '中文字幕'), ('23', '歐美'), ('24', '動漫'), ('25', '倫理'),
    )

    def init(self, extend=''):
        self.session = requests.Session()
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 Chrome/124 Mobile Safari/537.36',
            'Referer': self.HOST + '/',
        }
        self.session.headers.update(self.headers)

    def getName(self):
        return 'MissAV.app'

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
        videos = []
        seen = set()
        for card in soup.select('.thumbnail.group'):
            link = card.select_one('a[href*="/vodplay/"]')
            image = card.select_one('img')
            if not link or not image:
                continue
            url = urljoin(self.HOST, link.get('href', ''))
            if url in seen:
                continue
            title = image.get('alt') or card.get_text(' ', strip=True)
            if not title:
                continue
            seen.add(url)
            videos.append({
                'vod_id': url,
                'vod_name': title.strip(),
                'vod_pic': urljoin(self.HOST, image.get('data-src') or image.get('src') or ''),
                'vod_remarks': '',
            })
        return videos

    def homeContent(self, filter):
        return {'class': [{'type_id': k, 'type_name': v} for k, v in self.CATEGORIES],
                'list': self.homeVideoContent()['list']}

    def homeVideoContent(self):
        return {'list': self._list(self._get(self.HOST + '/label/new/'))}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        tid = str(tid or '20')
        if tid not in {key for key, _ in self.CATEGORIES}:
            tid = '20'
        items = self._list(self._get(f'{self.HOST}/vodtype/{tid}-{page}/'))
        return {'list': items, 'page': page, 'pagecount': 9999 if items else page,
                'limit': len(items) or 24, 'total': 0}

    def searchContent(self, key, quick, pg='1'):
        page = max(1, int(pg or 1))
        url = f'{self.HOST}/vodsearch/{quote(str(key or ""))}-------------/'
        items = self._list(self._get(url)) if key else []
        return {'list': items, 'page': page, 'pagecount': 1,
                'limit': len(items), 'total': len(items)}

    def detailContent(self, ids):
        if not ids:
            return {'list': []}
        url = urljoin(self.HOST, str(ids[0]))
        html = self._get(url)
        if not html or 'player_aaaa' not in html:
            return {'list': []}
        soup = BeautifulSoup(html, 'html.parser')
        title = (soup.select_one('meta[property="og:title"]') or soup.title)
        pic = soup.select_one('meta[property="og:image"]')
        return {'list': [{
            'vod_id': url,
            'vod_name': title.get('content', '') or title.get_text(' ', strip=True) if title else '',
            'vod_pic': pic.get('content', '') if pic else '',
            'vod_play_from': 'MissAV.app',
            'vod_play_url': '播放$' + url,
        }]}

    def playerContent(self, flag, id, vipFlags):
        page_url = urljoin(self.HOST, str(id or ''))
        html = self._get(page_url)
        match = re.search(r'var\s+player_aaaa\s*=\s*(\{.*?\})\s*;?\s*</script>', html, re.S)
        if not match:
            return {'parse': 0, 'url': ''}
        try:
            data = json.loads(match.group(1))
            url = urljoin(page_url, data.get('url') or '')
        except (ValueError, TypeError):
            return {'parse': 0, 'url': ''}
        if not self.isVideoFormat(url):
            return {'parse': 0, 'url': ''}
        return {'parse': 0, 'playUrl': '', 'url': url,
                'header': {'User-Agent': self.headers['User-Agent'], 'Referer': page_url}}
