"""Generate a NEW disposable, directory-based review tree. No hosting operations."""
from content import *
from seo import decorate,route,origin,labels
from tempfile import TemporaryDirectory
import shutil,argparse
import migration,portfolio
def paths(s):
 def path(m):
  attr,v=m.groups()
  if v.startswith('article.html?id='):v='/news/'+v.split('=')[-1]+'/'
  elif v.split('#')[0] in [n+'.html' for n in ['index',*labels]]:v=route(v.split('.')[0])+('#'+v.split('#')[1] if '#' in v else '')
  elif v.startswith('assets/') or re.fullmatch('[a-z-]+\.(js|css|ico|png)',v):v='/'+v
  return attr+'="'+v+'"'
 return re.sub(r'\b(src|href)="([^"]+)"',path,s)
def articles(x):
 s=(D/'article.html').read_text()
 s=re.sub('<script defer src="articles.js".*?</script><script defer src="article.js"[^>]*></script>','',s)
 s=re.sub('<title>.*?</title>',lambda m:'<title>'+esc(x['title'])+'｜Rise</title>',s)
 s=re.sub('name="description" content="[^"]*"',lambda m:'name="description" content="'+esc(x['description'])+'"',s)
 s=re.sub('<article class="reading wrap">.*?</article>',lambda m:'<article class="reading wrap">'+x['html']+'</article>',s,flags=re.S)
 s=s.replace('>記事詳細</span>','>'+('支援事例' if x['caseStudy'] else '記事詳細')+'</span>')
 return decorate(s,'news/'+x['id'],x)
def case_link(s, posts):
 # Bind to the approved article only while it is published. The original
 # dialog, search link and enquiry action remain accessible in either state.
 stories=[p for p in posts if p['caseStudy']]
 if not stories:return s
 require(len(stories)==1 and stories[0]['id']==migration.HITA_STORY_ID and
         migration.HITA_STORY_ID not in migration.MIGRATION_IDS and
         migration.CASE_CATEGORY_ID,'支援事例の対応が未確定です')
 start=s.index('<dialog id="pop-wood"')
 end=s.index('</dialog>',start)
 dialog=s[start:end]
 anchor='<a class="more" href="https://hitasugi.jp/productsearch/">'
 require(dialog.count(anchor)==1 and '日田木材協同組合' in dialog,'事例のリンク位置を確認')
 link='<a class="more" href="article.html?id='+stories[0]['id']+'">支援事例の詳細を読む</a>'
 return s[:start]+dialog.replace(anchor,link+anchor)+s[end:]

def build(out,posts,release=False,validate=False,*,works=(),media_loader=portfolio.download):
 require(not out.exists() and not out.is_symlink(),'出力先は新規フォルダを指定')
 require(posts and not HELD_IDS.intersection(x['id'] for x in posts),'出力対象を確認')
 if release:
  for x in posts:check_body(x['body'])
 require(out.parent.is_dir() and D.resolve() not in out.resolve().parents,'出力先を確認')
 with TemporaryDirectory(dir=out.parent) as tmp:
  dest=Path(tmp)/'site';dest.mkdir()
  for p in D.iterdir():
   if p.name in ('articles.js','article.js','legacy.js','article.html'):continue
   if p.name=='assets':
    for asset in p.iterdir():
     if re.fullmatch(r'[a-z-]+\.(png|webp|jpg)',asset.name):
      (dest/'assets').mkdir(exist_ok=True);shutil.copyfile(asset,dest/'assets'/asset.name)
   if p.name in ('home.js','works.js','news.js','contact.js','favicon.ico','apple-touch-icon.png') or p.name in [n+'.css' for n in ('style','about','services','contact','works','pricing','news','reading')]:shutil.copyfile(p,dest/p.name)
  entries=[]
  def write(name,s):
   url=route(name);file=dest/url.lstrip('/')
   if name!='404':
    file=file/'index.html'
    entries.append(origin+url)
    if release:s=s.replace('<meta name="robots" content="noindex,nofollow">','')
   file.parent.mkdir(parents=True,exist_ok=True)
   file.write_text(paths(s))
  # Render media once. The homepage shares the portfolio's publication order.
  portfolio_page=portfolio.render((D/'works.html').read_text(),works,dest,media_loader)
  for n in ['index',*labels,'404']:
   s=portfolio_page if n=='works' else (D/(n+'.html')).read_text()
   if n in ('index','works'):s=case_link(s,posts)
   if n=='index':s=portfolio.render_home(s,portfolio_page)
   if n=='works':s=portfolio.link_articles(s,works,posts)
   if n in ('index','news'):s=listing(s,posts,n=='index')
   write(n,s)
  for x in posts:write('news/'+x['id'],articles(x))
  js="""(() => {
 const params=new URLSearchParams(location.search);
 if (!params.has('id')) return;
 const ids=new Set(IDS);
 const id=params.get('id');
 if(params.getAll('id').length!==1 || !ids.has(id)){
   location.replace('/404.html');
   return;
 }
 params.delete('id');
 const rest=params.toString();
 location.replace('/news/'+id+'/'+(rest ? '?'+rest : '')+location.hash);
})();"""
  (dest/'legacy.js').write_text(js.replace('IDS',json.dumps([x['id'] for x in posts])))
  (dest/'robots.txt').write_text('User-agent: *\n'+('Allow: /\nSitemap: '+origin+'/sitemap.xml\n' if release else 'Disallow: /\n'))
  (dest/'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+''.join('<url><loc>'+u+'</loc></url>\n' for u in entries)+'</urlset>\n')
  for p in dest.rglob('*.html'):
   s=p.read_text()
   require(s.count('<h1')==1 and ('noindex' in s)==(not release or p.name=='404.html'),'見出し・検索設定を確認')
   require(not release or '試作確認用' not in s,'仮本文混入')
   for url in re.findall(r'(?:href|src)="(/[^"]*)"',s):
    path=dest/url.split('#')[0].lstrip('/')
    require((path/'index.html' if path.is_dir() else path).is_file(),'内部リンク切れ')
  # Validate the complete staging tree before making the output directory visible.
  key=os.environ.get('MICROCMS_API_KEY')
  for artifact in dest.rglob('*'):
   if not artifact.is_file():continue
   raw=artifact.read_bytes()
   require(not key or key.encode() not in raw,'秘密情報の混入')
   if artifact.suffix in ('.html','.js','.xml','.txt'):
    require(not any(i.encode() in raw for i in HELD_IDS),'保留記事への参照')
    require(b'draftkey=' not in raw.lower() and b'x-microcms-api-key' not in raw.lower(),'非公開の参照')
  if validate:
   from verify import audit
   audit(dest,release)
  require(not out.exists() and not out.is_symlink(),'出力先重複')
  dest.rename(out)
