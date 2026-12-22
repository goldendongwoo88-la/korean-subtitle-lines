"""korean-subtitle-lines: 한국어 자막 줄 나누기 / Korean subtitle line breaking

screens(text, limit) -> [['맏며느리 얼굴은 환해졌고,', '둘째는 저도 모르게 주판알을 딱 튕겼습니다.'], ...]
- 자막 한 장 = 한 문장. 한 줄에 다 들어가면 한 줄, 아니면 두 줄.
- 줄은 쉼표·「~고/~며/~는데/~지만…」 끝에서 먼저 끊고, 두 줄 길이를 비슷하게. 낱말 중간에서는 절대 안 끊음.
- 두 줄로도 넘치면 문장을 뜻 덩어리에서 나눠 자막 여러 장으로(세 줄 금지).
- 이어지는 말(숫자+단위, 꾸밈말+이름, 「~ㄹ 수 있다」 등)은 한 줄에 묶음.
ASS 에서는 '\\N'.join(줄) + WrapStyle: 2(자동 줄바꿈 끔)로 쓴다.
kiwipiepy 가 깔려 있으면 형태소 품사로 더 자연스럽게 끊고, 없으면 낱말 끝 목록만 쓴다.

Splits Korean subtitle text into 1-2 line screens without breaking words,
preferring clause boundaries and keeping bound phrases together.
Optional dependency: kiwipiepy (morphological analysis).
"""
import math
import re

SENT = re.compile(r'[^.!?…]+(?:[.!?…]+["\'」』”’]?)\s*|[^.!?…]+$')
CLAUSE = re.compile(r'(,|，|고|며|면서|는데|은데|ㄴ데|지만|어서|아서|해서|니|니까|자|면|도록|려고|듯이|듯|던|며는|기에|느라|다가|더니|거든|든지|는지|어도|아도|여도|해도)$')
NARROW = set(',.!?…·()"' + chr(39) + '“”‘’「」『』')   # 좁은 문장부호


def _bonus(word):
    if re.search(r'[,，]$', word): return 3.0
    if re.search(r'[.!?…]["\'」』”’]?$', word): return 3.0
    return 1.5 if CLAUSE.search(word) else 0.0


def W(s):
    """화면 폭(한글 한 자 = 1) — 띄어쓰기·문장부호는 좁고 영숫자는 절반쯤."""
    return sum(0.35 if ch == ' ' else 0.4 if ch in NARROW else 0.6 if ch.isascii() else 1.0 for ch in s)


def _spaces(s):
    return [k for k, ch in enumerate(s) if ch == ' ']


def _best_cut(s, left_max, target, right_max=None):
    """s 를 띄어쓰기 k 에서 [:k] / [k+1:] 로 나눔 — 왼쪽 ≤ left_max(오른쪽 ≤ right_max), target 에 가깝고 뜻 끊김이면 가산."""
    best, bk = None, -1
    for k in _spaces(s):
        lw, rw = W(s[:k]), W(s[k + 1:])
        if lw > left_max or k < 2: continue
        if right_max is not None and rw > right_max: continue
        word = s[:k].split(' ')[-1]; nxt = s[k + 1:].split(' ')[0]
        b = _bonus(word); tg = _word_tags(s).get(k, '')
        if b == 1.5 and (tg[:1] == 'N' or tg in ('ETM', 'MM', 'JKG')): b = 0.0
        score = abs(lw - target) / max(target, 1) - 0.25 * b
        if rw < 3.5: score += 1.0
        if not b:
            score += 0.5 * _bond_tag(word, tg) + (0.5 if re.match(r'아니[라고다었]|아닌', nxt) else 0.0) + (0.5 if word.endswith('지') and re.match(r'(못|않|말)', nxt) else 0.0)
            if tg in ('JX', 'JKS'): score -= 0.08
        if best is None or score < best: best, bk = score, k
    return bk


