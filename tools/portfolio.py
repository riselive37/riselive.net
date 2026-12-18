"""Read published works. All captions come from works.description, including the eight curated cards."""
from datetime import datetime, timezone
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import http.client
import re
from urllib.parse import quote, urlsplit
from content import fetch, request
from migration import require, FIXED_WORKS

KINDS={'WEB':('WEB','ホームページ制作'),'DTP':('DTP','印刷物制作'),'その他':('OTHER','その他')}
HOST='images.microcms-assets.io'

class RichLink(HTMLParser):
    """Extract one destination without copying any editor markup."""
    def __init__(self):
        super().__init__()
        self.links=[]
        self.text=[]
        self.in_link=False
    def handle_starttag(self, tag, attrs):
        require(tag in ('a','p','br','span','b','strong','em','i','u','s','div'), 'URL欄の書式を確認')
        if tag=='a':
            href=[v for k,v in attrs if k=='href']
            require(not self.links and len(href)==1 and href[0], 'URLは1件だけ指定')
            self.links=href
            self.in_link=True
    def handle_endtag(self,tag):
        if tag=='a':self.in_link=False
    def handle_data(self,text):
        if not self.in_link:self.text.append(text)
        elif '://' in text:
            require(text.strip().rstrip('/')==self.links[0].rstrip('/'),'表示URLと宛先が不一致')

def destination(raw):
    if raw in (None,''):return ''
    require(isinstance(raw,str),'URL形式を確認')
    parser=RichLink()
    parser.feed(raw)
    parser.close()
    plain=' '.join(s.strip() for s in parser.text if s.strip())
    require(not (parser.links and plain),'URL欄はリンク1件のみ')
    value=parser.links[0].strip() if parser.links else plain
    if not value:return ''
    u=urlsplit(value)
    require(value.startswith('https://') and u.hostname and u.username is None
            and u.password is None and u.port in (None,443) and '.' in u.hostname
            and not re.search(r'[\s\x00-\x1f\\<>"\x7f]',value)
            and not re.search(r'(?:draftkey|api[_-]?key|token)=',value,re.I),
            '実績の公開URLを確認')
    return value

def published_time(row):
    value=row.get('publishedAt')
    require(isinstance(value,str),'公開日がありません')
    stamp=datetime.fromisoformat(value.replace('Z','+00:00'))
    require(stamp.tzinfo is not None,'公開日時の時差を確認')
    return stamp.astimezone(timezone.utc)

def work_description(row):
    value=row.get('description')
    if value is None:return ''
    require(isinstance(value,str),'制作実績の説明文を確認')
    return value.strip()

def description_html(text):
    return f'<span class="work-description">{escape(text)}</span>' if text else ''

def normalize_work(row):
    require(not any(k in row for k in ('draftKey','status')),'想定外の公開状態')
    title=row.get('title')
    require(isinstance(title,str) and title.strip(),'実績タイトル未入力')
    category=row.get('category')
    require(isinstance(category,list) and len(category)==1 and
            category[0] in KINDS,'カテゴリーを1つ選択')
    kind,label=KINDS[category[0]]
    gallery=row.get('gallery') or []
    require(isinstance(gallery,list),'ギャラリーを確認')
    thumbnail=row.get('thumbnail') or (gallery[0] if gallery else None)
    require(isinstance(thumbnail,dict),'画像がありません')
    return dict(id=row['id'], title=title.strip(), kind=kind, label=label,
                published=published_time(row), description=work_description(row), url=destination(row.get('url')),
                thumbnail=thumbnail,gallery=gallery)

def cms_works(initial=True,reader=None):
    # Follow the manual order set in the microCMS admin list (system:default).
    if reader is None:reader=lambda offset:request(offset,endpoint='works',orders='system:default')
    rows=fetch(reader)
    ids=[r.get('id') for r in rows]
    require(all(isinstance(i,str) and re.fullmatch(r'[A-Za-z0-9_-]{1,128}',i) for i in ids)
            and len(ids)==len(set(ids)), '制作実績IDの誤り・重複')
    if initial:require(set(FIXED_WORKS)<=set(ids),'初回は承認済み8件の照合が必要')
    require(rows==fetch(reader),'制作実績の取得中に変更を検出')
    # Only the caption is editable on the curated cards. Their links and artwork
    # stay independent of the CMS records; their position follows the CMS order.
    works=[normalize_work(r) if r['id'] not in FIXED_WORKS else
           dict(id=r['id'],description=work_description(r)) for r in rows]
    # Store only the reference ID. The public news build decides whether it is linkable.
    for work,row in zip(works,rows):
        ref=row.get('relatedArticle')
        if isinstance(ref,dict) and isinstance(ref.get('id'),str):
            work['article_id']=ref['id']
    return works

