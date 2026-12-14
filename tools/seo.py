from content import *
origin='https://www.riselive.net'
labels={'about':'Riseについて','services':'Riseにできること','pricing':'料金・ご依頼方法','contact':'ご相談・お問い合わせ','works':'制作実績一覧','news':'お知らせ・コラム','privacy':'個人情報の取り扱い'}
def route(name):
 return '/' if name=='index' else '/404.html' if name=='404' else '/'+name+'/'
def decorate(s,name,x=None):
 s=re.sub(r'<!-- seo:start -->.*?<!-- seo:end -->\n?', '',s,flags=re.S)
 title=html.unescape(re.search('<title>(.*?)</title>',s)[1])
 desc=html.unescape(re.search('name="description" content="([^"]*)"',s)[1])
 url=origin+route(name)
 img=(x and x['image']) or 'assets/hero.jpg'
 if not img.startswith('https://'):img=origin+'/'+img
 tags=['<link rel="icon" href="favicon.ico">','<link rel="apple-touch-icon" href="apple-touch-icon.png">']
 if name not in ('article','404'):
  tags.append('<link rel="canonical" href="'+url+'">')
  for k,v in {'title':title,'description':desc,'type':'article' if x else 'website','site_name':'Rise（ライズ）','locale':'ja_JP','url':url,'image':img,'image:alt':(x['alt'] if x and x['image'] else 'ノートに描いたサイトとパンフレットの構成案')}.items():
   tags.append(f'<meta property="og:{k}" content="{esc(v)}">')
  tags.append('<meta name="twitter:card" content="summary_large_image">')
  person={'@type':'Person','name':'樋口 和也','url':origin+'/about/'}
  graph=[]
  if name=='index':
   graph.append({'@type':'Organization','name':'Rise（ライズ）','url':url,'logo':origin+'/assets/rise.png','description':desc,'areaServed':['福岡市','大分県日田市'],'email':'info@riselive.net'})
  else:
   crumbs=[('ホーム',origin+'/')]
   if x:crumbs.append(('お知らせ・コラム',origin+'/news/'))
   crumbs.append((x['title'] if x else labels[name],url))
   graph.append({'@type':'BreadcrumbList','itemListElement':[{'@type':'ListItem','position':j,'name':a,'item':b} for j,(a,b) in enumerate(crumbs,1)]})
   graph.append({'@type':'Article','headline':x['title'],'image':img,'datePublished':x['date'],'dateModified':x['updated'],'mainEntityOfPage':url,'author':{'@type':'Organization','name':'Rise','url':origin+'/'},'description':desc} if x else {'@type':{'about':'AboutPage','contact':'ContactPage','works':'CollectionPage','news':'CollectionPage'}.get(name,'WebPage'),'name':title,'url':url,'description':desc})
  tags.append('<script type="application/ld+json">'+json.dumps({'@context':'https://schema.org','@graph':graph},ensure_ascii=False).replace('<','\\u003c')+'</script>')
 return s.replace('</head>','<!-- seo:start -->\n'+'\n'.join(tags)+'\n<!-- seo:end -->\n</head>')
if __name__=='__main__':
 for p in D.glob('*.html'):
  s=p.read_text().replace('福岡・日田でホームページや印刷物の制作、SNSやLINEの運用、業務改善をお手伝いするRiseです。','福岡市と大分県日田市を中心に、ホームページ制作・運営、印刷物のデザイン、SNSやLINEでの情報発信、業務改善・AI活用をお手伝いします。')
  if p.stem in labels:s=re.sub(r'｜Rise（ライズ）｜福岡・日田のホームページ制作・デザイン・情報発信</title>', '｜Rise（ライズ）</title>',s)
  p.write_text(decorate(s,p.stem))
