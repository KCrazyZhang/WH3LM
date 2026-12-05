import os, sys, webbrowser

def item_uri(wid,client=True):
    wid=str(wid)
    if not wid.isascii() or not wid.isdigit() or not 1<=int(wid)<2**64:raise ValueError('没有有效工坊ID')
    return ('steam://url/CommunityFilePage/' if client else 'https://steamcommunity.com/sharedfiles/filedetails/?id=')+wid

def open_item(wid,client=True):
    url=item_uri(wid,client)
    if client and sys.platform=='win32':os.startfile(url)
    elif not webbrowser.open(url):raise OSError('无法打开链接，请检查 Steam 客户端或浏览器')
