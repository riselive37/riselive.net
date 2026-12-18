"""Read only the published news list. No direct API requests from the site."""
import os,re,sys,json,http.client,html
from html.parser import HTMLParser
from datetime import datetime,timezone,timedelta
from urllib.parse import urlsplit
from html import escape as esc
from pathlib import Path
D=Path('templates')
cats={'info':'お知らせ','column':'コラム','work':'実績・事例'}
aliases={'ノウハウ':'column','実績と事例':'work','実績・事例':'work','支援事例':'work','コラム':'column','お知らせ':'info','実績':'work','info':'info','column':'column','work':'work'}
from migration import HELD_IDS, require, check_body, check_inventory
def safe(url,image=False):
 if not isinstance(url,str) or re.search(r'[\x00-\x20\\]',url):return False
 if image and re.fullmatch(r'assets/[a-z-]+\.(jpg|webp|png)',url):return (D/url).is_file()
 u=urlsplit(url)
 return u.scheme=='https' and bool(u.hostname) and not u.username and (not image or u.hostname in ('images.microcms-assets.io','www.riselive.net'))
class Body(HTMLParser):
 allowed=set('p br h2 h3 h4 ul ol li strong b em i s blockquote a img figure figcaption table thead tbody tfoot tr th td code pre hr span div u mark sub sup small'.split())
 def __init__(self):
  super().__init__();self.parts=[];self.stack=[];self.skipped=set();self.headings=set();self.refs=set()
 def handle_starttag(self,t,attrs):
  if t not in self.allowed:self.skipped.add(t);return
  a=dict(attrs);attrs=''
  if t in ('h2','h3','h4') and 'id' in a:
   ident=a['id']
   require(re.fullmatch(r'h[A-Za-z0-9_-]{1,127}',ident or '') and ident not in self.headings,'見出しIDを確認')
   self.headings.add(ident)
   attrs=' id="'+ident+'"'
  if t=='img':
   require(safe(a.get('src'),True),'本文画像を確認')
   attrs=' src="'+esc(a['src'])+'" alt="'+esc(a.get('alt') or '')+'" loading="lazy"'
  if t=='a':
   if (a.get('href') or '').startswith('#'):
    self.refs.add(a['href'][1:])
   else:
    require(safe(a.get('href')),'リンク先の形式を確認')
   attrs=' href="'+esc(a['href'])+'"'
  for key in ('width','height') if t=='img' else ('colspan','rowspan') if t in ('th','td') else ():
   if re.fullmatch('[1-9][0-9]{0,3}',a.get(key) or ''):attrs+=' '+key+'="'+a[key]+'"'
  if t=='table':self.parts.append('<div class="scroll" role="region" aria-label="記事内の表" tabindex="0">')
  self.parts.append('<'+t+attrs+'>')
  if t not in ('br','hr','img'):self.stack.append(t)
 def handle_startendtag(self,t,a):
  self.handle_starttag(t,a)
  if t not in ('br','hr','img'): self.handle_endtag(t)
 def handle_endtag(self,t):
  if t not in self.allowed or t in ('br','hr','img'):return
  require(self.stack and self.stack.pop()==t,'本文HTMLの対応を確認')
  self.parts.append('</'+t+'>')
  if t=='table':self.parts.append('</div>')
 def handle_data(self,v):self.parts.append(esc(v))
# Normalize only the start of a CMS heading. Preserve its ID, wording,
# inline formatting, internal breaks and all other body content.
def trim_heading_lead(match):
 prefix,body=match.groups()
 parts=re.split(r'(<[^>]*>)',body)
 for i,token in enumerate(parts):
  if token=='<br>':
   parts[i]=''
  elif token.startswith('<'):
   if token.startswith(('<img ', '<hr', '<table', '<pre', '<code')):break
  elif token.strip():
   break
 return prefix+''.join(parts)

