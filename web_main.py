from pathlib import Path
import datetime
import os
import sys
import updater
import traceback
from web_backend import API,VERSION

def _log_path():
    """Writable per-user log location; never inside the install directory."""
    base=Path(os.environ.get('LOCALAPPDATA') or Path.home()/'.cache')/'WH3LM'/'logs'
    try: base.mkdir(parents=True,exist_ok=True)
    except OSError: pass
    return base/'wh3lm_error.log'

def _record(exc):
    """Record a fatal error and tell the user where the log went."""
    path=_log_path()
    try:
        with path.open('a',encoding='utf-8') as f:
            f.write(f"[{datetime.datetime.now().isoformat(timespec='seconds')}] WH3LM V{VERSION}\n")
            f.write(''.join(traceback.format_exception(type(exc),exc,exc.__traceback__)))
            f.write('\n')
    except OSError: pass
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None,f"WH3LM 发生错误：{exc}\n\n错误日志：{path}\n（请脱敏后再附到 GitHub Issue）",'WH3LM 错误',0x10)
    except Exception: pass

# Keep the exposed bridge limited to named operations, rather than exposing
# the window, settings, and other internal backend objects to JavaScript.
class DesktopBridge:
    def __init__(self, api):
        for name in ('bootstrap','save_settings','load','poll','invalidate_scan','scan','detail','thumbnail','add','choose','remove','file_action','open_url','browse','extra_pack','preview','generate','manual_action','diagnostics','report_folder','role','inventory','approve','clear_approvals','export_scan','update_status','update_check','update_configure','update_ignore','update_download','update_install','update_ready'):
            setattr(self,name,getattr(api,name))

def main():
    if len(sys.argv)==3 and sys.argv[1]=='--wh3lm-update-helper':
        return updater.helper_main(sys.argv[2])
    import webview
    api=API();page=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))/'frontend'/'index.html'
    api.window=webview.create_window('WH3LM · 汉化MOD管理器 V'+VERSION,str(page),js_api=DesktopBridge(api),width=1500,height=900,min_size=(1080,680))
    # Use the Edge Chromium backend on Windows; do not silently fall back to IE.
    webview.start(gui='edgechromium' if sys.platform=='win32' else None,http_server=True,debug=False)

if __name__=='__main__':
    try: code=main()
    except BaseException as exc:
        _record(exc)
        raise
    # Propagate the updater helper's status (0 = ok, 1 = failed, 2 = invalid args).
    sys.exit(code or 0)