def two_lines(s, limit):
    """한 문장(≤ 2*limit)을 1~2줄로 — 두 줄 다 limit 안에 못 넣으면 None(부르는 쪽이 장을 더 나눔)."""
    s = s.strip()
    if W(s) <= limit: return [s]
    k = _best_cut(s, limit, W(s) / 2, limit)
    if k >= 0: return [s[:k].strip(), s[k + 1:].strip()]
    return None


def _two_lines_loose(s, limit):
    k = _best_cut(s, limit, W(s) / 2)
    if k < 0:
        sp = _spaces(s)
        if not sp: return [s[:limit], s[limit:]] if len(s) > limit else [s]
        k = min(sp, key=lambda x: abs(x - len(s) / 2))
    return [s[:k].strip(), s[k + 1:].strip()]


def _pieces(s, limit):
    """두 줄에 안 들어가는 긴 문장 → 뜻 덩어리 여러 개(각 ≤ 2*limit)."""
    s = s.strip()
    if W(s) <= 2 * limit: return [s]
    n = math.ceil(W(s) / (2 * limit))
    k = _best_cut(s, 2 * limit, W(s) / n)
    if k < 0:
        sp = _spaces(s)
        if not sp: return [s[:2 * limit]] + _pieces(s[2 * limit:], limit)
        k = min(sp, key=lambda x: abs(x - 2 * limit))
    return [s[:k].strip()] + _pieces(s[k + 1:], limit)


def screens(text, limit):
    """글 → 자막 장 목록(장마다 줄 1~2개)."""
    text = re.sub(r'\s+', ' ', str(text or '')).strip()
    out = []
    for sent in SENT.findall(text):
        sent = sent.strip()
        if not sent: continue
        out += _fit(sent, limit)
    return out


def _fit(s, limit, depth=0):
    """뜻 덩어리 → 두 줄 장들(두 줄에 안 맞으면 가운데 뜻 끊김에서 반으로 나눠 다시)."""
    res = []
    for p in _pieces(s, limit):
        r = two_lines(p, limit)
        if r is None and depth < 4 and len(_spaces(p)) >= 1:
            k = _best_cut(p, W(p), W(p) / 2)
            if k > 0: res += _fit(p[:k], limit, depth + 1) + _fit(p[k + 1:], limit, depth + 1); continue
        res.append(r or _two_lines_loose(p, limit))
    return res


def ass_screens(text, limit):
    """ASS 용 문자열 목록('\\N' 로 이은 두 줄)."""
    return ['\\N'.join(ls) for ls in screens(text, limit)]


def limit_for(width, font_size, margin_l=0, margin_r=0, fill=0.96):
    """한 줄에 들어가는 폭(W 단위 · 한글 한 자 ≈ 글자 크기 폭)."""
    return max(6, int((width - margin_l - margin_r) * fill / font_size))

_G = '⁠'
_NUM = r'(?:\d+|(?:스물|서른|마흔|쉰|예순|일흔|여든|아흔)(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉)?|한|두|세|네|다섯|여섯|일곱|여덟|아홉|열|열한|열두|열세|열네|스무|몇|일|이|삼|사|오|육|칠|팔|구|십|백|천|만)'
_UNIT = r'(?:명|번|살|학년|시간|개|마리|년|달|층|가지|사람|시|분|초|원|장|권|편|배|날|군데|쌍|채|그루|잔|병|학기|반|등|자루|냥|되|해|섬|벌|켤레|통|칸|첩|필)'
_PAIRS = [re.compile(r'(?<![가-힣\d])(' + _NUM + r') (?=' + _UNIT + r')'),
          re.compile(r'(?<![가-힣])(그|이|저|내|네|제|이런|그런|저런|어떤|다른|모든|온|맨|큰|작은|첫|옛|새|더|덜|가장|아주|너무|안|못|다|꼭|막|딱) (?=[가-힣])'),
          re.compile(r'([가-힣]*(?:할|될|볼|갈|올|을|를|ㄹ)) (?=수 (?:있|없))'), re.compile(r'(수) (?=있|없)'), re.compile(r'([가-힣]+) (?=것(?:이|을|은|도|같|처)|때문|뿐|만큼|듯|채|적이|줄 )')]


