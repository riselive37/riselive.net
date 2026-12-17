"""Structural checks for both preview layouts. Python 3 standard library."""
import sys,json,re,subprocess
from pathlib import Path
from urllib.parse import urlsplit
from html.parser import HTMLParser
from xml.etree import ElementTree
class Scan(HTMLParser):
 def __init__(self,p):
  super().__init__();self.tags=[];self.feed(p.read_text());self.close()
 def handle_starttag(self,t,a):self.tags.append((t,dict(a)))
def audit(root,release=False):
 if not __debug__:raise RuntimeError("検査を省略できません")
 root=root.resolve()
 pages={p:Scan(p).tags for p in root.rglob('*.html')}
 assert pages
 ids={p:[a['id'] for t,a in tags if 'id' in a] for p,tags in pages.items()}
 details={}
 if (root/'articles.js').exists():
  data=json.loads((root/'articles.js').read_text().split('=',1)[1].rstrip(';\n'))
  details={x['id'] for x in data}
  for x in data:
   assert x['html'].count('<h1>')==1 and '試作確認用' in x['html']
   assert set(re.findall(r'article.html\?id=([\w-]+)',x['html']))<=details
 titles=set();descs=set();canon=set();links=0
 for p,tags in pages.items():
  s=p.read_text()
  assert len(ids[p])==len(set(ids[p])),p
  assert len([1 for t,a in tags if t=='h1'])==1
  assert len([1 for t,a in tags if t=='main'])==1
  meta={a.get('name') or a.get('property'):a.get('content') for t,a in tags if t=='meta'}
  assert ('noindex' in meta.get('robots',''))==(not release or p.name=='404.html') and meta['viewport']
  assert meta['description'] and meta['description'] not in descs,p
  descs.add(meta['description'])
  title=re.search('<title>(.*?)</title>',s)[1]
  assert title not in titles; titles.add(title)
  if p.name not in ('404.html','article.html'):
   url=next(a['href'] for t,a in tags if a.get('rel')=='canonical')
   assert url==meta['og:url'] and url not in canon and meta['og:title'] and meta['og:image'].startswith('https://')
   canon.add(url);json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',s)[1])
  assert not re.search(r'works\.do|tel:|microcms\.io|googletagmanager|API[_-]KEY',s,re.I)
  assert 'https://lin.ee/6ra9heF' in s and 'mailto:info@riselive.net' in s
  prev=0
  for t,a in tags:
   if t in ['h1','h2','h3','h4']:
    level=int(t[1]);assert level<=prev+1,(p,t);prev=level
   if t=='form':assert a.get('method')=='dialog'
   if t=='img':
    assert 'alt' in a
    if 'assets/' in a['src'] and '/news/' not in str(p):assert a.get('width') and a.get('height')
   if 'data-show' in a:assert 'pop-'+a['data-show'] in ids[p]
   for k in ['aria-controls','aria-labelledby']:
    for val in a.get(k,'').split():assert val in ids[p],(p,val)
   for k in ['href','src']:
    if k not in a: continue
    u=urlsplit(a[k]);links+=1
    if u.scheme:assert u.scheme in ('https','mailto');continue
    path=(root/u.path[1:] if u.path.startswith('/') else p.parent/u.path if u.path else p).resolve()
    if path.is_dir():path=path/'index.html'
    assert root in path.parents and path.is_file(),(p,path)
    if u.fragment:assert u.fragment in ids[path],(p,u.fragment)
    if u.path and path.name=='article.html':assert u.query[3:] in details
 if root/'works/index.html' in pages:
  def work_ids(path):
   return [a['data-work-id'] for _,a in pages[path] if 'data-work-id' in a]
  featured=work_ids(root/'index.html')
  listed=work_ids(root/'works/index.html')
  assert len(featured)==3 and featured==listed[:3] and len(set(listed))==len(listed),'制作実績の掲載順を確認'
 for p in root.rglob('*.js'):subprocess.run(['node','--check',str(p)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 if (root/'sitemap.xml').exists():
  assert {e.text for e in ElementTree.parse(root/'sitemap.xml').iter() if e.tag.endswith('}loc')}==canon
 print('OK pages',len(pages),'refs',links,'canonical',len(canon),'scripts',len(list(root.rglob('*.js'))))
if __name__=='__main__':audit(Path(sys.argv[1] if len(sys.argv)>1 else 'templates'))