def download(path):
    # Media uses a separate unauthenticated connection. Never follow redirects.
    c=http.client.HTTPSConnection(HOST,timeout=12)
    try:
        c.request('GET',path)
        res=c.getresponse()
        require(res.status==200 and res.getheader('Content-Type','').split(';')[0]=='image/webp',
                '画像取得に失敗')
        return res.read(8000001)
    finally:c.close()

def media_path(image,max_width):
    require(isinstance(image,dict) and isinstance(image.get('url'),str),'実績画像の形式を確認')
    u=urlsplit(image['url'])
    require(u.scheme=='https' and u.netloc==HOST and u.path.startswith('/assets/') and
            not u.query and not u.fragment and not re.search(r'[\\\x00-\x1f]',image['url'])
            and '..' not in u.path.split('/'),'画像の配信元を確認')
    w,h=image.get('width'),image.get('height')
    require(all(type(v) is int and 0<v<=100000 for v in (w,h)),'画像の寸法を確認')
    return quote(u.path,safe='/%-_.~')+'?w='+str(min(w,max_width))+'&fm=webp'

def webp_size(data):
    require(30<=len(data)<=8000000 and data[:4]==b'RIFF' and data[8:12]==b'WEBP'
            and int.from_bytes(data[4:8],'little')+8==len(data),'WebPファイルを確認')
    kind=data[12:16]
    if kind==b'VP8X':
        return tuple(int.from_bytes(data[n:n+3],'little')+1 for n in (24,27))
    if kind==b'VP8L' and data[20]==47:
        flags=int.from_bytes(data[21:25],'little')
        return (flags&16383)+1,((flags>>14)&16383)+1
    require(kind==b'VP8 ' and data[23:26]==b'\x9d\x01\x2a','WebPヘッダーを確認')
    return tuple(int.from_bytes(data[n:n+2],'little')&16383 for n in (26,28))

def render(source,works,root,loader=download):
    descriptions={w['id']:w['description'] for w in works if w['id'] in FIXED_WORKS}
    for work_id in FIXED_WORKS:
        marker=f'<!--description:{work_id}-->'
        require(source.count(marker)==1,'制作実績の説明文の挿入位置を確認')
        source=source.replace(marker,description_html(descriptions.get(work_id,'')))
    cms_order=[w['id'] for w in works]
    works=[w for w in works if w['id'] not in FIXED_WORKS]
    if not works:return arrange(source,{},cms_order)
    # Keep the approved filter order even when the newest entry is print or other.
    js=root/'works.js'
    order="['ALL', ...cards.map(card => card.dataset.category)]"
    script=js.read_text()
    require(script.count(order)==1,'制作実績のフィルターを確認')
    js.write_text(script.replace(order,"['ALL','WEB','DTP', ...cards.map(card => card.dataset.category)]"))
    with (root/'works.css').open('a') as css:
        css.write('\n.work-card[data-work-id],dialog[id^="pop-project-"] .panel{min-width:0;overflow-wrap:anywhere}\n')
    cache={}
    def image_tag(pic,limit,alt):
        path=media_path(pic,limit)
        if path not in cache:
            raw=loader(path)
            w,h=webp_size(raw)
            require(0<w<=limit and h>0,'変換後の画像寸法を確認')
            name='assets/work-'+sha256(raw).hexdigest()[:24]+'.webp'
            (root/name).write_bytes(raw)
            cache[path]=(name,w,h)
        name,w,h=cache[path]
        return f'<img src="/{name}" alt="{escape(alt)}" width="{w}" height="{h}" loading="lazy">'
    cards={}
    dialogs=[]
    for work in works:
        title=escape(work['title'])
        description=description_html(work['description'])
        poster=image_tag(work['thumbnail'],860,'')
        card=f'{poster}<span class="work-label">{work["label"]}</span><strong>{title}</strong>{description}'
        attrs=f'class="work-card" data-category="{work["kind"]}" data-work-id="{work["id"]}"'
        url=escape(work['url'])
        if url and not work['gallery']:
            cards[work['id']]=f'<a {attrs} href="{url}" target="_blank" rel="noopener">{card}<span class="work-link">サイトを見る ↗</span></a>'
            continue
        key='project-'+work['id']
        action='画像・サイトを見る ＋' if url else '画像を見る ＋'
        cards[work['id']]=f'<button type="button" {attrs} data-show="{key}">{card}<span class="work-link">{action}</span></button>'
        images=[]
        seen=set()
        for pic in work['gallery'] or [work['thumbnail']]:
            path=media_path(pic,1440)
            if path in seen:continue
            seen.add(path)
            images.append(image_tag(pic,1440,work['title']+'　画像'+str(len(images)+1)))
        link=f'<div class="actions"><a class="btn" href="{url}" target="_blank" rel="noopener">サイトを見る ↗</a></div>' if url else ''
        dialogs.append(f'<dialog id="pop-{key}" aria-labelledby="label-{key}"><div class="panel">'
                       f'<form method="dialog"><button class="close" aria-label="閉じる">×</button></form>'
                       f'<h2 id="label-{key}">{title}</h2>{"".join(images)}{link}</div></dialog>')
    require(source.count('</body>')==1,'制作実績の挿入位置を確認')
    return arrange(source,cards,cms_order).replace('</body>','\n'.join(dialogs)+'\n</body>')

