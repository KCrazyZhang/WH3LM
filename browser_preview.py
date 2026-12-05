"""Start a local, mock-only UI preview. No desktop API is exposed."""
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
import webbrowser
if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(Path(__file__).resolve().parent/'frontend')))
    url=f'http://127.0.0.1:{server.server_port}/?demo=1'
    print('Open '+url+' ; Ctrl+C to stop.')
    webbrowser.open(url)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