_ADJ = r'(?:붉은|뜨거운|따뜻한|차가운|이상한|행복한|떨리는|깊은|넓은|어두운|밝은|좋은|나쁜|젊은|늙은|예쁜|무서운|슬픈|긴|짧은|높은|낮은|하얀|검은|푸른|빨간|같은)'
_PAIRS += [re.compile(r'([가-힣]+[어아여워해져쳐줘봐]) (?=(?:보|봤|봐|본|볼|주|줬|줘|준|줄|놓|놨|두|뒀|버리|버렸|있|있었|드리|드렸)[가-힣]*)')]
_PAIRS += [re.compile(r'([가-힣]+) (?=같은|같이|된 )'), re.compile(r'(?<![가-힣])(' + _ADJ + r') (?=[가-힣])'), re.compile(r'([가-힣]+) (?=(?:위|앞|뒤|옆|안|밖|속|밑|아래|근처|사이|중)(?:에|으|의|에서|로|쪽|$|[ ,.]))')]
_PAIRS += [re.compile(r'(?<![가-힣])(줄) (?=(?:알|몰|모르)[가-힣]*)'), re.compile(r'(?<![가-힣])(뻔|척|체) (?=(?:했|하|한|해)[가-힣]*)'), re.compile(r'([가-힣]+) (?=(?:뻔|척)[ ' + _G + '])')]


_RIEUL = '[' + ''.join(chr(c) for c in range(0xAC00, 0xD7A4) if (c - 0xAC00) % 28 == 8) + ']'
_PAIRS += [re.compile(r'([가-힣]*' + _RIEUL + r') (?=수[ ' + _G + r'](?:있|없)|거(?:예|야|에|라|든|잖)|것|때[ ' + _G + r',.!?]|때$|만큼)')]


def _glue(t, n=99):
    for r in _PAIRS[:n]: t = r.sub(lambda m: m.group(1) + _G, t)
    return t


_ass_screens0 = ass_screens


def _quote_sents(text):
    """문장 나누기 + 마침표 없이 따옴표로 끝난 대사(「…사람이지" 혼서에 적힌…」)도 그 뒤에서 문장을 가름(대사 끝과 다음 문장이 한 자막에 붙던 것).
    곧은 따옴표(")는 문장 안에서 짝수 번째가 닫는 것 · 둥근 닫는 따옴표(” 」 』)는 늘 닫는 것 · 닫는 따옴표 바로 앞이 한글이고 뒤에 빈칸+글이 올 때만."""
    out, n = [], 0
    for s in SENT.findall(text):
        st = 0
        for i, ch in enumerate(s):
            if ch == '"': n += 1
            닫 = (ch == '"' and n % 2 == 0) or ch in '”」』'
            if 닫 and i > 0 and re.match(r'[가-힣]', s[i - 1]) and s[i + 1:i + 2] == ' ' and s[i + 2:].strip():
                out.append(s[st:i + 1]); st = i + 2
        out.append(s[st:])
    return [x for x in out if x.strip()]


def ass_screens(text, *a, **k):
    """한 문장 두 줄 나누기 + 이어지는 말 묶음(위). 문장마다 · 묶어서 한 줄에 안 들어가면 덜 묶고, 그래도 안 되면 원래대로."""
    lim = int(a[0] if a else k.get('limit') or 99); out = []; cut = chr(92) + 'N'
    long_ = lambda g: any(W(re.sub(r'\{[^}]*\}', '', ln)) > lim + 1 for s in g for ln in s.split(cut))
    for sent in _quote_sents(re.sub(r'\s+', ' ', str(text or '')).strip()):
        base = _ass_screens0(sent, *a, **k); best = base
        for n in (99, 5, 1):
            g = _ass_screens0(_glue(sent, n), *a, **k)
            if ' '.join(g).replace(cut, ' ').replace(_G, ' ').split() != sent.split(): continue
            if not long_(g) or (long_(base) and max(len(x) for x in g) <= max(len(x) for x in base)): best = g; break
        out += best
    return [s.replace(_G, ' ') for s in out]


