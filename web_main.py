"""Desktop launcher with diagnostics before importing app/GUI modules."""
from pathlib import Path
import datetime
import os
import sys
import tempfile
import threading
import traceback

VERSION='0.7.1'

def _log_path():
    for base in (Path(os.environ.get('LOCALAPPDATA') or Path.home()/'.cache')/'WH3LM'/'logs', Path(tempfile.gettempdir())/'WH3LM'/'logs'):
        try:
            base.mkdir(parents=True,exist_ok=True)
            path=base/'startup_error.log'
            with path.open('a',encoding='utf-8'):pass
            return path
        except OSError:continue
    return None

def _log(message):
    path=_log_path()
    if path:
        try:
            with path.open('a',encoding='utf-8') as f:
                f.write(f'[{datetime.datetime.now().isoformat(timespec="seconds")}] {message}\n')
        except OSError:pass
    return path

def _record(exc, *, dialog=True):
    path=_log('FATAL '+''.join(traceback.format_exception(type(exc),exc,exc.__traceback__)))
    if dialog and sys.platform=='win32':
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None,f'WH3LM 启动失败：{exc}\n\n诊断日志：{path or "无法写入"}\n请将日志提交给开发者。请检查 Edge WebView2 Runtime 是否正常安装。','WH3LM 启动错误',0x10)
        except Exception:pass

class DesktopBridge:
    def __init__(self, api):
        for name in ('bootstrap','save_settings','load','poll','invalidate_scan','scan','detail','thumbnail','add','choose','remove','file_action','open_url','browse','extra_pack','preview','generate','manual_action','diagnostics','report_folder','role','inventory','approve','clear_approvals','export_scan','update_status','update_check','update_configure','update_ignore','update_download','update_install','update_ready'):
            setattr(self,name,getattr(api,name))

def main():
    _log(f'WH3LM V{VERSION} start | Python {sys.version.split()[0]} | {sys.platform} | frozen={getattr(sys,"frozen",False)}')
    _log('Importing updater')
    import updater
    if len(sys.argv)==3 and sys.argv[1]=='--wh3lm-update-helper':
        return updater.helper_main(sys.argv[2])
    _log('Importing desktop backend')
    from web_backend import API, VERSION as backend_version
    if backend_version!=VERSION:raise RuntimeError('Launcher/backend version mismatch')
    _log('Importing pywebview')
    import webview
    page=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))/'frontend'/'index.html'
    if not page.is_file():raise FileNotFoundError('Missing bundled frontend: '+str(page))
    _log('Frontend and imports OK')
    if '--diagnose' in sys.argv:
        _log('Diagnostic import check completed; WebView2 rendering not tested.')
        return 0
    try:
        if updater.migrate_legacy_filename(VERSION):
            _log('Correcting outdated EXE version filename; updater will restart')
            return 0
    except Exception as exc:
        _log('Filename correction unavailable; continuing normally: '+str(exc))
    _log('Initializing backend')
    api=API()
    _log('Creating window')
    api.window=webview.create_window('KCrazyZ的汉化MOD管理器 V'+VERSION,str(page),js_api=DesktopBridge(api),width=1500,height=900,min_size=(1080,680))
    loaded=threading.Event()
    def on_loaded():
        loaded.set();_log('Frontend loaded')
    api.window.events.loaded += on_loaded
    _log('Starting Edge Chromium UI')
    webview.start(gui='edgechromium' if sys.platform=='win32' else None,http_server=True,debug=False)
    if not loaded.is_set():raise RuntimeError('Window closed before frontend loaded; inspect startup log / WebView2 Runtime')
    _log('Window closed normally')
    return 0

def run():
    # PyInstaller --windowed has no stdout/stderr. Capture framework diagnostics.
    stream=None
    try:
        path=_log_path()
        if path and (sys.stderr is None or sys.stdout is None):
            stream=path.open('a',encoding='utf-8',buffering=1)
            if sys.stderr is None:sys.stderr=stream
            if sys.stdout is None:sys.stdout=stream
        def thread_error(args):
            _record(args.exc_value,dialog=False)
        threading.excepthook=thread_error
        return main() or 0
    except BaseException as exc:
        _record(exc,dialog='--diagnose' not in sys.argv and '--wh3lm-update-helper' not in sys.argv)
        return 1
    finally:
        if stream:stream.flush()

if __name__=='__main__':
    sys.exit(run())
