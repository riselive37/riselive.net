"""Public metadata reviewed on 2026-12-14. Never ship this module to the web root."""
import html
import re
import unicodedata

FIXED_WORKS = ('odaseizaisyo','fbkym67w3','ttagz7jjb0p','281_1-2ee',
               'takasepiano','dainichi','watanabesaiki','rj53v09xh')
# Keep the inventory check independent from the selected article set.
# Quarantine by original ID even after edits, reordering or republication.
HELD_IDS = frozenset({'jgg9i_mkez','toinw7o8-8i'})
MIGRATION_IDS = frozenset({'g9cpdk0hs','yp9r743-a4cc','0fjrwb2gu','9_oj2wgmu67',
                           '6mu2pd0mm','toinw7o8-8i','jgg9i_mkez'})
CATEGORIES = {'実績・事例':'8ba30w_5m4jm','ノウハウ':'dl4c5lyvxha','お知らせ':'9rzywlfl92'}

# Verified in categories. Keep the article binding separate: a category alone
# must never activate a case link or select the first matching story.
CASE_CATEGORY_ID = 'bx3w76ss5z'
HITA_STORY_ID = None

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def compact(body):
    text = html.unescape(re.sub(r'<[^>]*>', '', body))
    return re.sub(r'[\s\u200b\ufeff]+', '', unicodedata.normalize('NFKC', text))

def check_body(body):
    from hashlib import sha256
    text = compact(body)
    require(text and '試作確認用' not in text, '空欄または仮本文')
    fingerprints = {162: {'マインドマッ': '16e0d7e9c68806c4ccdefe170fd152d79f2c8eb556e91e97ce519dc4e52629ce'}, 122: {'仕事でAIを': '2e06103cf0cae3dd6713b1b1a1caa5e773b47995206c9df04af0f44093d170a7'}, 115: {'仕事の中で気': '4bdf722fa1684607718d40104e6317b510be64b8514e5539939533e3e2e6e9d8'}, 56: {'画面が暗くて': '16270cf26db71fbf84b8d0371890a03746ecb3b7ee31bf4332c9f89234eede11'}}
    for length, group in fingerprints.items():
        for prefix, digest in group.items():
            start = text.find(prefix)
            while start >= 0:
                fragment = text[start:start+length]
                require(sha256(fragment.encode()).hexdigest()!=digest, '仮本文を検出')
                start = text.find(prefix, start+1)

def check_inventory(rows, initial):
    ids = [r['id'] for r in rows]
    require(len(ids) == len(set(ids)) and ids, '空の一覧または重複です')
    if initial:
        # Always check the seven original records. A confirmed new story
        # may have gone live between the inventory and the final cutover.
        extra = {HITA_STORY_ID} if HITA_STORY_ID else set()
        require(set(ids) in (MIGRATION_IDS, MIGRATION_IDS | extra),
                '初回台帳の全IDと照合してください')
    for row in rows:
        if row['id'] in HELD_IDS:
            continue
        require(row.get('publishedAt') and row.get('content'), '公開日または本文がありません')
        cat = row.get('category')
        require(isinstance(cat,dict), '分類の参照がありません')
        if cat.get('name') == '支援事例' or row['id'] == HITA_STORY_ID:
            require(CASE_CATEGORY_ID and HITA_STORY_ID and
                    CASE_CATEGORY_ID not in CATEGORIES.values() and
                    HITA_STORY_ID not in MIGRATION_IDS and
                    cat.get('name') == '支援事例' and cat.get('id') == CASE_CATEGORY_ID and
                    row['id'] == HITA_STORY_ID, '未照合の支援事例または分類変更です')
        else:
            require(cat.get('name') in CATEGORIES and CATEGORIES[cat['name']]==cat.get('id'),
                    '分類の対応を確認してください')
        require(not any(k in row for k in ('draftKey','status','caseStudy')),
                '想定外の公開状態またはスキーマです')
