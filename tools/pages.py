"""Build only from published content. The only directory to serve is public/."""
import os,sys,tempfile,subprocess
from pathlib import Path
import content,portfolio,build
from migration import require, FIXED_WORKS

HOST="www.riselive.net"
ID="G-DHMC1N46T3"
TAG="""<script defer src="/measurement.js"></script>"""
SCRIPT="""(() => {
 if (location.hostname !== 'www.riselive.net') return;
 if (location.pathname === '/news/' && new URLSearchParams(location.search).has('id')) return;
 window.dataLayer = window.dataLayer || [];
 function gtag(){ window.dataLayer.push(arguments); }
 gtag('js', new Date());
 gtag('config', 'G-DHMC1N46T3');
 const script=document.createElement('script');
 script.async=true;
 script.src='https://www.googletagmanager.com/gtag/js?id=G-DHMC1N46T3';
 document.head.appendChild(script);
})();
"""
DISCLOSURE="""<h2>アクセス解析について</h2>
<p>当サイトでは、ページの閲覧状況を調べ、サイトの改善に役立てるために、Google アナリティクスを利用しています。Cookieなどを使って、閲覧したページやご利用の端末に関する情報がGoogleに送信されます。詳しくは、<a href="https://policies.google.com/technologies/partner-sites?hl=ja">Googleによる情報の取り扱い</a>をご覧ください。</p>
"""
def run():
    mode=os.environ.get('RISE_MODE','review')
    require(mode in ('review','launch','sync'),'mode')
    live=mode!='review'
    if live:
        require(os.environ.get('CF_PAGES_BRANCH')=='renewal' and os.environ.get('RISE_LIVE_HOST')==HOST,'live gate')
    require(os.environ.get('MICROCMS_SERVICE_DOMAIN')=='riselive' and os.environ.get('MICROCMS_API_KEY'),'credentials')
    dst=Path('public')
    require(not dst.exists() and not dst.is_symlink(),'existing output')
    first=mode!='sync'
    posts=content.cms_posts(initial=first)
    works=portfolio.cms_works(initial=first)
    if first:require(len(posts)==5 and len(works)==len(FIXED_WORKS),'initial inventory')
    with tempfile.TemporaryDirectory(dir='.') as t:
        out=Path(t)/'site'
        build.build(out,posts,release=live,validate=True,works=works)
        require(len(list(out.rglob('*.html')))==9+len(posts),'page count')
        if live:
            measurement=out/'measurement.js'
            measurement.write_text(SCRIPT)
            subprocess.run(['node','--check',str(measurement)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            for f in out.rglob('*.html'):
                if f==out/'404.html':continue
                page=f.read_text()
                require(page.count('<head>')==1 and TAG not in page,'tag target')
                if f==out/'privacy/index.html':
                    anchor='<h2 id="privacy-contact">'
                    require(page.count(anchor)==1,'privacy section')
                    page=page.replace(anchor,DISCLOSURE+anchor)
                f.write_text(page.replace('<head>','<head>\n'+TAG))
        for p in out.rglob('*'):
            if p.is_dir():continue
            require(p.suffix in {'.html','.js','.css','.png','.webp','.jpg','.ico','.xml','.txt'} and not p.is_symlink(),'unexpected output')
            raw=p.read_bytes()
            require(os.environ['MICROCMS_API_KEY'].encode() not in raw,'credentials in output')
            if p.suffix=='.html':
                page=raw.decode()
                indexable=live and p!=out/'404.html'
                require(('<meta name="robots" content="noindex,nofollow">' in page)!=indexable and page.count(TAG)==int(indexable),'metadata')
                require('試作確認用' not in page and 'この試作の記事' not in page,'placeholder')
        require(not dst.exists() and not dst.is_symlink(),'target changed')
        out.rename(dst)
if __name__=='__main__':
    try:run()
    except Exception as exc:
        print('生成を中止しました。',type(exc).__name__,file=sys.stderr)
        sys.exit(1)