def fix_caps(caps, n=None):
    """한 줄 자막 조각 목록(조각 = 화면에 차례로 뜨는 한 줄)에서 이어지는 말이 조각 사이에서 갈리면 낱말을 옆 조각으로 옮김.
    갈린 곳이 없으면 그대로 돌려줌(멀쩡한 조각은 안 건드림). n = 한 조각 글자 수 한도(없으면 지금 가장 긴 조각 = 화면 폭을 안 넘김)."""
    cs = [str(c).strip() for c in (caps or []) if str(c).strip()]
    if len(cs) < 2: return list(caps or [])
    n = int(n or max(len(c) for c in cs))
    for _ in range(len(cs) * 2):
        joined = ' '.join(cs); g = _glue(joined); ws = joined.split(' '); glued, pos = [], 0
        for w in ws[:-1]: pos += len(w); glued.append(g[pos] == _G); pos += 1
        bad, k = None, 0
        for i, c in enumerate(cs[:-1]):
            k += len(c.split(' '))
            if glued[k - 1]: bad = i; break
        if bad is None: break
        a, b = cs[bad].split(' '), cs[bad + 1].split(' ')
        L = 1
        while L < len(a) and glued[k - 1 - L]: L += 1
        R = 1
        while R < len(b) and glued[k - 1 + R]: R += 1
        opts = []
        if len(a) > L: opts.append((' '.join(a[:-L]), ' '.join(a[-L:] + b)))
        if len(b) > R: opts.append((' '.join(a + b[:R]), ' '.join(b[R:])))
        fit = [o for o in opts if max(len(o[0]), len(o[1])) <= n]
        if not fit: break
        x, y = min(fit, key=lambda o: abs(len(o[0]) - len(o[1])))
        cs[bad:bad + 2] = [x, y]
    return cs


_AUX = re.compile(r'^(주세요|줘요|주고|주는|줄|주면|주시|드려요|드릴|드리|보세요|봐요|보고|있어요|있는|있고|있다|없어요|싶|놓|두세요)')
_CONN = re.compile(r'[어아여해겨워려와져쳐줘봐]$')
_ADN = re.compile(r'(하는|히는|되는|리는|이는|기는|지는|치는|있는|없는|쉬운|어려운|많은|적은|같은|다른|새는|오는|가는|드는|도는|맞는|좋은|나쁜|된|할|될|곱은|굽은|굳은|낡은|해진|여윈|야윈)$')
_KIWI = []


def adnominal(word):
    """꾸미는 말(뒤 이름을 꾸밈 = 쓸·귀한·먹은·그런·이런)인지 — 뒤 낱말과 갈리면 어색함(「쓸 / 얼음은」「귀한 / 물건」).
    형태소 분석(kiwipiepy · 끝 형태소가 관형형 어미 ETM 이나 관형사 MM)과 예전 낱말 끝 목록을 함께 봄. 분석기가 없으면 목록만."""
    w = word.strip().rstrip('"\'」』”’')
    if not w or w[-1] in ',，.!?…':
        return False
    if _ADN.search(w):
        return True
    t = _last_tag(w)
    return t in ('ETM', 'MM', 'JKG')


def _last_tag(w):
    """낱말 끝 형태소의 품사(kiwipiepy) · 분석기가 없으면 ''."""
    if not _KIWI:
        try:
            from kiwipiepy import Kiwi
            _KIWI.append(Kiwi())
        except Exception:
            _KIWI.append(None)
    k = _KIWI[0]
    if k is None:
        return ''
    try:
        t = k.tokenize(w)
        return t[-1].tag if t else ''
    except Exception:
        return ''


def bond(word):
    """이 낱말 뒤에서 끊으면 얼마나 어색한가(0~1).
    1.0 = 꾸미는 말(관형형·관형사·「~의」) · 0.7 = 조사 없는 맨 이름(강가 얼음 창고 · 바깥 열기) · 0.6 = 꾸미는 부사(꽁꽁·아주) · 0 = 끊어도 됨."""
    w = word.strip().rstrip('"\'」』”’')
    if not w or w[-1] in ',，.!?…':
        return 0.0
    if adnominal(w):
        return 1.0
    t = _last_tag(w)
    if t in ('NNG', 'NNP', 'NNB', 'NR', 'SN', 'XSN'):
        return 0.7
    if t == 'MAG':
        return 0.6
    return 0.0


