"""Local preview. The personal textbook stays outside the static directory."""
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
import os,sys,json,re
from urllib.parse import urlparse

root=Path(__file__).resolve().parent
os.chdir(root)
book=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else next((Path.home()/'iCloudDrive'/'下载').glob('C Primer Plus*第6版*.pdf'),root/'primer.pdf')
textfile=root.parents[2]/'outputs'/'C-Primer-Plus-pages.txt'
pages=re.split(r'.*PDF [0-9]+ / 746.*',textfile.read_text(encoding='utf8')) if textfile.is_file() else []
class Site(SimpleHTTPRequestHandler):
    extensions_map={**SimpleHTTPRequestHandler.extensions_map,'.mjs':'text/javascript'}
    def list_directory(self,path):
        self.send_error(403)
    def do_POST(self):
        if self.headers.get('Host') not in ('127.0.0.1:5205','localhost:5205') or self.path!='/find' or self.headers.get('X-Local')!='reader' or len(pages)!=747:
            self.send_error(404)
            return
        term=self.rfile.read(min(512,int(self.headers.get('Content-Length',0)))).decode('utf8','ignore').strip().lower()
        hits=[]
        if term:
            for n,page in enumerate(pages[1:],1):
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
        if self.headers.get('Host') not in ('127.0.0.1:5205','localhost:5205'):
            self.send_error(403)
            return
        if urlparse(self.path).path=='/textbook.pdf':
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
    print('http://127.0.0.1:5205/')
    ThreadingHTTPServer(('127.0.0.1',5205), Site).serve_forever()
