"""Run inside the official Git working tree after committing reviewed source changes."""
import re, subprocess, sys
from pathlib import Path

def git(*args, capture=True):
    return subprocess.run(['git',*args],check=True,text=True,stdout=subprocess.PIPE if capture else None).stdout.strip() if capture else subprocess.run(['git',*args],check=True)

def main():
    root=Path(git('rev-parse','--show-toplevel'))
    if root!=Path.cwd().resolve():raise ValueError('请从仓库根目录运行')
    if git('remote','get-url','origin').lower() not in ('https://github.com/kcrazyzhang/wh3lm.git','https://github.com/kcrazyzhang/wh3lm','git@github.com:kcrazyzhang/wh3lm.git','git@github.com:kcrazyzhang/wh3lm'):raise ValueError('origin 不是 WH3LM 正式仓库')
    if git('branch','--show-current')!='main' or git('status','--porcelain'):raise ValueError('请先在 main 分支审核并提交全部修改，保持工作区干净')
    v=re.search(r"^VERSION\s*=\s*'([0-9]+\.[0-9]+\.[0-9]+)'",(root/'web_backend.py').read_text(encoding='utf-8'),re.M)
    if not v:raise ValueError('无法识别版本')
    tag='v'+v[1];notes=(root/'CHANGELOG.md').read_text(encoding='utf-8')
    if not re.search(r'^#{1,3}\s+[^\n]*\b[vV]?'+re.escape(v[1])+r'\b',notes,re.M):raise ValueError('CHANGELOG 缺少当前版本标题')
    if not (root/'.github/workflows/build-windows.yml').is_file():raise ValueError('缺少发布工作流')
    git('fetch','origin','--tags',capture=False)
    if git('tag','--list',tag):raise ValueError('版本标签已存在，禁止覆盖：'+tag)
    if subprocess.run(['git','merge-base','--is-ancestor','origin/main','HEAD']).returncode:raise ValueError('本地 main 未包含远程最新提交')
    print('待发布：',tag,'提交：',git('rev-parse','HEAD'))
    subprocess.run([sys.executable,'-m','unittest','discover','-p','test_*.py'],check=True)
    if git('status','--porcelain'):raise ValueError('测试后工作区有变化，停止发布')
    if input('确认推送源码和版本标签？输入 '+tag+'：').strip()!=tag:print('取消');return
    git('tag','-a',tag,'-m','WH3LM '+tag,capture=False)
    try:git('push','--atomic','origin','HEAD:refs/heads/main','refs/tags/'+tag,capture=False)
    except subprocess.CalledProcessError:
        print('推送未确认成功。请核对远程标签；不要强制推送。');raise
    print('已推送。构建和发布结果请查看：https://github.com/KCrazyZhang/WH3LM/actions')
if __name__=='__main__':
    try:main()
    except Exception as e:print('发布停止：',e);sys.exit(1)