_STAGS = {}


def _word_tags(s):
    """문장 s 를 한 번에 분석해 띄어쓰기 자리 k 마다 그 앞 낱말 끝 형태소 품사 {k: tag}(· 낱말 둘만 떼면 「자 끝」의 「자」를 감탄사로 봄) · 분석기가 없으면 빈 값."""
    if s not in _STAGS:
        _last_tag('')
        kw, toks = (_KIWI[0] if _KIWI else None), []
        if kw is not None:
            try: toks = kw.tokenize(s.replace(_G, ' '))
            except Exception: toks = []
        out = {}
        for k in _spaces(s):
            inside = [t for t in toks if t.start < k]
            out[k] = inside[-1].tag if inside else ''
        _STAGS[s] = out
    return _STAGS[s]


def _bond_tag(word, tg):
    """bond() 와 같은 잣대를 문맥 품사(tg)로 — 1.0 꾸미는 말 · 0.7 조사 없는 맨 이름 · 0.6 꾸미는 부사 · 0 끊어도 됨."""
    w = word.strip().rstrip('"\'」』”’')
    if not w or w[-1] in ',，.!?…': return 0.0
    if _ADN.search(w) or tg in ('ETM', 'MM', 'JKG'): return 1.0
    if tg in ('NNG', 'NNP', 'NNB', 'NR', 'SN', 'XSN'): return 0.7
    return 0.6 if tg == 'MAG' else 0.0


_CLAUSE_CUT = re.compile(r'(어도|아도|여도|해도|면서|는데|은데|지만|니까|어서|아서|해서|고|며|면)$')
_OKCUT = re.compile(r'(으로|로|에서|에게|에|까지|부터|은|는|이|가|도|요)$')


def _cut_cost(a, b, glued):
    c = 10.0 if glued else 0.0
    if _AUX.match(b) and _CONN.search(a): c += 8
    if adnominal(a): c += 6
    elif re.search(r'[,，.!?…]["\'」』”’]?$', a) or _CLAUSE_CUT.search(a): c -= 3
    elif _OKCUT.search(a): c -= 2
    return c


MAX_SEARCH_WORDS = 14


def cap_chunks(text, n=14):
    """대사 → 한 줄 자막 조각(조각마다 n자 안 · 화면에 차례로 뜸). 문장마다 따로 · 이어지는 말·꾸밈말+이름·「~어 주세요」 는 안 가름 ·
    쉼표·조사 뒤에서 먼저 끊고 조각 길이를 고르게. 한 낱말이 n 보다 길면 그 낱말만 한 조각."""
    from itertools import combinations
    out = []
    for sent in re.split(r'(?<=[.!?])\s+', re.sub(r'\s+', ' ', str(text or '')).strip()):
        if not sent: continue
        if len(sent) <= n: out.append(sent); continue
        w = sent.split(' ')
        if len(w) > MAX_SEARCH_WORDS:   # 낱말이 많으면 모든 경우를 견주지 않고 앞에서부터 채움(계산량 폭발 막기)
            cur = ''
            for x in w:
                if cur and len(cur) + 1 + len(x) > n: out.append(cur); cur = x
                else: cur = (cur + ' ' + x) if cur else x
            if cur: out.append(cur)
            continue
        g = _glue(sent); pos, cost = 0, []
        for i in range(len(w) - 1):
            pos += len(w[i]); cost.append(_cut_cost(w[i], w[i + 1], g[pos] == _G)); pos += 1
        best, m0 = None, None
        for m in range(2, len(w) + 1):
            if m0 and m > m0 + 1: break
            for cuts in combinations(range(len(w) - 1), m - 1):
                parts = [' '.join(w[a + 1:b + 1]) for a, b in zip((-1,) + cuts, cuts + (len(w) - 1,))]
                if any(len(p) > n and ' ' in p for p in parts): continue
                L = [len(p) for p in parts]; m0 = m0 or m
                sc = sum(cost[c] for c in cuts) + 0.4 * (max(L) - min(L)) + 5 * (m - 2)
                if best is None or sc < best[0]: best = (sc, parts)
        out += best[1] if best else [sent]
    return out