def clean(s):
 p=Body();p.feed(s);p.close()
 require(not p.stack and not p.skipped,'本文に未対応の要素があります。変換前に確認してください。')
 require(p.refs <= p.headings,'本文の見出しリンクが不明です')
 markup=''.join(p.parts)
 markup=re.sub(r'(<h[234](?: id="[^"]+")?>)(.*?)(?=</h[234]>)',trim_heading_lead,markup,flags=re.S)
 # Empty paragraphs immediately before a heading add to its CSS margin.
 return re.sub(r'<p>(?:\s|<br>)*</p>(?=\s*<h[234](?: |>))','',markup)
def day(v):
 if len(v)==10:return datetime.strptime(v,'%Y-%m-%d').date().isoformat()
 dt=datetime.fromisoformat(v.replace('Z','+00:00'))
 require(dt.tzinfo,'時差情報が必要')
 return dt.astimezone(timezone(timedelta(hours=9))).date().isoformat()
def normalize(v):
 i=v['id'];require(re.fullmatch('[A-Za-z0-9_-]{1,128}',i),'ID要確認')
 cat=v.get('category') or 'info'
 if isinstance(cat,list):cat=cat[0]
 if isinstance(cat,dict):cat=cat['name']
 require(cat in aliases,'カテゴリー対応表に追加してください')
 body=clean(v.get('content') or v.get('body') or '')
 title=v['title'].strip()
 require(title and body.strip(),'本文・タイトルがありません')
 pic=v.get('eyecatch') or v.get('thumbnail') or v.get('image') or {}
 if isinstance(pic,str):pic={'url':pic}
 url=pic.get('url','')
 require(not url or safe(url,True),'アイキャッチのURLを確認')
 desc=v.get('description') or html.unescape(re.sub('<[^>]+>','',body))[:115]
 size=(pic.get('width'),pic.get('height'))
 if not all(type(n) is int and 0<n<=30000 for n in size):size=None
 return dict(id=i,title=title,body=body,description=desc,image=url,size=size,alt=str(v.get('imageAlt') or ''),date=day(v['publishedAt']),updated=day(v.get('revisedAt') or v.get('updatedAt') or v['publishedAt']),cat=aliases[cat],caseStudy=bool(v.get('caseStudy') or cat=='支援事例'))
# Optional line breaks for reviewed headlines only. Never treat CMS text as markup.
_HEADLINES = (
 ('日田市・','月隈こども園様の','ホームページを','リニューアルし、','パンフレットも','制作しました'),
 ('ChatGPTは情報を','抜き取られる？','と心配な方へ'),
 ('「仕事でChatGPTを','使っても大丈夫？」','と聞かれたら','知っておきたい基本知識'),
 ('SimpleMindを', 'ToDoボード化する', '専用ツールを', '制作しました'),
 ('AIで', 'ブログ記事を作る', 'ツールを作ってみる'),
 ('iPhone画面が暗い？', '見えない！', 'たった3ステップで', '明るく復活！'),
)
def headline(title):
 for parts in _HEADLINES:
  if title == ''.join(parts):
   return '<wbr>'.join(esc(part) for part in parts)
 return esc(title)
def article_label(x):
 return '支援事例' if x['caseStudy'] else cats[x['cat']]

def fragment(x,allposts,mock):
 label='Case Study' if x['caseStudy'] else 'News &amp; Column'
 h=f'<div class="heading"><span lang="en">{label}</span><h1>{headline(x["title"])}</h1></div>'
 h+='<div class="meta"><span class="news-label">'+article_label(x)+'</span>'
 for k,n in [('date','公開'),('updated','更新')]:
  if k=='updated' and x[k]<=x['date']:continue
  h+=f'<time datetime="{x[k]}">{n} {x[k].replace("-",".")}</time>'
 h+='</div>'
 if mock:h+='<p class="sample">試作確認用の本文です。公開中の記事とは内容が異なります。</p>'
 if x['image']:
  dims=' width="%d" height="%d"'%x['size'] if x.get('size') else ''
  h+='<img class="cover" src="'+esc(x['image'])+'" alt="'+esc(x['alt'])+'"'+dims+'>'
 h+='<div class="prose">'+x['body']+'</div>'
 related=[q for q in allposts if q['cat']==x['cat'] and q['id']!=x['id']][:2]
 if related:
  h+='<section class="related"><h2>あわせて読みたい記事</h2>'
  for q in related:h+='<a class="row" href="article.html?id='+q['id']+'">'+esc(q['title'])+'</a>'
  h+='</section>'
 h+='<div class="actions"><a class="more" href="news.html">記事一覧へ</a>'
 if x['caseStudy']:h+='<a class="more" href="works.html#cases">実績・事例に戻る</a>'
 elif x['cat']=='work':h+='<a class="more" href="works.html#cases">ほかの支援事例を見る</a>'
 return h+'</div>'
