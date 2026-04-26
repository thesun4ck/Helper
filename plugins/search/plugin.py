"""
Search plugin — web search and result opening via Brave browser.
Voice commands:
  "найди <запрос>"          — search in browser
  "открой первый результат" — open first search result
"""

import os
import re
import urllib.parse
import urllib.request
from core.plugin_base import PluginBase

BRAVE_PATH = r'C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe'
SEARCH_ENGINE = 'https://www.google.com/search?q='


class Plugin(PluginBase):
    name = 'search'
    version = '1.0.0'
    description = 'Web search via voice — Google + Brave'

    def __init__(self, engine):
        super().__init__(engine)
        self._last_query = None

    def on_load(self):
        self.subscribe('voice.heard', self._on_voice)
        self.logger.info('Search plugin loaded.')

    def on_unload(self):
        self.bus.unsubscribe('voice.heard', self._on_voice)

    def _on_voice(self, text: str):
        text = text.lower().strip()

        if text.startswith('найди') or text.startswith('найти'):
            query = re.sub(r'^(найди|найти)\s+', '', text).strip()
            if query:
                self._search(query)
            return

        if 'первый результат' in text or 'первую ссылку' in text or ('открой первый' in text):
            self._open_first_result()
            return

    def _search(self, query: str):
        self._last_query = query
        url = SEARCH_ENGINE + urllib.parse.quote_plus(query)
        self._open_in_brave(url)
        self.logger.info(f'Search: {query}')
        self.emit('log.entry', level='info', message=f'Поиск: {query}', plugin=self.name)

    def _open_first_result(self):
        if not self._last_query:
            self.emit('log.entry', level='warning', message='Сначала скажите "найди ..."', plugin=self.name)
            return

        url = None
        try:
            url = self._fetch_first_result(self._last_query)
        except Exception as e:
            self.logger.error(f'Failed to fetch search results: {e}')

        if url:
            self._open_in_brave(url)
            self.logger.info(f'Opening first result: {url}')
            self.emit('log.entry', level='info', message=f'Открываю первый результат', plugin=self.name)
        else:
            search_url = SEARCH_ENGINE + urllib.parse.quote_plus(self._last_query)
            self._open_in_brave(search_url)
            self.emit('log.entry', level='warning', message='Не удалось найти результат, открываю поиск', plugin=self.name)

    def _fetch_first_result(self, query: str) -> str | None:
        url = SEARCH_ENGINE + urllib.parse.quote_plus(query)
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                           '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7',
        })
        with urllib.request.urlopen(req, timeout=8) as resp:
            html = resp.read().decode('utf-8', errors='ignore')

        patterns = [
            r'href="/url\?q=([^&"]+)&',
            r'href="/url\?q=(https?://[^&"]+)&',
            r'href="(https?://(?!www\.google\.|google\.|support\.google\.|accounts\.google\.|policies\.google\.)[^"]+)"',
        ]
        for pattern in patterns:
            for match in re.finditer(pattern, html):
                link = urllib.parse.unquote(match.group(1))
                if link.startswith('http'):
                    return link
        return None

    def _open_in_brave(self, url: str):
        brave = BRAVE_PATH
        if not os.path.isfile(brave):
            brave = 'brave'
        import subprocess
        subprocess.Popen([brave, url], creationflags=subprocess.DETACHED_PROCESS)