if __name__ == '__main__':
    for t, want in (('12월, 이 생년은 꼭 들으세요.', ['12월, 이 생년은', '꼭 들으세요.']),
                    ('가족 중에 한 명만 있어도 돈이 풀려요. 몇 년생인지 댓글 남겨 주세요.', ['가족 중에 한 명만 있어도', '돈이 풀려요.', '몇 년생인지 댓글', '남겨 주세요.']),
                    ('토끼띠, 63, 75, 87, 99년생. 말이 꼬이기 쉬운 달이에요.', ['토끼띠, 63, 75,', '87, 99년생.', '말이 꼬이기', '쉬운 달이에요.']),
                    ('해당되면 이번 달은 말 한마디 아끼세요.', ['해당되면 이번 달은', '말 한마디 아끼세요.'])):
        assert cap_chunks(t, 14) == want, (t, cap_chunks(t, 14))
    assert fix_caps(['그날 밤도 열세', '명의 아이들이'], 12) == ['그날 밤도', '열세 명의 아이들이'], fix_caps(['그날 밤도 열세', '명의 아이들이'], 12)
    assert fix_caps(['그날 밤도 열세', '명의 아이들이']) == ['그날 밤도 열세', '명의 아이들이']
    assert fix_caps(['소띠, 85·97년생.', '이달의 주인공이에요.']) == ['소띠, 85·97년생.', '이달의 주인공이에요.']
    assert fix_caps(['친구의 코에서 붉은', '피가 흘러내렸다'], 12) == ['친구의 코에서', '붉은 피가 흘러내렸다'], fix_caps(['친구의 코에서 붉은', '피가 흘러내렸다'], 12)
    duck = ['계속 꽥꽥대며 시비 거는 줄', '알았는데 시선 끝을 보니까']
    assert fix_caps(duck, 20) == ['계속 꽥꽥대며 시비', '거는 줄 알았는데 시선 끝을 보니까'], fix_caps(duck, 20)
    assert fix_caps(duck, 18) == duck
    assert fix_caps(['넘어질 뻔', '했는데 버텼어'], 18) == ['넘어질 뻔 했는데', '버텼어'], fix_caps(['넘어질 뻔', '했는데 버텼어'], 18)
    for a, b in (('물만 부으면 바로 비울', '수 있어요'), ('집에서도 쉽게 만들', '수 있어요'), ('이건 다 팔', '거예요'), ('문을 열', '때 조심해요')):
        r = fix_caps([a, b], 30)
        assert not r[0].endswith(a.split()[-1]) or len(r) == 1, (a, b, r)
    assert fix_caps(['겨울이 오면', '수돗물이 얼어요'], 30) == ['겨울이 오면', '수돗물이 얼어요']
    assert fix_caps(['물을 끓일', '때마다 소리가 나요'], 30) == ['물을 끓일', '때마다 소리가 나요']
    t = '맏며느리 얼굴은 환해졌고, 둘째는 저도 모르게 주판알을 딱 튕겼습니다.'
    r = screens(t, 26)
    assert r == [['맏며느리 얼굴은 환해졌고,', '둘째는 저도 모르게 주판알을 딱 튕겼습니다.']], r
    assert screens('그때였습니다.', 12) == [['그때였습니다.']]
    assert screens(t, 21) == [['맏며느리 얼굴은 환해졌고,', '둘째는 저도 모르게 주판알을 딱 튕겼습니다.']], screens(t, 21)
    for s in screens('그때였습니다. 수풀 속에서 칼을 든 사내 다섯이 길을 막아섰고, 도령은 숨을 죽인 채 뒷걸음질 쳤습니다. 하지만 이미 늦었습니다.', 14):
        assert len(s) <= 2 and all(W(x) <= 14 for x in s), s
        print(' / '.join(s))
    print('통과')