def request(offset,endpoint='news',*,credential=None,orders='-publishedAt,-createdAt'):
 require(endpoint in ('news','works'),'取得先を確認')
 require(orders in ('-publishedAt,-createdAt','system:default'),'並び順の指定を確認')
 domain=os.environ['MICROCMS_SERVICE_DOMAIN'] if credential is None else 'riselive'
 require(domain=='riselive','サービスの指定を確認')
 c=http.client.HTTPSConnection(domain+'.microcms.io',timeout=12)
 try:
  c.request('GET','/api/v1/'+endpoint+'?limit=20&offset='+str(offset)+'&orders='+orders,headers={'X-MICROCMS-API-KEY':os.environ['MICROCMS_API_KEY'] if credential is None else credential})
  res=c.getresponse()
  require(res.status==200,'取得失敗 HTTP '+str(res.status))
  raw=res.read(5500001)
  require(len(raw)<=5500000,'応答サイズを確認')
  return json.loads(raw)
 finally:c.close()
def fetch(reader=request):
 out=[];total=None
 for _ in range(500):
  data=reader(len(out))
  if total is None:total=data['totalCount']
  require(total==data['totalCount'] and data['contents'],'取得中に件数が変わったか空データです')
  require(type(total) is int and 0<total<=10000 and isinstance(data['contents'],list)
          and len(data['contents'])<=20,'取得範囲を確認')
  require(data.get('offset',len(out))==len(out),'取得開始位置を確認')
  out.extend(data['contents'])
  require(len(out)<=total,'過剰取得')
  if len(out)==total:return out
 raise ValueError('件数上限を確認')
def prepare(items,mock):
 items=list(items)
 ids=[v['id'] for v in items]
 require(len(set(ids))==len(items)>0,'記事が空または重複')
 posts=[]
 for v in items:
  if v['id'] in HELD_IDS:continue
  x=normalize(v)
  if not mock:check_body(x['body'])
  posts.append(x)
 require(posts,'表示する記事がありません')
 for x in posts:x['html']=fragment(x,posts,mock)
 return posts

def cms_posts(initial=True,reader=request):
 # Compare two complete reads, including content changes at unchanged counts.
 # The webhook never supplies publishable data. Use the published GET response only.
 first=fetch(reader)
 check_inventory(first,initial)
 require(first==fetch(reader),'取得中にデータが変わりました')
 return prepare(first,False)

def listing(s,posts,top=False):
 rows=''
 for x in posts[:3] if top else posts:
  link='article.html?id='+x['id']
  time='<time datetime="'+x['date']+'">'+x['date'].replace('-','.')+'</time>'
  title=esc(x['title'])
  if top:rows+=f'<a class="row" href="{link}">{time}<span>{title}</span></a>'
  else:rows+=f'<div role="listitem" data-category="{x["cat"]}"><a class="row" href="{link}">{time}<span class="news-label">{article_label(x)}</span><span class="post-title">{title}</span></a></div>\n'
 start=s.index('<div class="rows">',s.index('<section id="news"'))+len('<div class="rows">') if top else s.index('>',s.index('<div role="list" id="posts"'))+1
 end=s.index('</div></section>',start) if top else s.rindex('</div>',start,s.index('<div class="empty"',start))
 return s[:start]+rows+s[end:]