GRID='<div class="work-grid" id="projects">'

def arrange(source,cards,order):
    """Lay out every card in the microCMS admin order.

    The curated cards keep their approved template markup; only their position
    changes. A curated card whose CMS entry is gone stays at the end, as before.
    """
    require(source.count(GRID)==1,'制作実績の挿入位置を確認')
    head,rest=source.split(GRID,1)
    end=rest.index('\n    </div>')
    grid,tail=rest[:end],rest[end:]
    static={}
    pattern=r'\s*<(a|button) class="work-card" data-work-id="([A-Za-z0-9_-]+)"[^>]*>.*?</\1>'
    for m in re.finditer(pattern,grid,flags=re.S):
        static[m[2]]=m[0].lstrip('\n')
    require(set(static)==set(FIXED_WORKS) and not re.sub(pattern,'',grid,flags=re.S).strip(),
            '制作実績のひな形を確認')
    require(not set(cards)&set(static) and set(cards)<=set(order),'制作実績の並び順を確認')
    merged={**static,**cards}
    ids=[i for i in order if i in merged]+[i for i in FIXED_WORKS if i not in order]
    return head+GRID+'\n'+'\n'.join(merged[i].strip() for i in ids)+tail

def render_home(home, portfolio_page):
    """Use the first three server-rendered cards, including their original actions.

    Read only our own escaped card markup. Reject unexpected template changes
    instead of skipping an entry or publishing an opener without its dialog.
    """
    grid=portfolio_page.split('<div class="work-grid" id="projects">',1)[1].split('</div>',1)[0]
    cards=[]
    dialogs=[]
    for match in re.finditer(r'<(a|button)\b([^>]*\bclass="work-card"[^>]*)>',grid):
        tag,attrs=match.groups()
        body=grid[match.end():grid.index('</'+tag+'>',match.end())]
        fields=re.match(r'\s*(<img [^>]*>)\s*<span class="work-label">([^<]+)</span>\s*<strong>([^<]+)</strong>',body)
        require(fields and 'data-work-id="' in attrs,'トップの実績表示を確認')
        image,label,title=fields.groups()
        if tag=='button':
            key=re.search(r'data-show="([A-Za-z0-9_-]+)"',attrs)
            require(key,'実績の画像ボタンを確認')
            opener='<dialog id="pop-'+key[1]+'"'
            require(portfolio_page.count(opener)==1,'実績の画像表示を確認')
            start=portfolio_page.index(opener)
            dialogs.append(portfolio_page[start:portfolio_page.index('</dialog>',start)+len('</dialog>')])
        cards.append(f'<{tag}{attrs}>{image}<span>{label}</span>{title}</{tag}>')
        if len(cards)==3:break
    require(len(cards)==3 and home.count('<!--latest-works-->')==home.count('<!--latest-work-dialogs-->')==1,
            'トップの制作実績3件と挿入位置を確認')
    return home.replace('<!--latest-works-->','\n'.join(cards)).replace('<!--latest-work-dialogs-->','\n'.join(dialogs))

def link_articles(source, works, posts):
    """Add independent controls only on the listing and only for published articles."""
    published={post['id'] for post in posts}
    links={w['id']:w['article_id'] for w in works if w.get('article_id') in published}
    if not links:return source

    def linked_card(match):
        tag,attrs,work_id,body,action=match.groups()
        article=links.pop(work_id,None)
        if not article:return match[0]
        # Keep the filter and anchor identity on the grid item. The original
        # destination or dialog stays on the primary control, beside the story.
        attrs=attrs.replace(' class="work-card"','')
        wrapper=''.join(re.findall(r' (?:data-category|data-work-id|id)="[^"]+"',attrs))
        trigger=re.sub(r' (?:data-category|data-work-id|id)="[^"]+"','',attrs)
        name=re.search(r'<strong>([^<]+)</strong>',body)[1]
        label=re.search(r'<span class="work-label">([^<]+)</span>',body)[1]
        title=f'{name}（{label}）'
        return (f'<div class="work-card with-article"{wrapper}>{body}<div class="work-actions">'
                f'<{tag} class="work-link work-primary"{trigger} aria-label="{action}　{title}">{action}</{tag}>'
                f'<a class="work-story" href="/news/{article}/" aria-label="制作の詳細を読む　{title}">'
                '制作の詳細を読む <span aria-hidden="true">→</span></a></div></div>')

    pattern=(r'<(a|button)([^>]* class="work-card"[^>]* data-work-id="([A-Za-z0-9_-]+)"[^>]*)>'
             r'(.*?)<span class="work-link">([^<]+)</span>\s*</\1>')
    result=re.sub(pattern,linked_card,source,flags=re.S)
    require(not links,'制作実績と関連記事の対応を確認')
    return result
