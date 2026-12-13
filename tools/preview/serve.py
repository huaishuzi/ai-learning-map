"""Local preview. The personal textbook stays outside the static directory."""
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
import os,sys,json,re
from urllib.parse import urlparse, parse_qs
from io import BytesIO

project=Path(__file__).resolve().parents[2]
sys.path.insert(0, str(project/'tools'/'importer'))
from bookpack import catalog, LIBRARY

root=project/'frontend'
port=int(os.environ.get('STUDIO_PORT','5205'))
hosts=(f'127.0.0.1:{port}',f'localhost:{port}')
book=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else next((Path.home()/'iCloudDrive'/'下载').glob('C Primer Plus*第6版*.pdf'),root/'primer.pdf')
textfile=project.parent/'outputs'/'C-Primer-Plus-pages.txt'
class Site(SimpleHTTPRequestHandler):
    extensions_map={**SimpleHTTPRequestHandler.extensions_map,'.mjs':'text/javascript'}
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(root), **kwargs)

    def list_directory(self,path):
        self.send_error(403)
    def send_head(self):
        if self.headers.get('Host') not in hosts:
            self.send_error(403)
            return
        url=urlparse(self.path)
        if url.path in ('/', '/index.html'):
            key=parse_qs(url.query).get("book", [""])[0]
            payload=json.dumps(catalog(key)).replace("<", "\\u003c")
            html=(root/"index.html").read_text(encoding="utf8")
            data=html.replace('<!--library-->', '<script>window.studioLibrary='+payload+'</script>').encode()
            self.send_response(200)
            self.send_header('Content-Type','text/html; charset=utf-8')
            self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store')
            self.end_headers()
            return BytesIO(data)
        if url.path == '/primer-pages.txt':
            if not textfile.is_file():
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type','text/plain; charset=utf-8')
            self.send_header('Content-Length',str(textfile.stat().st_size))
            self.send_header('Cross-Origin-Resource-Policy','same-origin')
            self.send_header('Cache-Control','private, no-store')
            self.end_headers()
            return textfile.open('rb')
        asset=re.fullmatch(r"/books/([a-f0-9]{64})/(book\.pdf|cover\.jpg|pages\.json)",url.path)
        if asset:
            folder=LIBRARY/asset[1]
            file=folder/asset[2]
            if folder.is_symlink() or file.is_symlink() or not file.is_file():
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type',self.guess_type(str(file)))
            self.send_header('Content-Length',str(file.stat().st_size))
            self.send_header('Cross-Origin-Resource-Policy','same-origin')
            self.send_header('Cache-Control','private, no-store')
            self.end_headers()
            return file.open("rb")
        if url.path=='/textbook.pdf':
            if not book.is_file() or book.suffix.lower()!='.pdf':
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type','application/pdf')
            self.send_header('Cross-Origin-Resource-Policy','same-origin')
            self.send_header('Cache-Control','private, no-store')
            self.send_header('Content-Length',str(book.stat().st_size))
            self.end_headers()
            return book.open('rb')
        return super().send_head()
if __name__=='__main__':
    print(f'http://127.0.0.1:{port}/')
    ThreadingHTTPServer(('127.0.0.1',port), Site).serve_forever()
