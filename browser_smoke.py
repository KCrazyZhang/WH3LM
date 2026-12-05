"""Optional Chromium browser smoke: pip install playwright; set CHROMIUM_PATH if needed."""
import os, threading, functools, http.server
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parent
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a):pass
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(ROOT/'frontend')));threading.Thread(target=server.serve_forever,daemon=True).start()
try:
    with sync_playwright() as p:
        opts={'headless':True};exe=os.environ.get('CHROMIUM_PATH')
        if exe:opts['executable_path']=exe
        browser=p.chromium.launch(**opts);page=browser.new_page(viewport={'width':1500,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        
        # Offline DOM fixture: no browser navigation or network access.
        html=(ROOT/'frontend/index.html').read_text(encoding='utf-8')
        import re
        html=re.sub(r'<meta http-equiv="Content-Security-Policy"[^>]+>','',html)
        html=html.replace('<link rel="stylesheet" href="style.css">','<style>'+ (ROOT/'frontend/style.css').read_text(encoding='utf-8')+'</style>').replace('<script type="module" src="app.mjs"></script>','')
        page.set_content(html)
        parser=(ROOT/'frontend/workshopBbcode.mjs').read_text(encoding='utf-8').replace('export const ','const ')
        mock=(ROOT/'frontend/demo.mjs').read_text(encoding='utf-8').replace('export function ','function ')
        app=(ROOT/'frontend/app.mjs').read_text(encoding='utf-8').replace("import {renderWorkshopBbcode} from './workshopBbcode.mjs';",'').replace("const demo=new URLSearchParams(location.search).has('demo');",'const demo=true;').replace("const {createDemo}=await import('./demo.mjs');",'')
        page.evaluate('(async()=>{'+parser+'\n'+mock+'\n'+app+'\n})()')
        page.wait_for_selector('#resources .card');page.wait_for_function("[...document.querySelectorAll('#resources .thumb img')].some(i=>!i.hidden&&i.complete&&i.naturalWidth>0)");page.locator('#resources .card').first.click();page.wait_for_selector('#sources .srow');assert page.locator('#sources .srow').count()==4;page.locator('#sources .srow').nth(1).click();page.wait_for_function("document.getElementById('title').textContent.includes('SCM 独立汉化')");assert page.locator('#sources .srow').count()==4
        page.locator('#resources .card').first.click();page.wait_for_function("document.getElementById('title').textContent.includes('Marienburg')");page.locator('#resources .card').first.drag_to(page.locator('#collection'));page.wait_for_selector('#collection .card');assert page.locator('#collection .card').count()==1;page.wait_for_function("document.querySelector('#collection .thumb img')?.naturalWidth>0");page.wait_for_function("!document.getElementById('cover').hidden&&document.getElementById('cover').naturalWidth>0")
        page.locator('#collection .card').first.drag_to(page.locator('#resources'));page.wait_for_function("document.querySelectorAll('#collection .card').length===0")
        page.locator('#resources .card').first.click();page.click('#choose');page.wait_for_selector('#dialog[open]');page.locator('input[name=choice]').nth(2).check();page.get_by_role('button',name='确认选择').click();page.wait_for_selector('#collection .card');assert '手动' in page.locator('#collection .card').inner_text();page.click('#sortsource');page.click('#sortadd');page.locator('#debug').check();page.wait_for_selector('#debugtools:not([hidden])');page.click('#settings');source=page.locator('.settingfields select');assert source.count()==1;source.select_option('whmm');assert page.get_by_text('WHMM 配置文件',exact=True).is_visible();source.select_option('official');assert page.get_by_text('官方播放集目录',exact=True).is_visible();source.select_option('wyccc');assert page.get_by_text('Wyccc 数据目录',exact=True).is_visible();page.get_by_role('button',name='DEBUG 模式').click();assert page.get_by_text('启用 DEBUG 模式',exact=True).is_visible();page.get_by_role('button',name='取消').click();page.locator('#resources .card').first.click();page.wait_for_timeout(300);assert not errors,errors
        if os.environ.get('PREVIEW_PATH'):page.screenshot(path=os.environ['PREVIEW_PATH']);
        page.set_viewport_size({'width':1080,'height':680});page.wait_for_timeout(100);print('footer bounds',page.locator('footer').evaluate('(e)=>[e.scrollWidth,e.clientWidth]'));assert page.locator('#generate').bounding_box()['x']+page.locator('#generate').bounding_box()['width']<=1080
        browser.close();print('Browser smoke passed: source switching, scroll, bidirectional drag, manual source, sorting, DEBUG, settings')
finally:server.shutdown()
