"""Limited Steam BBCode rendering in Tk Text. No script/HTML execution.
Remote images are optional; fetched off the UI thread, with limits and stale-view protection.
"""
import re, io, queue, threading, urllib.request, urllib.parse, socket, ipaddress, webbrowser
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from html.parser import HTMLParser

TAG=re.compile(r'\[(/?)(h[1-6]|b|i|u|s|strike|list|olist|\*|url|img|quote|code|spoiler|hr|table|tr|td|th)(?:=([^\]]*))?\]',re.I)
IMG=re.compile(r'\[img(?:=[^\]]*)?\]\s*(.*?)\s*\[/img\]',re.I|re.S)
URL=re.compile(r'\[url(?:=([^\]]*))?\](.*?)\[/url\]',re.I|re.S)
def http_url(s):
    s=unescape(str(s)).strip().strip('"\'')
    try:
        p=urllib.parse.urlsplit(s)
        return s if p.scheme in ('http','https') and p.hostname and not p.username and not p.password else ''
    except ValueError:return ''

def public_image_url(s):
    url=http_url(s)
    if not url or urllib.parse.urlsplit(url).scheme!='https':raise ValueError('仅支持 HTTPS 图片')
    p=urllib.parse.urlsplit(url)
    if p.port not in (None,443):raise ValueError('不支持非标准端口')
    for x in socket.getaddrinfo(p.hostname,443,type=socket.SOCK_STREAM):
        if not ipaddress.ip_address(x[4][0]).is_global:raise ValueError('非公开地址')
    return url
class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        public_image_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def fetch_image(url):
    from PIL import Image,ImageOps
    url=public_image_url(url)
    op=urllib.request.build_opener(Redirect())
    with op.open(urllib.request.Request(url,headers={'User-Agent':'WH3LM/0.5.3','Accept':'image/*'}),timeout=7) as r:
        if not r.headers.get_content_type().startswith('image/'):raise ValueError('非图片内容')
        raw=r.read(6*1024*1024+1)
    if len(raw)>6*1024*1024:raise ValueError('图片过大')
    with Image.open(io.BytesIO(raw)) as im:
        if im.width*im.height>20_000_000:raise ValueError('图片像素过多')
        out=ImageOps.exif_transpose(im).convert('RGBA');out.thumbnail((900,900));return out

