"""回文件给浏览器（服务处理请求时用）：界面文件、封面图带 ETag，没变就回 304 不重传；音频能只回一段（Range）。
FileReplies 是混入类：请求处理类继承它就有 _file(文件, 类型)、_audio(文件)；要求那个类有 _send(状态码, 内容, 类型, 额外的头, cache=) 和 _replied。
"""
import hashlib

from audio_info import mime


class FileReplies:
    def _file(self, f, ct):
        """封面图、界面文件：浏览器每次带着上回的标记（ETag）问一句，没变回 304、不重传；换了封面（比如开了封面池）、改了界面马上看到新的。"""
        st = f.stat()
        tag = '"' + hashlib.sha1(f'{f}|{st.st_size}|{st.st_mtime_ns}'.encode()).hexdigest()[:16] + '"'
        if self.headers.get('If-None-Match') == tag:
            return self._send(304, b'', ct, {'ETag': tag}, cache='private, no-cache')
        return self._send(200, f.read_bytes(), ct, {'ETag': tag}, cache='private, no-cache')

    def _audio(self, f):
        """音频：浏览器只要一段（Range）就回那一段，拖进度、悬停试听都靠它。"""
        size = f.stat().st_size
        start, end, code = 0, size - 1, 200
        rng = self.headers.get('Range')
        if rng and rng.startswith('bytes=') and ',' not in rng:
            a, _, b = rng[6:].partition('-')
            try:
                if a == '':
                    start, end = max(0, size - int(b)), size - 1
                else:
                    start = int(a)
                    end = min(int(b), size - 1) if b else size - 1
            except ValueError:
                return self._send(416, b'', 'text/plain', {'Content-Range': f'bytes */{size}'})
            if start > end or start >= size:
                return self._send(416, b'', 'text/plain', {'Content-Range': f'bytes */{size}'})
            code = 206
        length = end - start + 1
        self._replied = True
        self.send_response(code)
        self.send_header('Content-Type', mime(f))
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Length', str(length))
        self.send_header('Cache-Control', 'no-store')
        if code == 206:
            self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
        self.end_headers()
        if self.command == 'HEAD':
            return
        with f.open('rb') as fh:
            fh.seek(start)
            left = length
            while left > 0:
                chunk = fh.read(min(64 * 1024, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)
