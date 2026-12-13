"""Local preview. The personal textbook stays outside the static directory."""
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
import os,sys,json,re
from urllib.parse import urlparse, parse_qs
from bookpack import catalog, LIBRARY, ID, read_pack
from io import BytesIO

root=Path(__file__).resolve().parent
os.chdir(root)
port=int(os.environ.get('STUDIO_PORT','5205'))
hosts=(f'127.0.0.1:{port}',f'localhost:{port}')
book=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else next((Path.home()/'iCloudDrive'/'下载').glob('C Primer Plus*第6版*.pdf'),root/'primer.pdf')
textfile=root.parents[2]/'outputs'/'C-Primer-Plus-pages.txt'
pages=re.split(r'.*PDF [0-9]+ / 746.*',textfile.read_text(encoding='utf8')) if textfile.is_file() else []
class Site(SimpleHTTPRequestHandler):
    extensions_map={**SimpleHTTPRequestHandler.extensions_map,'.mjs':'text/javascript'}
    def list_directory(self,path):
        self.send_error(403)
    def do_POST(self):
        if self.headers.get('Host') not in hosts or urlparse(self.path).path!='/find' or self.headers.get('X-Local')!='reader':
            self.send_error(404)
            return
        selected=parse_qs(urlparse(self.path).query).get("book", [""])[0]
        texts=pages[1:]
        if selected:
            if not ID.fullmatch(selected) or (LIBRARY/selected).is_symlink():
                self.send_error(404)
                return
            try:
                folder=LIBRARY/selected
                read_pack(folder)
                texts=json.loads((folder/"pages.json").read_text(encoding="utf8"))
            except (ValueError, OSError, KeyError, TypeError):
                self.send_error(404)
                return
        elif len(pages)!=747:
            self.send_error(404)
            return
        term=self.rfile.read(min(512,int(self.headers.get('Content-Length',0)))).decode('utf8','ignore').strip().lower()
        hits=[]
        if term:
            for n,page in enumerate(texts,1):
                text=' '.join(page.split())
                pos=text.lower().find(term)
                if pos>=0:
                    hits.append([n,text[max(0,pos-16):pos+52]])
        body=json.dumps(hits,ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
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
        asset=re.fullmatch(r"/books/([a-f0-9]{64})/(book\.pdf|cover\.jpg)",url.path)
        if asset:
            folder=LIBRARY/asset[1]
            file=folder/asset[2]
            if folder.is_symlink() or file.is_symlink() or not file.is_file():
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type','application/pdf' if file.suffix=='.pdf' else 'image/jpeg')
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