class HTMLtoBB(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.out=[];self.skip=0
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in ('script','style'):self.skip+=1;return
        if self.skip:return
        if tag in ('p','div','br'):self.out.append('\n')
        elif tag=='img':self.out.append('[img]'+str(a.get('src',''))+'[/img]')
        elif tag=='a':self.out.append('[url='+str(a.get('href',''))+']')
        elif tag=='li':self.out.append('[*]')
        elif tag in ('strong','em','ul','ol'):self.out.append('['+{'strong':'b','em':'i','ul':'list','ol':'olist'}[tag]+']')
        elif tag in ('h1','h2','h3','h4','h5','h6','b','i','u','s','table','tr','td','th'):self.out.append('['+tag+']')
    def handle_endtag(self,tag):
        if tag in ('script','style'):self.skip=max(0,self.skip-1);return
        if self.skip:return
        if tag in ('p','div','li'):self.out.append('\n')
        elif tag in ('a','strong','em','ul','ol'):self.out.append('[/'+{'a':'url','strong':'b','em':'i','ul':'list','ol':'olist'}[tag]+']')
        elif tag in ('h1','h2','h3','h4','h5','h6','b','i','u','s','table','tr','td','th'):self.out.append('[/'+tag+']')
    def handle_data(self,data):
        if not self.skip:self.out.append(data)

def normalize(text):
    text=str(text or '暂无本地缓存简介')[:500_000]
    if re.search(r'<(?:img|a|p|div|h[1-6]|br|strong|b|ul|li|em|script|style)\b',text,re.I):
        p=HTMLtoBB();p.feed(text);text=''.join(p.out)
    return text

class RichDescription:
    def __init__(self,widget,enabled=lambda:True):
        import tkinter.font as f
        self.w=widget;self.enabled=enabled;self.generation=0;self.photos=[];self.cache=OrderedDict();self.pending=queue.Queue();self.executor=ThreadPoolExecutor(max_workers=3);self.key=None;self.links=[];self.counter=0;self.futures=[]
        base=f.Font(font=widget.cget('font'));self.fonts=[base]
        for tag,kw in [('b',{'weight':'bold'}),('i',{'slant':'italic'}),('code',{'family':'Consolas'}),*[(f'h{i}',{'size':max(abs(base['size']),15-i),'weight':'bold'}) for i in range(1,7)]]:
            ft=base.copy();ft.configure(**kw);self.fonts.append(ft);widget.tag_configure(tag,font=ft)
        widget.tag_configure('u',underline=True);widget.tag_configure('s',overstrike=True);widget.tag_configure('strike',overstrike=True);widget.tag_configure('quote',lmargin1=14,lmargin2=14,foreground='#b5a598');widget.tag_configure('image_note',foreground='#b5a598');widget.tag_configure('link',foreground='#dfb77c',underline=True)
        widget.after(80,self.poll);widget.bind('<Destroy>',lambda e:self.executor.shutdown(wait=False,cancel_futures=True) if e.widget==widget else None,add='+')
    def poll(self):
        while True:
            try:g,mark,url,im=self.pending.get_nowait()
            except queue.Empty:break
            if im is not None:
                self.cache[url]=im;self.cache.move_to_end(url)
                while len(self.cache)>20:self.cache.popitem(last=False)
            if g==self.generation and mark in self.w.mark_names():self.replace(mark,im,url)
        self.w.after(80,self.poll)
    def replace(self,mark,im,url):
        w=self.w;end=mark+'_end';w.configure(state='normal');w.delete(mark,end)
        if im is not None:
            from PIL import ImageTk
            im=im.copy();im.thumbnail((max(120,min(480,w.winfo_width()-25)),500));photo=ImageTk.PhotoImage(im,master=w);self.photos.append(photo);w.image_create(mark,image=photo)
        else:w.insert(mark,'[图片无法加载，点击打开]',self.link(url))
        w.mark_unset(mark,end);w.configure(state='disabled')
    def link(self,url):
        url=http_url(url)
        if not url:return ('image_note',)
        tag='link_'+str(len(self.links));self.links.append(tag);self.w.tag_bind(tag,'<Button-1>',lambda e,u=url:webbrowser.open(u));self.w.tag_bind(tag,'<Enter>',lambda e:self.w.configure(cursor='hand2'));self.w.tag_bind(tag,'<Leave>',lambda e:self.w.configure(cursor=''));return ('link',tag)
    def render(self,text,key=None):
        w=self.w;enabled=self.enabled();key=(key,text,enabled)
        if key==self.key:return
        self.key=key;self.generation+=1;self.photos=[];
        for future in self.futures:future.cancel()
        self.futures=[];w.configure(state='normal');w.delete('1.0','end');w.mark_unset(*[m for m in w.mark_names() if m.startswith('img_')]);
        for tag in self.links:w.tag_delete(tag)
        self.links=[];self.counter=0;text=normalize(text);stack=[];pos=0
        def insert(s,tags=()):w.insert('end',unescape(s),tuple(stack)+tuple(tags))
        while pos<len(text):
            m=TAG.search(text,pos)
            if not m:insert(text[pos:]);break
            insert(text[pos:m.start()]);pos=m.end();closing,tag,arg=m.groups();tag=tag.lower()
            if tag=='img' and not closing:
                full=IMG.match(text,m.start())
                if full:
                    pos=full.end();url=http_url(full.group(1));insert('\n');mark='img_'+str(self.counter);self.counter+=1
                    if not url:insert('[无效图片链接]')
                    elif not enabled or self.counter>24:insert('[查看图片]',self.link(url))
                    else:
                        w.mark_set(mark,'end-1c');w.mark_gravity(mark,'left');insert('[图片加载中…]',('image_note',));w.mark_set(mark+'_end','end-1c');w.mark_gravity(mark+'_end','left');g=self.generation
                        if url in self.cache:self.pending.put((g,mark,url,self.cache[url]))
                        else:
                            def work(g=g,mark=mark,url=url):
                                try:im=fetch_image(url)
                                except Exception:im=None
                                self.pending.put((g,mark,url,im))
                            self.futures.append(self.executor.submit(work))
                    insert('\n');continue
            if tag=='url' and not closing:
                full=URL.match(text,m.start())
                if full:
                    pos=full.end();label=full.group(2);insert(TAG.sub('',label),self.link(full.group(1) or label));continue
            if tag=='*':insert('\n• ');continue
            if tag in ('hr','tr','list','olist','table'):insert('\n' if tag!='hr' else '\n────────────\n');continue
            if tag in ('td','th'):
                if closing:insert('    ')
                continue
            if tag.startswith('h') or tag=='quote':insert('\n')
            if closing:
                if tag in stack:stack.remove(tag)
            elif tag in ('b','i','u','s','strike','quote','code','h1','h2','h3','h4','h5','h6'):stack.append(tag)
        w.configure(state='disabled');w.yview_moveto(0)
