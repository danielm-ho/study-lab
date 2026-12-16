#!/usr/bin/env python3
"""Study Lab quality gate.

Usage: python3 gate.py path/to/lab.html [outdir] [--quick | --static]

  (default)  content checks, then a click-through at desktop and phone size in light
             and dark (the four run in parallel), plus reduced-motion and
             celebrations-off runs. Run this before every publish.
  --quick    content checks plus one desktop-light click-through. Use while building.
  --static   content checks only, no browser (needs Node.js). Used automatically when
             Playwright isn't installed; the report then says browser checks were skipped.

Writes gate-report.md, answer-key.md, cold-read.md (every screen as plain text, to read as the student) and screenshots into outdir (default: ./gate next
to the page).
Content checks: sources, Learn cards, word limits, how-to rows, specific hints,
self-containment, step types the gate knows, em-dashes, options that give the answer away
(right answer longest or shortest too often, a lone sub-line, words echoed from the question).
Quick checks (a level's optional `check` questions): content rules like quiz questions, no repeats of quiz
questions, and in the browser both paths (a miss leads to the Learn card, right and sure offers the skip).
Browser checks: every option, sort answer, builder and quiz path; gating, streak,
review pile, celebrations, reduced motion, resume, overflow, raw-markup leaks,
overlapping or clipped text, text contrast, phone layout.
Exit code 1 if any hard failure.
"""
import itertools, json, re, sys, html, pathlib, shutil, subprocess, tempfile, multiprocessing
from concurrent.futures import ProcessPoolExecutor
try:
    from playwright.sync_api import sync_playwright
    HAVE_PW = True
except ImportError:
    HAVE_PW = False

# the page is published inside this skeleton, so the gate tests it the same way
SKEL_HEAD = '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"><style>:root{color-scheme:light;padding-top:env(safe-area-inset-top);padding-bottom:env(safe-area-inset-bottom)}body{margin:0;font:14px system-ui}img{max-width:100%}[hidden]{display:none!important}</style></head><body>'
SKEL_TAIL = '</body></html>'

out = wrapped = None   # set by main() or a browser worker
FAIL, WARN = [], []
def fail(m): FAIL.append(m)
def warn(m): WARN.append(m)
def strip(h): return re.sub(r'\s+', ' ', html.unescape(re.sub(r'</?[A-Za-z!][^>]*>', ' ', h or ''))).strip()   # only real tags, so a raw '5 < 6' survives

# step types the engine can render; every graded one needs a walker branch below and answer-key lines
GRADED = ('choice', 'sort', 'builder', 'clause', 'grid', 'ces', 'trace', 'write')   # trace = guided step-through, write = write on paper then self-grade (2.0)
KNOWN = GRADED + ('info', 'sandbox')   # sandbox = the playground: free play, not graded

GENERIC_HINT = re.compile(r'\b(reread|re-read|look above|the diagram above|think again|try again)\b', re.I)

def walk(page, tag, shots):
    errs = []
    page.on('pageerror', lambda e: errs.append(f'pageerror: {e}'))
    page.on('console', lambda m: errs.append(f'console.{m.type}: {m.text}') if m.type == 'error' and 'fonts.g' not in m.text and 'ERR_' not in m.text else None)
    page.goto(wrapped.as_uri())
    page.evaluate('localStorage.clear()')
    page.reload()
    page.wait_for_timeout(150)
    lab = page.evaluate('LAB')
    def S(): return page.evaluate('window.__lab.S')
    def overflow(where):
        w = page.evaluate('[document.documentElement.scrollWidth, document.documentElement.clientWidth]')
        if w[0] > w[1] + 1:
            fail(f'[{tag}] horizontal page scroll at {where} ({w[0]} > {w[1]})')
    def leak(where):
        txt = page.inner_text('body')
        m = re.search(r'</?(div|span|b|p|table)\b|class=\"|&lt;|&gt;|\$\{', txt)
        if m: fail(f'[{tag}] raw markup visible at {where}: ...{txt[max(0,m.start()-30):m.start()+40]!r}...')
    def overlap(where):
        bad = page.evaluate('''()=>[...document.querySelectorAll('.link')].filter(l=>{const a=l.querySelector('.m.l'),b=l.querySelector('.m.r');if(!a||!b||!a.offsetParent)return false;const x=a.getBoundingClientRect(),y=b.getBoundingClientRect();return x.right>y.left-2}).map(l=>l.querySelector('.verb').textContent)''')
        if bad: fail(f'[{tag}] multiplicity tags overlap at {where}: {bad}')
    def S_lab(where):
        return page.evaluate('window.LAB.levels[window.__lab.S.lv].learn')
    def learn_view(where, shoot):
        if S()['view'] != 'learn': fail(f'[{tag}] {where}: level opens without its Learn card'); return
        overflow(where + ' learn'); leak(where + ' learn'); overlap(where + ' learn'); clipped(where + ' learn'); textcontrast(where + ' learn')
        if not page.query_selector('#work .idea') or not page.query_selector('#work .worked'): fail(f'[{tag}] {where}: Learn card missing the idea or the worked example')
        for _ in range(6):
            b = page.query_selector('#lstep')
            if not b: break
            b.click(); page.wait_for_timeout(20)
        want = len((S_lab(where) or {}).get('steps', []))
        got = len(page.query_selector_all('#work .lsteps li'))
        if got != want: fail(f'[{tag}] {where}: revealed {got} of {want} worked-example steps')
        if not page.query_selector('#skip-learn'): fail(f'[{tag}] {where}: Learn card has no skip')
        if shoot and shots is not None: page.wait_for_timeout(400); page.screenshot(path=str(out / f'{tag}-learn.png'))
        if not next_enabled(): fail(f'[{tag}] {where}: cannot start from the Learn card')
        click_next()
        if S()['view'] != 'step': fail(f'[{tag}] {where}: Start did not open the first question')
    def read_view(where, shoot):
        lvd = page.evaluate('window.LAB.levels[window.__lab.S.lv]')
        R0 = lvd.get('read') or {}
        if S()['view'] != 'read': fail(f'[{tag}] {where}: level opens without its reading'); return
        overflow(where + ' read'); leak(where + ' read'); clipped(where + ' read'); textcontrast(where + ' read')
        if R0.get('short'):
            if not page.query_selector('#work .short'): fail(f'[{tag}] {where}: read.short is set but the short version is not shown first')
            if not page.query_selector('#work details.full'): fail(f'[{tag}] {where}: the full version is not folded below the short one')
            else: page.click('#work details.full > summary'); page.wait_for_timeout(30)
        got = len(page.query_selector_all('#work .rsec'))
        if got != len(R0.get('sections') or []): fail(f'[{tag}] {where}: shows {got} of {len(R0.get("sections") or [])} reading sections')
        if len(page.query_selector_all('#work .sheet li')) != len(R0.get('sheet') or []): fail(f'[{tag}] {where}: the cheat sheet lines on the reading do not match read.sheet')
        if not page.query_selector('#skip-learn'): fail(f'[{tag}] {where}: the reading has no skip to the questions')
        if shoot and shots is not None: page.wait_for_timeout(400); page.screenshot(path=str(out / f'{tag}-read.png'))
        if not next_enabled(): fail(f'[{tag}] {where}: cannot start practice from the reading')
        click_next()
        if S()['view'] != 'step': fail(f'[{tag}] {where}: Start practice did not open the first question')
    def textcontrast(where):
        # text inside the dark panel or a dark context box must read against its own nearest background
        bad = page.evaluate('''()=>{
          const rgb=c=>{const m=c.match(/[\\d.]+/g);return m?m.map(Number):[0,0,0,0]};
          const L=a=>{const s=a.slice(0,3).map(x=>{x/=255;return x<=.03928?x/12.92:Math.pow((x+.055)/1.055,2.4)});return .2126*s[0]+.7152*s[1]+.0722*s[2]};
          const bg=e=>{for(let n=e;n;n=n.parentElement){const c=rgb(getComputedStyle(n).backgroundColor);if(c.length<4||c[3]>0.5)return c}return [255,255,255,1]};
          const out=[];
          for(const e of document.querySelectorAll('#rail td,#rail th,#rail p,#rail li,#rail .codeish,#rail .tcap,#rail .who,.context td,.context th,.context .codeish,.context .tcap,.context p,.model p,.model .rel,.drawer td,.drawer p')){
            if(!e.offsetParent||!e.textContent.trim())continue;
            const a=L(rgb(getComputedStyle(e).color)),b=L(bg(e)),r=(Math.max(a,b)+.05)/(Math.min(a,b)+.05);
            if(r<3)out.push(e.textContent.trim().slice(0,20)+' ('+r.toFixed(2)+')')}
          return out}''')
        if bad: fail(f'[{tag}] unreadable text at {where}: {bad[:3]}')
    def clipped(where):
        bad = page.evaluate('''()=>[...document.querySelectorAll('.ent-h,.ent-b,.opt-t b,.tile,.stamp,.chipb .lbl')].filter(e=>e.offsetParent&&e.scrollWidth>e.clientWidth+1).map(e=>e.textContent.trim().slice(0,30))''')
        if bad: fail(f'[{tag}] clipped text at {where}: {bad[:4]}')
    def phone_checks(where):
        if page.viewport_size['width'] >= 900: return
        h = page.evaluate("(()=>{const a=document.querySelector('.actions');return a?a.getBoundingClientRect().height/innerHeight:0})()")
        if h > 0.2: fail(f'[{tag}] {where}: phone action bar covers {h:.0%} of the screen (keep it under 20%)')
        page.evaluate("document.querySelector('#result')&&document.querySelector('#result').scrollIntoView({block:'center'})"); page.wait_for_timeout(30)
        vis = page.evaluate('''(()=>{const d=[...document.querySelectorAll('#rail .dia, #rail .pin')].find(e=>e.offsetParent); if(!d) return null; const r=d.getBoundingClientRect(); return r.top>=-1 && r.bottom<=innerHeight+1})()''')
        if vis is False: fail(f'[{tag}] {where}: on a phone the pinned diagram or .pin scrolls out of view while reading the result')
        page.evaluate('window.scrollTo(0,0)')
    def next_enabled():
        b = page.query_selector('#next')
        return b is not None and b.is_enabled()
    def click_next():
        b = page.query_selector('#next')
        if b is None or not b.is_enabled():
            fail(f'[{tag}] stuck: Next unavailable at L{S()["lv"]+1}.{S()["st"]+1} ({S()["view"]})')
            page.evaluate('window.__lab.skip()'); page.wait_for_timeout(40); return
        page.click('#next'); page.wait_for_timeout(40)

    if lab.get('plan'):
        if S()['view'] != 'plan': fail(f'[{tag}] LAB.plan is set but the page does not open on the plan')
        else:
            overflow('plan'); leak('plan')
            n_items = len(page.query_selector_all('#work .plan-list li'))
            if n_items != len(lab['plan'].get('items') or []): fail(f'[{tag}] the plan shows {n_items} of {len(lab["plan"].get("items") or [])} items')
            if shots is not None: page.wait_for_timeout(300); page.screenshot(path=str(out / f'{tag}-plan.png'))
            click_next()
            if S()['view'] == 'plan': fail(f'[{tag}] Start level 1 does not leave the plan')
    first_check = next((i for i, l in enumerate(lab['levels']) if l.get('type') != 'quiz' and l.get('check')), None)
    first_read = next((i for i, l in enumerate(lab['levels']) if l.get('read')), None)
    asked = False
    def check_flow(li, lv, mode):
        # mode 'miss': a wrong answer, then the Learn card. mode 'guess': all right but the last one guessed, which must not pass.
        # mode 'pass': right and sure on all, then "Do the level anyway".
        where = f'L{li+1} check'
        if S()['view'] != 'check': fail(f'[{tag}] {where}: level has a quick check but opens on {S()["view"]!r}'); return False
        s0 = S()['streak']; pile0 = len(S()['missed']) + len(S()['guessed'])
        qs = lv['check']
        for k, q in enumerate(qs):
            w = f"{where} {q['id']}"
            overflow(w); leak(w); overlap(w); clipped(w); textcontrast(w)
            if next_enabled(): fail(f'[{tag}] {w}: Next enabled before answering')
            if not page.query_selector('#skip-check'): fail(f'[{tag}] {w}: no way to skip the check and go to the lesson')
            if lab.get('notice') and k == 0 and not page.query_selector('#work .notice'): fail(f'[{tag}] {w}: LAB.notice is set but no notice shows on the page')
            wrong = mode == 'miss' and k == 0
            pick = (q['a'] + 1) % len(q['o']) if wrong else q['a']
            page.click(f'[data-kopt="{pick}"]'); page.wait_for_timeout(30)
            if page.query_selector('[data-verdict]'): fail(f'[{tag}] {w}: result shown before the confidence tap')
            guess = (mode == 'miss' and k > 0) or (mode == 'guess' and k == len(qs) - 1)
            page.click('#conf-guess' if guess else '#conf-sure'); page.wait_for_timeout(40)
            v = page.get_attribute('[data-verdict]', 'data-verdict')
            if v != ('bad' if wrong else 'ok'): fail(f'[{tag}] {w}: verdict {v}, expected {"bad" if wrong else "ok"}')
            if shots is not None and li == first_check and k == 0: page.wait_for_timeout(400); page.screenshot(path=str(out / f'{tag}-check.png'))
            if k == 0: phone_checks(w)
            click_next()
        cur = S(); K = (cur.get('checks') or {}).get(str(li)) or {}
        want = 'pass' if mode == 'pass' else 'learn'
        if K.get('result') != want: fail(f'[{tag}] {where}: result {K.get("result")!r}, expected {want!r}')
        if cur['streak'] != s0: fail(f'[{tag}] {where}: the quick check changed the streak ({s0} to {cur["streak"]}); it must not')
        if len(cur['missed']) + len(cur['guessed']) != pile0: fail(f'[{tag}] {where}: the quick check added to the review pile; it must not')
        overflow(where + ' end'); leak(where + ' end')
        if mode == 'pass':
            if lv['rule'] not in page.inner_text('#work'): fail(f'[{tag}] {where}: the skip screen does not show the level\'s rule')
            if shots is not None and not (out / f'{tag}-check-pass.png').exists(): page.wait_for_timeout(300); page.screenshot(path=str(out / f'{tag}-check-pass.png'))
            if not page.query_selector('#check-learn'): fail(f'[{tag}] {where}: a passed check has no "Do the level anyway"'); page.evaluate('window.__lab.S.view = window.LAB.levels[window.__lab.S.lv].learn ? "learn" : "step"; window.__lab.render()')
            else:
                page.click('#check-learn'); page.wait_for_timeout(40)
                if lv.get('read') and S()['view'] != 'step': fail(f'[{tag}] {where}: "practice it anyway" on a level with a reading should open the questions, with the reading one tap away')
        else:
            if page.query_selector('#check-learn'): fail(f'[{tag}] {where}: a missed check offers the skip')
            click_next()
            teach = 'read' if lv.get('read') else 'learn' if lv.get('learn') else None
            if teach:
                if S()['view'] != teach: fail(f'[{tag}] {where}: after a missed check, Next does not open the {"reading" if teach == "read" else "Learn card"}')
                elif page.query_selector('#back'):
                    page.click('#back'); page.wait_for_timeout(30)
                    if S()['view'] != 'check': fail(f'[{tag}] {where}: Back from the {"reading" if teach == "read" else "Learn card"} does not return to the check result')
                    click_next()
        if li in S()['cleared']: fail(f'[{tag}] {where}: the level was marked cleared without being skipped or finished')
        return True

    for li, lv in enumerate(lab['levels']):
        if lv.get('type') == 'quiz':
            continue
        page.evaluate(f'window.__lab.go({li})'); page.wait_for_timeout(40)
        if lv.get('check'):
            check_flow(li, lv, ('miss', 'pass', 'guess')[li % 3])
        elif S()['view'] == 'check': fail(f'[{tag}] L{li+1}: opens on a quick check but has no check questions')
        teach = 'read' if lv.get('read') else 'learn' if lv.get('learn') else None
        if teach == 'read' and S()['view'] == 'step' and lv.get('check') and ('miss', 'pass', 'guess')[li % 3] == 'pass':
            pass   # passed the check and chose to practice: the reading stays folded behind its button
        elif teach:
            if teach == 'read': read_view(f'L{li+1}', li == first_read)
            else: learn_view(f'L{li+1}', li == 3)
            # Back from the first question returns to the teaching view
            page.click('#back'); page.wait_for_timeout(30)
            if S()['view'] != teach:
                fail(f'[{tag}] L{li+1}: Back from the first question does not return to the {"reading" if teach == "read" else "Learn card"}')
                page.evaluate(f'window.__lab.go({li}); window.__lab.S.view="step"; window.__lab.S.st=0; window.__lab.render()'); page.wait_for_timeout(30)
            else:
                click_next()
        idea_checked = False
        for si, st in enumerate(lv['steps']):
            where = f"L{li+1}.{si+1} {st['id']}"
            cur = S()
            if cur['lv'] != li or cur['st'] != si:
                fail(f'[{tag}] navigation off at {where}: at L{cur["lv"]+1}.{cur["st"]+1}')
            overflow(where); leak(where); overlap(where); clipped(where); textcontrast(where)
            if lv.get('read') and not idea_checked:
                idea_checked = True
                b = page.query_selector('#readbtn')
                if not b: fail(f'[{tag}] {where}: no "Open the reading" button beside the question')
                else:
                    before = (S()['lv'], S()['st'])
                    b.click(); page.wait_for_timeout(40)
                    n_sec = len(page.query_selector_all('.drawer .rsec, #reader .rsec'))
                    if n_sec != len(lv['read'].get('sections') or []): fail(f'[{tag}] {where}: the reading beside the question shows {n_sec} of {len(lv["read"].get("sections") or [])} sections')
                    overflow(where + ' reading open'); leak(where + ' reading open'); textcontrast(where + ' reading open')
                    if shots is not None and li == first_read: page.wait_for_timeout(300); page.screenshot(path=str(out / f'{tag}-reading-open.png'))
                    page.keyboard.press('Escape'); page.wait_for_timeout(30)
                    if page.query_selector('.drawer'): fail(f'[{tag}] {where}: Escape does not close the reading')
                    if (S()['lv'], S()['st']) != before: fail(f'[{tag}] {where}: closing the reading did not return to the same question')
            if not asked and st['type'] in GRADED:
                asked = True
                b = page.query_selector('#askthis')
                if not b: fail(f'[{tag}] {where}: no "Ask about this" button on a question')
                else:
                    txt = page.evaluate('window.__lab.askText()')
                    title = strip(st.get('title', '').replace('**', ''))
                    if title[:30] not in txt: fail(f'[{tag}] {where}: "Ask about this" does not include the question ({title[:30]!r})')
                    if 'Review pile' in txt or 'Streak' in txt: fail(f'[{tag}] {where}: "Ask about this" copies the page chrome (streak, review pile) along with the question')
            if lv.get('learn') and not lv.get('read') and not idea_checked:
                idea_checked = True
                b = page.query_selector('[data-drawer="learn"]')
                if not b: fail(f'[{tag}] {where}: no "Show me the idea again" button')
                else:
                    b.click(); page.wait_for_timeout(30)
                    if not page.query_selector('.drawer .worked'): fail(f'[{tag}] {where}: idea drawer has no worked example')
                    elif len(page.query_selector_all('.drawer .lsteps li')) != len((lv['learn'].get('steps') or [])): fail(f'[{tag}] {where}: idea drawer does not show every step')
                    page.keyboard.press('Escape'); page.wait_for_timeout(20)
            if st.get('how') and not page.query_selector('.howrow'): fail(f'[{tag}] {where}: how-to row missing')
            if lab.get('notice') and si == 0 and not page.query_selector('#work .notice'): fail(f'[{tag}] {where}: LAB.notice is set but no notice shows on the page')
            t = st['type']
            if t == 'choice':
                if next_enabled(): fail(f'[{tag}] {where}: Next enabled before a pick')
                good = None
                for oi, o in enumerate(st['options']):
                    page.click(f'[data-opt="{oi}"]'); page.wait_for_timeout(60)
                    v = page.get_attribute('#result [data-verdict]', 'data-verdict')
                    if v != o['verdict']: fail(f'[{tag}] {where} option {oi+1}: verdict shown {v}, data says {o["verdict"]}')
                    if (o['verdict'] != 'bad') != next_enabled(): fail(f'[{tag}] {where} option {oi+1}: gate wrong (verdict {o["verdict"]})')
                    if o['verdict'] == 'bad' and not page.query_selector('.gate'): fail(f'[{tag}] {where}: disabled Next has no reason shown')
                    if oi == 0: phone_checks(f'{where} opt1')
                    overflow(f'{where} opt{oi+1}'); leak(f'{where} opt{oi+1}')
                    if shots and st['id'] in shots and oi == shots[st['id']]:
                        page.wait_for_timeout(1200); page.screenshot(path=str(out / f'{tag}-{st["id"]}-opt{oi+1}.png'), full_page=False)
                    if o['verdict'] == 'ok' and good is None: good = oi
                if good is None: good = next((i for i, o in enumerate(st['options']) if o['verdict'] == 'meh'), None)
                if good is None:
                    fail(f'[{tag}] {where}: no option passes, so this step can never be finished')
                    page.evaluate('window.__lab.skip()'); page.wait_for_timeout(30); continue
                if page.query_selector('#hintbtn'):
                    page.click('#hintbtn'); page.wait_for_timeout(30)
                    if not page.query_selector('.hint'): fail(f'[{tag}] {where}: hint did not open')
                page.click(f'[data-opt="{good}"]'); page.wait_for_timeout(30)
            elif t == 'sort':
                for ii, it in enumerate(st['items']):
                    wrong = (it[1] + 1) % len(st['buttons'])
                    page.click(f'[data-sort-item="{ii}"] [data-ans="{wrong}"]'); page.wait_for_timeout(20)
                    if not page.query_selector(f'[data-sort-item="{ii}"] .sfb.bad'): fail(f'[{tag}] {where} item {ii+1}: wrong answer shows no feedback')
                    if next_enabled(): fail(f'[{tag}] {where}: Next enabled with a wrong item')
                    page.click(f'[data-sort-item="{ii}"] [data-ans="{it[1]}"]'); page.wait_for_timeout(20)
                if not next_enabled(): fail(f'[{tag}] {where}: Next still disabled after all items right')
            elif t == 'builder':
                s0 = S()['streak']
                page.click('#check'); page.wait_for_timeout(30)
                if next_enabled(): fail(f'[{tag}] {where}: starting answer already passes (builder too easy or data wrong)')
                if page.query_selector('#model'): fail(f'[{tag}] {where}: model answer visible before a correct answer')
                if shots and st['id'] in shots:
                    page.screenshot(path=str(out / f'{tag}-{st["id"]}-checked.png'))
                for ci, c in enumerate(st['cols']):
                    for _ in range(5):
                        if S()['builder'][st['id']]['modes'][ci] == c['want']: break
                        page.click(f'[data-chip="{ci}"]'); page.wait_for_timeout(10)
                page.click('#check'); page.wait_for_timeout(40)
                if not page.query_selector('#model'): fail(f'[{tag}] {where}: model hidden after a fully correct answer')
                if S()['streak'] != s0 + 1: fail(f'[{tag}] {where}: streak did not go up by 1 for a correct build')
                if not next_enabled():
                    fail(f'[{tag}] {where}: Next disabled after a correct build'); page.evaluate('window.__lab.skip()'); page.wait_for_timeout(30); continue
                page.click('#check'); page.wait_for_timeout(20)
                if S()['streak'] != s0 + 1: fail(f'[{tag}] {where}: streak counted the same build twice')
            elif t == 'clause':
                s0 = S()['streak']
                page.click('#check'); page.wait_for_timeout(30)
                if next_enabled(): fail(f'[{tag}] {where}: the starting pieces already pass (the start must fail)')
                if page.query_selector('#model'): fail(f'[{tag}] {where}: model answer visible before a correct answer')
                if shots and st['id'] in shots:
                    page.screenshot(path=str(out / f'{tag}-{st["id"]}-checked.png'))
                for ci, c in enumerate(st['slots']):
                    for _ in range(len(c['opts'])):
                        if S()['builder'][st['id']]['modes'][ci] == c['want']: break
                        page.click(f'[data-slot="{ci}"]'); page.wait_for_timeout(10)
                    if S()['builder'][st['id']]['modes'][ci] != c['want']: fail(f'[{tag}] {where}: piece {ci+1} never reaches its wanted choice')
                page.click('#check'); page.wait_for_timeout(40)
                if not page.query_selector('#model'): fail(f'[{tag}] {where}: model hidden after a fully correct answer')
                if page.query_selector('#preview .dup, #preview .broken'): fail(f'[{tag}] {where}: a correct answer still shows red cells in its output')
                if S()['streak'] != s0 + 1: fail(f'[{tag}] {where}: streak did not go up by 1 for a correct answer')
                if not next_enabled():
                    fail(f'[{tag}] {where}: Next disabled after a correct answer'); page.evaluate('window.__lab.skip()'); page.wait_for_timeout(30); continue
                page.click('#check'); page.wait_for_timeout(20)
                if S()['streak'] != s0 + 1: fail(f'[{tag}] {where}: streak counted the same answer twice')
            elif t == 'grid':
                for ri, r in enumerate(st['rows']):
                    for ci in range(len(st['cases'])):
                        k = f'{ri}-{ci}'; a = r['ans'][ci]
                        if len(r['opts']) > 1:
                            wrong = (a + 1) % len(r['opts'])
                            page.click(f'[data-gcell="{k}"] [data-gpick="{wrong}"]'); page.wait_for_timeout(20)
                            if not page.query_selector(f'[data-gcell="{k}"] .sfb.bad'): fail(f'[{tag}] {where} cell {k}: wrong pick shows no feedback')
                            if next_enabled(): fail(f'[{tag}] {where}: Next enabled with a wrong cell')
                        page.click(f'[data-gcell="{k}"] [data-gpick="{a}"]'); page.wait_for_timeout(20)
                        if not page.query_selector(f'[data-gcell="{k}"] .gval'): fail(f'[{tag}] {where} cell {k}: right pick not shown as filled in')
                if not next_enabled(): fail(f'[{tag}] {where}: Next still disabled after every cell is right')
                if shots and st['id'] in shots: page.wait_for_timeout(300); page.screenshot(path=str(out / f'{tag}-{st["id"]}-filled.png'))
            elif t == 'sandbox':
                need = st.get('tries', 2)
                if next_enabled(): fail(f'[{tag}] {where}: Next enabled before any statement ran')
                ctrls = st.get('controls') or []
                acts = st.get('actions') or []
                if not acts: fail(f'[{tag}] {where}: sandbox has no statements to run')
                combos = list(itertools.product(*[range(len(c['opts'])) for c in ctrls])) or [()]
                if len(combos) > 24: warn(f'{where}: sandbox has {len(combos)} switch combinations; the gate tries the first 24 (keep switches few)')
                s0 = S()['streak']; runs = []
                for combo in combos[:24]:
                    page.click('#sbx-reset'); page.wait_for_timeout(10)
                    for ci, c in enumerate(ctrls):
                        page.click(f'[data-sbc="{c["id"]}"][data-sbv="{combo[ci]}"]'); page.wait_for_timeout(5)
                    setting = ', '.join(f"{c['label']} [{c['opts'][combo[ci]]}]" for ci, c in enumerate(ctrls)) or 'no switches'
                    runs.append(f"\n### {st['id']}: {setting}\n")
                    for ai, a_ in enumerate(acts):
                        page.click(f'[data-sba="{ai}"]'); page.wait_for_timeout(10)
                        entry = page.inner_text('#sbx-log .sbx-entry:first-child') if page.query_selector('#sbx-log .sbx-entry') else ''
                        if 'hit a problem' in entry: fail(f'[{tag}] {where}: statement {ai+1} crashed with switches [{setting}]: {entry[-120:]}')
                        if not entry.strip(): fail(f'[{tag}] {where}: statement {ai+1} produced no explanation')
                        runs.append('- ' + ' | '.join(x.strip() for x in entry.split('\n') if x.strip()) + '\n')
                    runs.append('  Tables after: ' + ' || '.join(re.sub(r'\s+', ' ', page.inner_text(f'#sbx-tables .tbox:nth-child({k+1})')) for k in range(len(page.query_selector_all('#sbx-tables .tbox')))) + '\n')
                    overflow(f'{where} sandbox'); leak(f'{where} sandbox')
                if S()['streak'] != s0: fail(f'[{tag}] {where}: the sandbox changed the streak; it is free play')
                if not next_enabled(): fail(f'[{tag}] {where}: Next still disabled after {need}+ statements')
                if tag == 'desktop-light': (out / 'sandbox-runs.md').open('a', encoding='utf-8').write(''.join(runs))
                if shots and st['id'] in shots:
                    page.click('#sbx-reset'); page.click('[data-sba="0"]'); page.wait_for_timeout(20)
                    if len(acts) > 1: page.click('[data-sba="1"]'); page.wait_for_timeout(300)
                    page.screenshot(path=str(out / f'{tag}-{st["id"]}-played.png'))
            elif t == 'ces':
                s0 = S()['streak']
                page.click('#check'); page.wait_for_timeout(30)
                if next_enabled(): fail(f'[{tag}] {where}: an empty answer passes')
                if page.query_selector('#model'): fail(f'[{tag}] {where}: model outline visible before a correct answer')
                gc = next((i for i, o in enumerate(st['claims']) if o['v'] != 'bad'), None)
                gs = next((i for i, o in enumerate(st['sowhat']) if o['v'] != 'bad'), None)
                if gc is None or gs is None: fail(f'[{tag}] {where}: no passing claim or so-what'); page.evaluate('window.__lab.skip()'); page.wait_for_timeout(30); continue
                page.click(f'[data-cclaim="{gc}"]'); page.wait_for_timeout(15)
                for ei, e in enumerate(st['evidence']):
                    if e['want']: page.click(f'[data-cev="{ei}"]'); page.wait_for_timeout(15)
                page.click(f'[data-cso="{gs}"]'); page.wait_for_timeout(15)
                stray = next((i for i, e in enumerate(st['evidence']) if not e['want']), None)
                if stray is not None:
                    page.click(f'[data-cev="{stray}"]'); page.click('#check'); page.wait_for_timeout(30)
                    if next_enabled(): fail(f'[{tag}] {where}: an answer with a stray fact passes')
                    if not page.query_selector('.check.bad'): fail(f'[{tag}] {where}: a stray fact gets no red checklist line')
                    if shots and st['id'] in shots: page.screenshot(path=str(out / f'{tag}-{st["id"]}-checked.png'))
                    page.click(f'[data-cev="{stray}"]'); page.wait_for_timeout(15)
                bad_claim = next((i for i, o in enumerate(st['claims']) if o['v'] == 'bad'), None)
                if bad_claim is not None:
                    page.click(f'[data-cclaim="{bad_claim}"]'); page.click('#check'); page.wait_for_timeout(30)
                    if next_enabled(): fail(f'[{tag}] {where}: a bad claim passes')
                    page.click(f'[data-cclaim="{gc}"]'); page.wait_for_timeout(15)
                page.click('#check'); page.wait_for_timeout(40)
                if not page.query_selector('#model'): fail(f'[{tag}] {where}: model outline hidden after a fully correct answer')
                if S()['streak'] != s0 + 1: fail(f'[{tag}] {where}: streak did not go up by 1 for a correct answer')
                if not next_enabled():
                    fail(f'[{tag}] {where}: Next disabled after a correct answer'); page.evaluate('window.__lab.skip()'); page.wait_for_timeout(30); continue
                page.click('#check'); page.wait_for_timeout(20)
                if S()['streak'] != s0 + 1: fail(f'[{tag}] {where}: streak counted the same answer twice')
            elif t == 'trace':
                s0 = S()['streak']; frames = st['frames']; right = 0
                if next_enabled() and len(frames) > 1: fail(f'[{tag}] {where}: Next enabled before stepping through')
                for fi, f in enumerate(frames):
                    w = f'{where} change {fi+1}'
                    q = f.get('ask')
                    if q:
                        nb = page.query_selector('#tnext')
                        if nb and nb.is_enabled(): fail(f'[{tag}] {w}: Next change is open before the prediction')
                        if page.query_selector('#trace .tr-say'): fail(f'[{tag}] {w}: the change is shown before the prediction')
                        pick = (q['a'] + 1) % len(q['o']) if fi % 2 == 0 else q['a']
                        page.click(f'[data-topt="{pick}"]'); page.wait_for_timeout(40)
                        v = page.get_attribute('#trace [data-verdict]', 'data-verdict')
                        if v != ('ok' if pick == q['a'] else 'bad'): fail(f'[{tag}] {w}: prediction verdict {v}, expected {"ok" if pick == q["a"] else "bad"}')
                        right += pick == q['a']
                        if shots and st['id'] in shots and not (out / f'{tag}-{st["id"]}-predict.png').exists(): page.wait_for_timeout(300); page.screenshot(path=str(out / f'{tag}-{st["id"]}-predict.png'))
                    if f.get('say') and not page.query_selector('#trace .tr-say'): fail(f'[{tag}] {w}: no sentence saying what changed')
                    overflow(w); leak(w); textcontrast(w)
                    if fi == 0: phone_checks(w)
                    if fi < len(frames) - 1:
                        if not page.query_selector('#tnext'): fail(f'[{tag}] {w}: no Next change button'); break
                        page.click('#tnext'); page.wait_for_timeout(30)
                        if S()['builder'][st['id']]['k'] != fi + 1: fail(f'[{tag}] {w}: Next change did not move on one change')
                if S()['streak'] != s0 + right: fail(f'[{tag}] {where}: streak {S()["streak"]}, expected {s0 + right} (right predictions add one; wrong ones never reset it)')
                if not next_enabled(): fail(f'[{tag}] {where}: Next still disabled at the end of the step-through')
                if len(frames) > 1:
                    page.click('#tprev'); page.wait_for_timeout(20); page.click('#tnext'); page.wait_for_timeout(20)
                    if not next_enabled(): fail(f'[{tag}] {where}: stepping back and forward again lost the answers')
            elif t == 'write':
                s0 = S()['streak']
                if next_enabled(): fail(f'[{tag}] {where}: Next enabled before the model is shown')
                if page.query_selector('#model'): fail(f'[{tag}] {where}: model answer visible before the student writes')
                if not page.query_selector('#wtext'): fail(f'[{tag}] {where}: no box to type an answer into')
                else: page.fill('#wtext', 'my answer for the gate')
                page.click('#wreveal'); page.wait_for_timeout(40)
                if not page.query_selector('#model'): fail(f'[{tag}] {where}: the model answer does not show after the reveal')
                if 'my answer for the gate' not in page.inner_text('#work'): fail(f'[{tag}] {where}: the typed answer is not shown beside the model')
                if not next_enabled(): fail(f'[{tag}] {where}: Next disabled after the reveal')
                n_r = len(st['rubric'])
                for ri in range(n_r): page.click(f'[data-wtick="{ri}"]'); page.wait_for_timeout(10)
                sc = page.inner_text('#wr-score') if page.query_selector('#wr-score') else ''
                if sc.strip() != f'{n_r} of {n_r}': fail(f'[{tag}] {where}: score shows {sc!r} after ticking every line')
                if S()['streak'] != s0 + 1: fail(f'[{tag}] {where}: ticking every line did not add one to the streak')
                page.click('[data-wtick="0"]'); page.click('[data-wtick="0"]'); page.wait_for_timeout(20)
                if S()['streak'] != s0 + 1: fail(f'[{tag}] {where}: streak counted the same answer twice')
                if page.query_selector('[data-whabit="0"]'):
                    page.click('[data-whabit="0"]'); page.wait_for_timeout(15)
                    if not page.query_selector('[data-whabit="0"].on'): fail(f'[{tag}] {where}: a habit line does not tick')
                overflow(where); leak(where); textcontrast(where + ' model')
                if shots and st['id'] in shots: page.wait_for_timeout(300); page.screenshot(path=str(out / f'{tag}-{st["id"]}-graded.png'))
            elif t == 'info':
                if not next_enabled(): fail(f'[{tag}] {where}: info step gated')
            else:
                fail(f'[{tag}] {where}: gate.py has no walker for step type {t!r}; add a branch that tries a wrong answer, then the right one')
                page.evaluate('window.__lab.skip()'); page.wait_for_timeout(30); continue
            click_next()
        # cleared card
        if S()['view'] != 'cleared': fail(f'[{tag}] L{li+1}: no cleared card after last step')
        elif lv['rule'] not in page.inner_text('#work'): fail(f'[{tag}] L{li+1}: cleared card missing the rule')
        if lv['rule'] not in S()['rules']: fail(f'[{tag}] L{li+1}: rule not saved to Rules so far')
        # celebration: a first-time clear must celebrate, and the overlay must never take clicks
        if page.evaluate('!!(window.__lab.fxOK&&window.__lab.fxOK())'):
            page.wait_for_timeout(120)
            cv = page.query_selector('canvas.fx')
            if not cv: fail(f'[{tag}] L{li+1}: no celebration on a first-time level clear')
            elif page.evaluate("getComputedStyle(document.querySelector('canvas.fx')).pointerEvents") != 'none': fail(f'[{tag}] celebration overlay takes clicks')
        if shots and li == 0: page.wait_for_timeout(500); page.screenshot(path=str(out / f'{tag}-cleared.png'))

    # quiz
    qi = next(i for i, l in enumerate(lab['levels']) if l.get('type') == 'quiz')
    page.evaluate(f'window.__lab.go({qi})'); page.wait_for_timeout(40)
    if lab['levels'][qi].get('learn'): learn_view('quiz', False)
    qs = lab['levels'][qi]['questions']
    expect_streak = S()['streak']; expect_pile = set()
    for k, q in enumerate(qs):
        where = f"quiz {q['id']}"
        overflow(where); leak(where); overlap(where); clipped(where); textcontrast(where)
        if next_enabled(): fail(f'[{tag}] {where}: Next enabled before answering')
        mode = k % 3  # 0 wrong+sure, 1 right+guess, 2 right+sure
        pick = q['a'] if mode else (q['a'] + 1) % len(q['o'])
        page.click(f'[data-qopt="{pick}"]'); page.wait_for_timeout(30)
        if page.query_selector('[data-verdict]'): fail(f'[{tag}] {where}: result shown before the confidence tap')
        page.click('#conf-guess' if mode == 1 else '#conf-sure'); page.wait_for_timeout(40)
        v = page.get_attribute('[data-verdict]', 'data-verdict')
        if v != ('bad' if mode == 0 else 'ok'): fail(f'[{tag}] {where}: verdict {v} for mode {mode}')
        if mode == 0: expect_streak = 0; expect_pile.add(q['id'])
        else:
            expect_streak += 1
            if mode == 1: expect_pile.add(q['id'])
        if S()['streak'] != expect_streak: fail(f'[{tag}] {where}: streak {S()["streak"]}, expected {expect_streak}')
        if shots and k == 8: page.wait_for_timeout(400); page.screenshot(path=str(out / f'{tag}-quiz.png'))
        click_next()
    pile = set(S()['missed']) | set(S()['guessed'])
    if pile != expect_pile: fail(f'[{tag}] review pile {sorted(pile)} != expected {sorted(expect_pile)}')
    if not page.query_selector('#redo'): fail(f'[{tag}] no redo button with a non-empty pile')
    else:
        page.click('#redo'); page.wait_for_timeout(40)
        if len(S()['quiz']['order']) != len(expect_pile): fail(f'[{tag}] review round has wrong length')
    # celebrations clean up after themselves
    page.wait_for_timeout(2800)
    left = page.evaluate("document.querySelectorAll('canvas.fx').length")
    if left: fail(f'[{tag}] {left} celebration canvases left on the page')
    # drawers
    if not page.is_visible('[data-drawer="rules"]'):
        if page.query_selector('#kiv-toggle'): page.click('#kiv-toggle'); page.wait_for_timeout(30)
        if not page.is_visible('[data-drawer="rules"]'): fail(f'[{tag}] Rules so far is unreachable')
    page.click('[data-drawer="rules"]'); page.wait_for_timeout(30)
    n_rules = len(page.query_selector_all('.drawer li'))
    if n_rules != len(lab['levels']) - 1: fail(f'[{tag}] Rules so far shows {n_rules} rules')
    page.keyboard.press('Escape')
    n_sheet = sum(len((l.get('read') or {}).get('sheet') or l.get('sheet') or []) for l in lab['levels'])
    if n_sheet:
        b = page.query_selector('[data-drawer="sheet"]')
        if not b or not b.is_visible(): fail(f'[{tag}] the cheat sheet lines are unreachable')
        else:
            b.click(); page.wait_for_timeout(30)
            got = len(page.query_selector_all('.drawer .sheet li'))
            if got != n_sheet: fail(f'[{tag}] the cheat sheet drawer shows {got} of {n_sheet} lines')
            overflow('sheet drawer'); textcontrast('sheet drawer')
            if shots is not None: page.wait_for_timeout(200); page.screenshot(path=str(out / f'{tag}-sheet.png'))
            page.keyboard.press('Escape')
    # resume
    page.reload(); page.wait_for_timeout(100)
    if not page.query_selector('#resume'): fail(f'[{tag}] no "picked up where you left off" after reload')
    for e in errs: fail(f'[{tag}] {e}')
    return lab

def contrast(page):
    pairs = [('--ink','--paper'),('--ink','--surface'),('--muted','--surface'),('--muted','--paper'),('--panel-ink','--panel'),('--panel-muted','--panel'),
             ('--accent-ink','--accent'),('--badge-ink','--ok'),('--badge-ink','--bad'),('--badge-ink','--meh'),('--ok-ink','--ok-bg'),('--bad-ink','--bad-bg'),
             ('--meh-ink','--meh-bg'),('--hint-ink','--hint-bg'),('--amber-ink','--amber'),('--cleared-ink','--cleared'),('--bad-ink','--hatch2'),('--ink','--tint2'),('--panel','--paper')]
    res = page.evaluate('''(pairs)=>{const cs=getComputedStyle(document.documentElement);
      const rgb=v=>{const c=document.createElement('canvas').getContext('2d');c.fillStyle='#000';c.fillStyle=v.trim();const h=c.fillStyle;if(h.startsWith('#')){return [1,3,5].map(i=>parseInt(h.slice(i,i+2),16))}const m=h.match(/[\\d.]+/g).map(Number);return m.slice(0,3)};
      const L=a=>{const s=a.map(x=>{x/=255;return x<=.03928?x/12.92:Math.pow((x+.055)/1.055,2.4)});return .2126*s[0]+.7152*s[1]+.0722*s[2]};
      return pairs.map(([f,b])=>{const a=L(rgb(cs.getPropertyValue(f))),c=L(rgb(cs.getPropertyValue(b)));return [f,b,(Math.max(a,c)+.05)/(Math.min(a,c)+.05)]})}''', pairs)
    return res

CONFIGS = {'desktop-light': (1280, 900, 'light'), 'desktop-dark': (1280, 900, 'dark'),
           'phone-light': (390, 844, 'light'), 'phone-dark': (390, 844, 'dark')}

def shot_plan(labdata):
    # screenshot the first step that has a wrong option (at that option) and the first of each builder type
    shots = {}
    steps = [s for l in labdata['levels'] for s in l.get('steps', [])]
    ch = next((s for s in steps if s['type'] == 'choice' and any(o['verdict'] == 'bad' for o in s['options']) and any('result' in o for o in s['options'])), None) or next((s for s in steps if s['type'] == 'choice'), None)
    if ch: shots[ch['id']] = next(i for i, o in enumerate(ch['options']) if o['verdict'] == 'bad') if any(o['verdict'] == 'bad' for o in ch['options']) else 0
    for ty in ('builder', 'clause', 'grid', 'ces', 'sandbox', 'trace', 'write'):
        x = next((s for s in steps if s['type'] == ty), None)
        if x: shots[x['id']] = 0
    return shots

def browser_job(job, wrapped_path, out_dir, labdata):
    """One browser run in its own process: a screen setup from CONFIGS, or 'extras'."""
    global out, wrapped
    out, wrapped = pathlib.Path(out_dir), pathlib.Path(wrapped_path)
    FAIL.clear(); WARN.clear()
    try:
        with sync_playwright() as p:
            br = p.chromium.launch()
            if job in CONFIGS:
                w, h, scheme = CONFIGS[job]
                tag = job
                ctx = br.new_context(viewport={'width': w, 'height': h}, color_scheme=scheme, device_scale_factor=1)
                pg = ctx.new_page()
                walk(pg, tag, shot_plan(labdata) if tag in ('desktop-light', 'phone-dark') else None)
                for f, b, r in contrast(pg):
                    if (f, b) == ('--panel', '--paper'):
                        if r < 1.25: fail(f'[{tag}] the Keep in view panel blends into the page (ratio {r:.2f}, want 1.25 or more)')
                        continue
                    if r < 4.5: (fail if r < 3 else warn)(f'[{tag}] contrast {f} on {b} = {r:.2f}')
                ctx.close()
            else:
                # reduced motion
                ctx = br.new_context(viewport={'width': 1280, 'height': 900}, reduced_motion='reduce')
                pg = ctx.new_page(); pg.goto(wrapped.as_uri()); pg.evaluate('localStorage.clear()'); pg.reload()
                rm = next(((li, si) for li, l in enumerate(labdata['levels']) for si, s in enumerate(l.get('steps', [])) if s['type'] == 'choice'), None)
                if rm:
                    pg.evaluate(f'window.__lab.go({rm[0]}); window.__lab.S.view="step"; window.__lab.S.st={rm[1]}; window.__lab.render()'); pg.wait_for_timeout(50)
                    pg.click('[data-opt="0"]'); pg.wait_for_timeout(50)
                else:
                    pg.evaluate('window.__lab.go(0)'); pg.wait_for_timeout(50)
                running = pg.evaluate('document.getAnimations().filter(a=>a.playState==="running").length')
                if running: fail(f'[reduced-motion] {running} animations still running')
                pg.evaluate('window.__lab.go(0); window.__lab.S.view="step"; window.__lab.S.st=window.LAB.levels[0].steps.length-1; window.__lab.render(); window.__lab.skip()'); pg.wait_for_timeout(60)
                sz = pg.evaluate("(()=>{const t=document.querySelector('.tile.cleared');return t?getComputedStyle(t).backgroundSize:null})()")
                if sz is None: fail('[reduced-motion] no cleared tile after clearing level 1')
                elif sz.startswith('0%'): fail('[reduced-motion] a just-cleared level tile stays empty (unreadable) without animation')
                pg.evaluate("window.__lab.fx('cannons'); window.__lab.fx('burst')"); pg.wait_for_timeout(50)
                if pg.evaluate("document.querySelectorAll('canvas.fx').length"): fail('[reduced-motion] celebrations still fire')
                ctx.close()
                # quick check: skipping a level, the "go to the lesson" link, and Start over
                ks = [i for i, l in enumerate(labdata['levels']) if l.get('type') != 'quiz' and l.get('check')]
                if ks:
                    ctx = br.new_context(viewport={'width': 1280, 'height': 900})
                    pg = ctx.new_page(); pg.goto(wrapped.as_uri()); pg.evaluate('localStorage.clear()'); pg.reload(); pg.wait_for_timeout(80)
                    li = ks[0]; lv = labdata['levels'][li]
                    pg.evaluate(f'window.__lab.go({li})'); pg.wait_for_timeout(40)
                    for q in lv['check']:
                        pg.click(f'[data-kopt="{q["a"]}"]'); pg.click('#conf-sure'); pg.wait_for_timeout(30); pg.click('#next'); pg.wait_for_timeout(30)
                    if pg.evaluate('window.__lab.S.checks[%d].result' % li) != 'pass': fail(f'[quick check] L{li+1}: right and sure on every question did not pass')
                    pg.click('#next'); pg.wait_for_timeout(60)
                    st = pg.evaluate('window.__lab.S')
                    if li < len(labdata['levels']) - 1 and st['lv'] != li + 1: fail(f'[quick check] L{li+1}: skipping did not move on to the next level (at L{st["lv"]+1})')
                    if li not in st['cleared']: fail(f'[quick check] L{li+1}: a skipped level is not marked cleared')
                    if lv['rule'] not in st['rules']: fail(f'[quick check] L{li+1}: a skipped level\'s rule is not in Rules so far')
                    if st['streak'] != 0: fail('[quick check] skipping a level changed the streak')
                    if not pg.query_selector(f'.tile.tested[data-go="{li}"]'): fail(f'[quick check] L{li+1}: the skipped level\'s tile is not marked')
                    pg.reload(); pg.wait_for_timeout(80)
                    st = pg.evaluate('window.__lab.S')
                    if not ((st.get('checks') or {}).get(str(li)) or {}).get('skipped') or li not in st['cleared']: fail('[quick check] a skipped level is forgotten after a reload')
                    pg.evaluate(f'window.__lab.go({li})'); pg.wait_for_timeout(40)
                    if pg.evaluate('window.__lab.S.view') == 'check': fail(f'[quick check] L{li+1}: going back to a skipped level shows the check again instead of the lesson')
                    if len(ks) > 1:
                        l2 = ks[1]; pg.evaluate(f'window.__lab.go({l2})'); pg.wait_for_timeout(40)
                        if not pg.query_selector('#skip-check'): fail(f'[quick check] L{l2+1}: no link to skip the check')
                        else:
                            pg.click('#skip-check'); pg.wait_for_timeout(40)
                            want = 'read' if labdata['levels'][l2].get('read') else 'learn' if labdata['levels'][l2].get('learn') else 'step'
                            if pg.evaluate('window.__lab.S.view') != want: fail(f'[quick check] L{l2+1}: skipping the check does not open the lesson')
                            if pg.evaluate('window.__lab.S.cleared').count(l2): fail(f'[quick check] L{l2+1}: skipping the check marked the level cleared')
                    pg.evaluate('window.__lab.go(%d)' % (len(labdata['levels']) - 1)); pg.wait_for_timeout(30)   # off level 1, so the reload offers Start over
                    pg.reload(); pg.wait_for_timeout(80)
                    if pg.query_selector('#startover'):
                        pg.click('#startover'); pg.wait_for_timeout(20); pg.click('#startover'); pg.wait_for_timeout(60)
                        st = pg.evaluate('window.__lab.S')
                        if any(v.get('result') or v.get('skipped') or v.get('ans') for v in (st.get('checks') or {}).values()): fail('[quick check] Start over does not reset the quick checks')
                        if labdata.get('plan'):
                            if st['view'] != 'plan': fail('[quick check] after Start over, the page does not open on the plan again')
                        elif ks[0] == 0 and st['view'] != 'check': fail('[quick check] after Start over, level 1 does not open on its quick check')
                    else: warn('[quick check] no Start over link after a reload, so its reset of the checks was not tested')
                    ctx.close()
                # the reading docked beside the questions on a wide screen
                rl = next((i for i, l in enumerate(labdata['levels']) if l.get('read') and l.get('steps')), None)
                if rl is not None:
                    ctx = br.new_context(viewport={'width': 1500, 'height': 900})
                    pg = ctx.new_page(); pg.goto(wrapped.as_uri()); pg.evaluate('localStorage.clear()'); pg.reload(); pg.wait_for_timeout(80)
                    pg.evaluate(f'window.__lab.go({rl}); window.__lab.S.view="step"; window.__lab.S.st=0; window.__lab.render()'); pg.wait_for_timeout(40)
                    if not pg.query_selector('#readbtn'): fail('[wide] no "Open the reading" button')
                    else:
                        pg.click('#readbtn'); pg.wait_for_timeout(60)
                        if not pg.query_selector('.app.docked') or not pg.is_visible('#reader .read'): fail('[wide] at 1500px the reading does not open beside the questions')
                        if pg.query_selector('.drawer'): fail('[wide] at 1500px the reading opens over the questions instead of beside them')
                        ww = pg.evaluate("document.getElementById('work').getBoundingClientRect().width")
                        if ww < 480: fail(f'[wide] with the reading open the questions get only {ww:.0f}px')
                        w = pg.evaluate('[document.documentElement.scrollWidth, document.documentElement.clientWidth]')
                        if w[0] > w[1] + 1: fail('[wide] horizontal scroll with the reading docked')
                        pg.screenshot(path=str(out / 'wide-docked.png'))
                        pg.reload(); pg.wait_for_timeout(80)
                        if not pg.query_selector('.app.docked'): fail('[wide] the open reading is not remembered after a reload')
                        pg.keyboard.press('r'); pg.wait_for_timeout(40)
                        if pg.query_selector('.app.docked'): fail('[wide] R does not close the docked reading')
                    ctx.close()
                # celebrations switched off
                ctx = br.new_context(viewport={'width': 1280, 'height': 900})
                pg = ctx.new_page(); pg.goto(wrapped.as_uri()); pg.evaluate('localStorage.clear()'); pg.reload()
                if pg.query_selector('#fx-toggle'):
                    pg.click('#fx-toggle'); pg.wait_for_timeout(1300)
                    pg.evaluate("window.__lab.fx('cannons')"); pg.wait_for_timeout(50)
                    if pg.evaluate("document.querySelectorAll('canvas.fx').length"): fail('[fx off] celebrations fire with Celebrations: Off')
                    pg.reload(); pg.wait_for_timeout(80)
                    if pg.evaluate('window.__lab.S.fx') is not False: fail('[fx off] the Celebrations setting is not remembered')
                else: warn('no Celebrations toggle found')
                ctx.close()

            br.close()
    except Exception as e:
        fail(f'[{job}] browser run crashed: {str(e).splitlines()[0][:200]}')
    return list(FAIL), list(WARN)

def lab_via_node(page_src):
    """Run the helpers and CONTENT block in Node and read LAB back as JSON (no browser needed)."""
    node = shutil.which('node')
    if not node or '<script>' not in page_src: return None
    js = page_src[page_src.index('<script>') + 8: page_src.index('/* ===================== END CONTENT')]
    js += '\n;if (typeof orderAnswers === "function") orderAnswers(LAB);'   # the order the student sees (engine 1.4.0+)
    js += '\n;process.stdout.write(JSON.stringify(Object.assign({}, LAB, {__src: (typeof SRC !== "undefined" ? SRC : {})})));'
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as f: f.write(js)
    try:
        r = subprocess.run([node, f.name], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
    finally:
        pathlib.Path(f.name).unlink(missing_ok=True)
    if r.returncode != 0: return None
    try: return json.loads(r.stdout)
    except ValueError: return None

def lab_via_browser():
    with sync_playwright() as p:
        br = p.chromium.launch(); pg = br.new_page(); pg.goto(wrapped.as_uri())
        lab = pg.evaluate('Object.assign({}, LAB, {__src: (typeof SRC !== "undefined" ? SRC : {})})'); br.close(); return lab

def engine_version(page_src):
    m = re.search(r"const ENGINE='([^']+)'", page_src)
    return m.group(1) if m else 'before 1.2.1 (no version stamp)'

def style_check(where, text):
    """Teaching text should read as full sentences, not notes: no arrow chains standing in for a sentence,
    and every sentence closed. Warnings, since a deliberate arrow in a formula can be fine."""
    t = strip(text or '').strip()
    if not t: return
    if re.search(r'(→|->|=>)', t): warn(f"{where}: arrow shorthand in teaching text (write the step as a sentence): {t[:60]}")
    if not re.search(r'[.!?)"\u201d\']$', t): warn(f"{where}: text doesn't end as a sentence: {t[-50:]}")

POSITIONAL = re.compile(r'\b(first|second|third|fourth|last|top|bottom|other two|last two|first two)\s+(two\s+)?(options?|answers?|choices?)\b|\b(options?|choices?)\s+[1-9]\b|\bthe options above\b', re.I)

def position_check(where, text):
    """The engine shuffles answer positions (1.4.0+), so text that points at an option by its position goes stale."""
    t = strip(text or '')
    if POSITIONAL.search(t): fail(f"{where}: refers to an option by its position, but positions are shuffled; name the option by its content instead: {t[:70]}")

STOP = set('about after again also another because before being between could does doing during each from have having here into itself just more most much must only other over same should since some such than that their them then there these they this those through under until very what when where which while will with would your yours the and for are but not you can its was were been has had our out any all who how why may'.split())

def giveaway_check(where, stem, options, right, LONG):
    """Options that point to one answer: the right one is far longer or more detailed than every wrong one, it alone
    carries a sub-line, or it repeats the question's own words that no wrong option uses. Warnings per item; the
    lab-level share of 'right answer is the longest' is checked in content_checks."""
    texts = [strip(t) for t in options]
    wrong = [t for i, t in enumerate(texts) if i not in right]
    if not right or not wrong or len(texts) < 2: return
    rl = max(len(texts[i]) for i in right); wl = max(len(t) for t in wrong)
    if len(texts) >= 3: LONG.append((rl > wl, min(len(texts[i]) for i in right) < min(len(t) for t in wrong)))
    if rl >= 1.5 * wl and rl - wl >= 20:
        warn(f"{where}: the right answer is much longer and more specific than every wrong one ({rl} vs {wl} characters), so a guess by length finds it; make the wrong options just as clear and specific (never make the right one vaguer)")
    words = lambda t: {w for w in re.findall(r"[a-z][a-z_]{4,}", t.lower()) if w not in STOP}
    echo = (words(stem) & set().union(*[words(texts[i]) for i in right])) - set().union(*[words(t) for t in wrong])
    if len(echo) >= 2:
        warn(f"{where}: the right answer repeats words from the question that no wrong option uses ({', '.join(sorted(echo)[:4])}); reword so matching words don't point to it")

def screen_text(h):
    """HTML as a student reads it: table rows on their own lines, cells split by ' | ', code kept as lines."""
    h = h or ''
    h = re.sub(r'</t[dh]>\s*<t[dh][^>]*>', ' | ', h)
    h = re.sub(r'</?(tr|div|p|li|br|h[1-6]|ul|ol|table|thead|tbody)\b[^>]*>', '\n', h)
    t = html.unescape(re.sub(r'</?[A-Za-z!][^>]*>', '', h))
    lines = [re.sub(r'[ \t]+', ' ', l).strip() for l in t.split('\n')]
    return '\n'.join(l for l in lines if l)

PANEL_REF = re.compile(r'\b(dark panel|side panel|keep in view|the panel|in the panel|left panel)\b', re.I)
SELF_SRC = re.compile(r'mine|my |general|unofficial|no official|no slides', re.I)

def content_checks(lab, page_src):
    key = ['# Answer key export\n', f"Course: {lab['course']} {lab['quiz']}. Audit every line against the source named in brackets.\n"]
    entity_names = set()
    LONG = []
    cold = ['# Cold read\n', 'Every graded screen and quiz question as the student reads it, in order. Read it top to bottom as the student: can each one be answered from its own screen, is every name and number defined there, and would it be on the quiz?\n']
    nself = [0, 0]
    for lv in lab['levels']:
        for h in [lv.get('panel', '')] + [s.get('panel', '') for s in lv.get('steps', [])] + [s.get('context', '') for s in lv.get('steps', [])] + [q.get('ctx', '') for q in lv.get('questions', [])]:
            entity_names |= {strip(x) for x in re.findall(r'<div class="ent-h">(.*?)</div>', h or '')}
            entity_names |= {strip(x) for x in re.findall(r'<span class="mono who">(.*?)</span>', h or '')}
    norm = lambda s: re.sub(r'\s+', '', s).lower()
    used = {s.get('src') for l in lab['levels'] for s in l.get('steps', [])} | {q.get('src') for l in lab['levels'] for q in l.get('questions', [])}
    labels = [lab.get('__src', {}).get(k, k) for k in used if k]
    if lab.get('notice'): key.insert(2, f"Notice shown on every screen: {lab['notice']}\n")
    elif labels and all(re.search(r'mine|my |general|unofficial|no official|no slides', str(x), re.I) for x in labels):
        warn("every source tag is Claude's own work; set LAB.notice so the page says what it wasn't checked against")
    quiz_q = {norm(strip(q.get('q', ''))) for l in lab['levels'] for q in l.get('questions', [])}
    no_check, seen_check, ids = [], set(), {}
    for l in lab['levels']:
        for x in l.get('steps', []) + l.get('questions', []) + (l.get('check') or []):
            if x.get('id'): ids[x['id']] = ids.get(x['id'], 0) + 1
    for k_, n_ in ids.items():
        if n_ > 1: fail(f'id {k_!r} is used {n_} times; every step, quiz and check question needs its own id (answer order and progress are keyed by it)')
    for li, lv in enumerate(lab['levels']):
        key.append(f"\n## Level {li+1}: {lv['title']}\nRule: {lv.get('rule','')}\n")
        ck = lv.get('check')
        if lv.get('type') == 'quiz':
            if ck: fail(f'L{li+1}: the quiz level has a quick check; checks belong on teaching levels only')
        elif ck is None: no_check.append(li + 1)
        elif not isinstance(ck, list) or len(ck) > 3: fail(f'L{li+1}: check must be a list of 1 to 3 questions (or [] for none)')
        else:
            for q in ck:
                w = f"L{li+1} check {q.get('id','?')}"
                if not q.get('src'): fail(f'{w}: no source')
                if not (isinstance(q.get('a'), int) and 0 <= q['a'] < len(q.get('o') or [])): fail(f'{w}: answer index out of range')
                if len(q.get('o') or []) < 2: fail(f'{w}: needs at least two options')
                if len(strip(q.get('why', ''))) < 20: fail(f'{w}: explanation too thin')
                style_check(w, q.get('why', ''))
                position_check(w, q.get('q', '') + ' ' + q.get('why', ''))
                giveaway_check(w, q.get('q', ''), q.get('o') or [], [q.get('a')], LONG)
                if PANEL_REF.search(q.get('q', '')): fail(f"{w}: sends the student to the side panel; put what the question needs in its ctx")
                if re.search(r'\b(this diagram|this design|the diagram|this description|below)\b', q.get('q', ''), re.I) and not q.get('ctx'): fail(f'{w}: refers to something on screen but has no ctx')
                t = norm(strip(q.get('q', '')))
                if t in quiz_q: fail(f'{w}: repeats a final-quiz question word for word; a check needs its own question so the quiz still tests something new')
                if t in seen_check: fail(f'{w}: repeats another quick-check question')
                seen_check.add(t)
                nself[1] += 1; nself[0] += bool(SELF_SRC.search(str(lab.get('__src', {}).get(q.get('src'), ''))))
                cold.append(f"\n## L{li+1} quick check {q.get('id','')}\n" + (f"ON SCREEN:\n{screen_text(q['ctx'])}\n" if q.get('ctx') else '') + f"ASK: {q.get('q','')}\n" + ''.join(f"- {o}\n" for o in q.get('o') or []))
                key.append(f"\n### Quick check {q.get('id','')} [{q.get('src','')}]\n{q.get('q','')}\n" + ''.join(f"- {'**' if i == q.get('a') else ''}{o}{'**' if i == q.get('a') else ''}\n" for i, o in enumerate(q.get('o') or [])) + f"Why: {q.get('why','')}\n")
        if not lv.get('rule'): fail(f'L{li+1}: no rule for the cleared card')
        L = lv.get('learn')
        RD = lv.get('read')
        wc = lambda x: len(strip(x).split())
        if RD and lv.get('type') != 'quiz':
            # 2.0: the Read half, the explanation-first reference section for this topic
            if L: warn(f'L{li+1}: has both read and learn; the reading takes the Learn card\'s place, so drop learn (or fold its worked example into a section)')
            if not RD.get('title'): fail(f'L{li+1}: read has no title')
            if not RD.get('idea') or wc(RD['idea']) > 40: fail(f'L{li+1}: read needs an idea of one complete sentence, 40 words max')
            secs = RD.get('sections') or []
            if not 1 <= len(secs) <= 8: fail(f'L{li+1}: read has {len(secs)} sections (want 1 to 8; split a bigger topic into levels)')
            total = wc(RD.get('idea', '')) + wc(RD.get('short', ''))
            for k, x in enumerate(secs):
                w = f'L{li+1} read section {k+1}'
                if not x.get('h') or not strip(x.get('html', '')): fail(f'{w}: needs a heading (h) and a body (html)')
                n_w = wc(re.sub(r'<div class="codeish".*?</div>', ' ', x.get('html', ''), flags=re.S))
                total += n_w
                if n_w > 380: warn(f'{w}: {n_w} words; a section that long hides the point. Split it, or move detail into a folded short version')
                for para in re.findall(r'<p>(.*?)</p>', x.get('html', ''), flags=re.S): style_check(w, para)
                position_check(w, x.get('html', ''))
            if total > 1600: warn(f'L{li+1}: the reading is {total} words; scale it to what the topic is worth on the exam (set points, and give a short version)')
            if not re.search(r'class="(context dark|dia|tbox|rel|codeish|pin|legend)', ''.join(x.get('html', '') for x in secs)):
                warn(f'L{li+1}: the reading has no diagram, table or code; show the whole thing the questions are about at least once')
            if not RD.get('boxes'): warn(f'L{li+1}: the reading has no Rule / Trap / Why boxes')
            else:
                for k_ in ('rule', 'trap', 'why'):
                    if RD['boxes'].get(k_): style_check(f'L{li+1} read {k_}', RD['boxes'][k_])
            sheet = RD.get('sheet') or []
            if not sheet: warn(f'L{li+1}: the reading has no cheat sheet lines (read.sheet); every topic should end with what goes on the sheet')
            for x in sheet:
                if wc(x) > 25: warn(f'L{li+1}: cheat sheet line is {wc(x)} words (keep under 25): {x[:50]}')
            if RD.get('short') and not (lv.get('points') or RD.get('points')): warn(f'L{li+1}: has a short version but no points; say what the topic is worth so the student knows why it is short')
            key.append(f"Read: {strip(RD.get('idea',''))}\n" + ''.join(f"  {k+1}. {x.get('h','')}: {strip(x.get('html',''))[:400]}\n" for k, x in enumerate(secs)) + (f"  Rule: {RD['boxes'].get('rule','')} | Trap: {RD['boxes'].get('trap','')} | Why: {RD['boxes'].get('why','')}\n" if RD.get('boxes') else '') + ''.join(f"  Sheet: {x}\n" for x in sheet))
        elif not L: fail(f'L{li+1}: no reading (read) or Learn card (learn) before the questions')
        else:
            for k in (('idea',) if lv.get('type') == 'quiz' else ('idea', 'example')):
                if len(strip(L.get(k, ''))) < 15: fail(f'L{li+1}: Learn card has no {k}')
            if not L.get('go'): fail(f'L{li+1}: Learn card button has no label (go)')
            if wc(L.get('idea', '')) > 40: fail(f"L{li+1}: Learn idea is {wc(L['idea'])} words (40 words max; one complete sentence)")
            steps = L.get('steps') or []
            if not 1 <= len(steps) <= 3: fail(f'L{li+1}: Learn card has {len(steps)} worked-example steps (want 1 to 3)')
            for x in steps:
                if wc(x) > 30: fail(f'L{li+1}: worked-example step is {wc(x)} words (30 words max): {x[:50]}')
            explain = [] if L.get('explain') is None else ([L['explain']] if isinstance(L['explain'], str) else list(L['explain']))
            ewc = sum(wc(x) for x in explain)
            if lv.get('type') != 'quiz':
                if not explain: fail(f'L{li+1}: Learn card has no explain (a short plain-language paragraph that teaches the idea: what it is, why it works, how to use it)')
                elif ewc < 30: warn(f'L{li+1}: Learn explain is only {ewc} words; teach the idea, don\'t just restate it')
                elif ewc > 170: fail(f'L{li+1}: Learn explain is {ewc} words (170 max); cut repetition, not reasoning')
            if wc(L.get('idea', '')) + ewc + sum(wc(x) for x in steps) > 260: fail(f'L{li+1}: Learn card reads over 260 words')
            for x in [L.get('idea', '')] + explain + steps: style_check(f'L{li+1} Learn', x)
            prose_outside = strip(re.sub(r'<table\b.*?</table>', ' ', re.sub(r'<div class="(context dark|codeish)".*?</div>', ' ', L.get('example', ''), flags=re.S), flags=re.S))
            if wc(prose_outside) > 45: warn(f'L{li+1}: worked example has {wc(prose_outside)} words of prose around the visual')
            if lv.get('type') != 'quiz' and not re.search(r'class="(context dark|dia|tbox|rel|codeish|pin|grow|legend)', L.get('example', '')):
                fail(f'L{li+1}: worked example has no diagram, table or relation (it should use the same kind of visual as the questions)')
            key.append(f"Learn: {strip(L.get('idea',''))}\nWorked example: {strip(L.get('example',''))}\nSteps: {' | '.join(L.get('steps') or [])}\n")
        graded = [s for s in lv.get('steps', []) if s['type'] in GRADED]
        for s in lv.get('steps', []):
            if s['type'] not in KNOWN: fail(f"{s['id']}: step type {s['type']!r} is not known to gate.py (add it to GRADED, a walker branch and answer-key lines)")
        if graded and not graded[0].get('how'): fail(f"L{li+1}: first question ({graded[0]['id']}) has no how-to box")
        for k, s in enumerate(graded):
            h = s.get('how') or []
            if len(h) > 3: fail(f"{s['id']}: how-to row has {len(h)} chips (keep it to 3 or fewer)")
            for x in h:
                if len(strip(x).split()) > 10: fail(f"{s['id']}: how-to chip is {len(strip(x).split())} words (keep under 8): {x}")
            if len(strip(s.get('lead','')).split()) > 35: warn(f"{s['id']}: lead is {len(strip(s.get('lead','')).split())} words")
            same_before = [x for x in graded[:k] if x['type'] == s['type']]
            if len(same_before) >= 2 and len(h) > 1: warn(f"{s['id']}: full how-to box on the third {s['type']} task of the level; help should fade by now")
            if any(GENERIC_HINT.search(x) for x in h): fail(f"{s['id']}: generic how-to text")
        for st in lv.get('steps', []):
            if not st.get('src'): fail(f"{st['id']}: no source tag")
            ask = strip(st.get('title', '').replace('**', '')) + ' ' + strip(st.get('lead', ''))
            shown = norm(strip((st.get('panel') or lv.get('panel') or '') + (st['context'] if 'context' in st else lv.get('context', '') or '') + ''.join(o.get('label', '') + (o.get('result') or '') for o in st.get('options', []))))
            for e in entity_names:
                if re.search(r'\b' + re.escape(e) + r'\b', ask) and norm(e) not in shown:
                    warn(f"{st['id']}: mentions {e!r} but it isn't drawn in its panel or context")
            key.append(f"\n### {st['id']} ({st['type']}) [{st.get('src','')}]\n{strip(st.get('title','').replace('**',''))}. {strip(st.get('lead',''))}\n")
            if st['type'] in GRADED:
                nself[1] += 1; nself[0] += bool(SELF_SRC.search(str(lab.get('__src', {}).get(st.get('src'), ''))))
                panel_h = st.get('panel') or lv.get('panel') or ''
                body = [f"\n## L{li+1} {st['id']} ({st['type']})", f"TITLE: {strip(st.get('title','').replace('**',''))}", f"ASK: {strip(st.get('lead',''))}"]
                ctx_h = st['context'] if 'context' in st else (lv.get('context') or '')
                if ctx_h: body.append('ON SCREEN:\n' + screen_text(ctx_h))
                if panel_h: body.append('SIDE PANEL:\n' + screen_text(panel_h))
                if st['type'] == 'choice': body += [f"- {strip(o['label'])}" + (f" ({strip(o['sub'])})" if o.get('sub') else '') for o in st['options']]
                if st['type'] == 'sort': body += [f"- {it[0]}  [{' / '.join(st['buttons'])}]" for it in st['items']]
                if st['type'] == 'clause': body += [f"BUILD: {st.get('pre','')} " + ' '.join('[' + ' | '.join(c['opts']) + ']' for c in st['slots']) + f" {st.get('post','')}"]
                if st['type'] == 'builder': body += [f"BUILD: {st['rel']}(" + ', '.join(c['name'] for c in st['cols']) + ')']
                cold.append('\n'.join(body) + '\n')
            for fld in ('title', 'lead', 'hint'):
                if PANEL_REF.search(strip(st.get(fld, '') or '')): fail(f"{st['id']} {fld}: sends the student to the side panel for a fact; put what the question needs in its own context so it reads on one screen")
            if st['type'] in ('choice',):
                if not st.get('hint'): fail(f"{st['id']}: no hint")
                elif GENERIC_HINT.search(st['hint']): fail(f"{st['id']}: generic hint: {st['hint']}")
                if not any(o['verdict'] == 'ok' for o in st['options']) and not any(o['verdict'] == 'meh' for o in st['options']): fail(f"{st['id']}: no passing option")
                rights = [i for i, o in enumerate(st['options']) if o['verdict'] == 'ok']
                giveaway_check(st['id'], st.get('title', '').replace('**', '') + ' ' + st.get('lead', ''), [o.get('label', '') + ' ' + (o.get('sub') or '') for o in st['options']], rights, LONG)
                bads = [o for o in st['options'] if o['verdict'] == 'bad']
                if bads and rights and all((st['options'][i].get('sub') or '').strip() for i in rights) and not any((o.get('sub') or '').strip() for o in bads):
                    warn(f"{st['id']}: only the right option has a sub-line, which marks it as the answer; give every option one or none")
                for i, o in enumerate(st['options']):
                    if len(strip(o.get('why', ''))) < 25: fail(f"{st['id']} option {i+1}: explanation too thin")
                    elif len(strip(o.get('why', '')).split()) < 12: warn(f"{st['id']} option {i+1}: explanation is under 12 words; say what decides it and why, in full sentences")
                    style_check(st['id'], o.get('why', ''))
                    key.append(f"- {i+1}. {strip(o['label'])} -> **{o['verdict']}**: {strip(o['why'])}\n")
            style_check(st['id'], st.get('lead', ''))
            for fld in ('lead', 'hint', 'context', 'title'): position_check(f"{st['id']} {fld}", st.get(fld, ''))
            for o in st.get('options', []): position_check(f"{st['id']} option", o.get('why', ''))
            if st['type'] == 'sort':
                for it in st['items']:
                    style_check(st['id'], it[2])
                    key.append(f"- {it[0]} -> **{st['buttons'][it[1]]}**: {it[2]}\n")
            if st['type'] == 'clause':
                key.append(f"- answer: {st.get('pre','')} " + ' '.join(c['opts'][c['want']] for c in st['slots']) + f" {st.get('post','')}\n- model: {st['model']}\n")
                for c in st['slots']:
                    key.append(f"  - {c['label']}: want '{c['opts'][c['want']]}' (starts at '{c['opts'][c.get('start',0)]}'); wrong-choice text: {c['bad']}\n")
            if st['type'] == 'grid':
                for r in st['rows']:
                    key.append(f"- {r['label']}: " + '; '.join(f"{c} -> **{r['opts'][r['ans'][ci]]}** ({r['why'][ci]})" for ci, c in enumerate(st['cases'])) + '\n')
            if st['type'] == 'ces':
                key.append(f"Prompt: {st.get('prompt','')}\n")
                for o in st['claims']: key.append(f"- claim -> **{o['v']}**: {o['t']} ({o['why']})\n")
                for e in st['evidence']: key.append(f"- evidence -> **{'use' if e['want'] else 'leave out'}**: {e['t']} ({e['why']})\n")
                for o in st['sowhat']: key.append(f"- so what -> **{o['v']}**: {o['t']} ({o['why']})\n")
                key.append(f"- model: {strip(st['model'])}\n")
                for x in st['claims'] + st['sowhat'] + st['evidence']:
                    if len(strip(x.get('why', ''))) < 12: fail(f"{st['id']}: explanation too thin: {x.get('t','')[:40]}")
            if st['type'] == 'trace':
                fr = st.get('frames') or []
                if len(fr) < 2: fail(f"{st['id']}: a step-through needs at least 2 changes")
                if not any(f.get('ask') for f in fr): warn(f"{st['id']}: a step-through with no prediction; ask one at the moment that decides the answer")
                for k, f in enumerate(fr):
                    w = f"{st['id']} change {k+1}"
                    if not strip(f.get('show', '')): fail(f'{w}: no show (the whole state after this change)')
                    if not f.get('say'): fail(f'{w}: no say (a sentence saying what changed and why)')
                    else: style_check(w, f['say'])
                    key.append(f"- change {k+1}: {f.get('say','')}\n")
                    q = f.get('ask')
                    if q:
                        if not (isinstance(q.get('a'), int) and 0 <= q['a'] < len(q.get('o') or [])): fail(f'{w}: prediction answer index out of range')
                        if len(strip(q.get('why', '')).split()) < 10: fail(f'{w}: prediction explanation too thin; say why that is what happens')
                        else: style_check(w, q['why'])
                        giveaway_check(w, q.get('q', ''), q.get('o') or [], [q.get('a')], LONG)
                        position_check(w, q.get('q', '') + ' ' + q.get('why', ''))
                        key.append(f"  - predict: {q.get('q','')} " + ' / '.join(('**' + o + '**') if i == q.get('a') else o for i, o in enumerate(q.get('o') or [])) + f" ({q.get('why','')})\n")
                        cold.append(f"\n## L{li+1} {st['id']} change {k+1} (prediction)\nON SCREEN:\n{screen_text(fr[k-1]['show'] if k else st.get('start',''))}\nASK: {q.get('q','')}\n" + ''.join(f"- {o}\n" for o in q.get('o') or []))
            if st['type'] == 'write':
                rb = st.get('rubric') or []
                if not st.get('model'): fail(f"{st['id']}: no model answer")
                if not 2 <= len(rb) <= 10: fail(f"{st['id']}: rubric has {len(rb)} lines (want 2 to 10: one per thing a full answer needs)")
                for x in rb: style_check(f"{st['id']} rubric", x)
                key.append(f"- model:\n```\n{st.get('model','')}\n```\n" + ''.join(f"- rubric: {x}\n" for x in rb))
            if st['type'] == 'sandbox':
                key.append('- playground (free play, not graded). Switches: ' + ('; '.join(f"{c['label']}: {' / '.join(c['opts'])}" for c in st.get('controls') or []) or 'none') + '\n- statements: ' + ' | '.join(a_.get('label', '') for a_ in st.get('actions') or []) + '\n- every switch setting and statement, run in order, is in sandbox-runs.md: audit it against the real system\n')
                tables = ' '.join(f"{k}({', '.join(v['cols'])})" for k, v in (st.get('start') or {}).items())
                cold.append(f"\n## L{li+1} {st['id']} (playground)\nTITLE: {strip(st.get('title','').replace('**',''))}\nASK: {strip(st.get('lead',''))}\n" + (f"GOAL: {st['goal']}\n" if st.get('goal') else '') + f"TABLES: {tables}\n" + ''.join(f"SWITCH {c['label']}: {' | '.join(c['opts'])}\n" for c in st.get('controls') or []) + ''.join(f"RUN: {a_.get('label','')}\n" for a_ in st.get('actions') or []))
            if st['type'] == 'builder':
                tags = ['plain', 'PK', 'FK', 'PK + FK', 'left out']
                key.append('- target: ' + ', '.join(f"{c['name']}={tags[c['want']]}" for c in st['cols']) + f"\n- model: {strip(st['model'])}\n")
        for q in lv.get('questions', []):
            if not q.get('src'): fail(f"{q['id']}: no source")
            if len(strip(q.get('why', ''))) < 20: fail(f"{q['id']}: explanation too thin")
            style_check(q['id'], q.get('why', ''))
            position_check(q['id'], q.get('q', '') + ' ' + q.get('why', ''))
            giveaway_check(q['id'], q.get('q', ''), q['o'], [q['a']], LONG)
            nself[1] += 1; nself[0] += bool(SELF_SRC.search(str(lab.get('__src', {}).get(q.get('src'), ''))))
            if PANEL_REF.search(q.get('q', '')): fail(f"{q['id']}: sends the student to the side panel; put what the question needs in its ctx")
            cold.append(f"\n## Quiz {q['id']}\n" + (f"ON SCREEN:\n{screen_text(q['ctx'])}\n" if q.get('ctx') else '') + f"ASK: {q['q']}\n" + ''.join(f"- {o}\n" for o in q['o']))
            mentions = [e for e in entity_names if re.search(r'\b' + re.escape(e) + r'\b', q['q'])]
            if mentions and not q.get('ctx') and not re.search(r'\bthis\b', q['q'], re.I) is None:
                pass
            if re.search(r'\b(this diagram|this design|the diagram)\b', q['q'], re.I) and not q.get('ctx'):
                fail(f"{q['id']}: refers to a diagram but has no ctx")
            key.append(f"\n### {q['id']} [{q.get('src','')}] (level {q['lv']+1})\n{q['q']}\n" + ''.join(f"- {'**' if i == q['a'] else ''}{o}{'**' if i == q['a'] else ''}\n" for i, o in enumerate(q['o'])) + f"Why: {q['why']}\n")
    if lab.get('plan') and not (lab['plan'].get('items') or []): fail('LAB.plan has no items')
    for h_ in lab.get('habits') or []: style_check('LAB.habits', h_)
    n_sbx = sum(1 for l in lab['levels'] for s_ in l.get('steps', []) if s_['type'] == 'sandbox')
    if n_sbx and any(l.get('read') for l in lab['levels']): warn(f'{n_sbx} free-play sandbox step(s) in a 2.0 lab; a guided step-through (trace) teaches the same mechanism without asking the student to invent the experiment')
    if no_check:
        warn(f"level{'s' if len(no_check) > 1 else ''} {', '.join(map(str, no_check))} {'have' if len(no_check) > 1 else 'has'} no quick check: add 1 to 3 check questions so a student who already knows it can skip ahead, or set check:[] on a level that only practices the quiz format")
    if len(LONG) >= 8:
        for k, word in ((0, 'longest'), (1, 'shortest')):
            hits = sum(x[k] for x in LONG); share = hits / len(LONG)
            msg = f"the right answer is the {word} option in {hits} of {len(LONG)} questions with 3 or more options ({share:.0%}); students learn to pick the {word}. Even out option lengths until it is near chance (about 1 in 3)"
            if share > 0.5: fail(msg)
            elif share > 0.4: warn(msg)
    if nself[1] >= 6 and nself[0] / nself[1] > 0.3:
        warn(f"{nself[0]} of {nself[1]} questions are tagged as your own rather than the course's; questions that don't trace to the slides, homework or exercises tend to test trivia. Cut them or tie each to a course item")
    if out is not None: (out / 'cold-read.md').write_text(''.join(cold), encoding='utf-8')
    if '—' in page_src: fail('em-dash in page')
    return key

def main():
    global out, wrapped
    try: sys.stdout.reconfigure(errors='replace')   # Windows consoles can't print every character
    except Exception: pass
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    flags = {a for a in sys.argv[1:] if a.startswith('--')}
    if not args: print(__doc__); sys.exit(2)
    src = pathlib.Path(args[0]).resolve()
    out = pathlib.Path(args[1] if len(args) > 1 else src.parent / 'gate').resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / 'sandbox-runs.md').unlink(missing_ok=True)
    page_src = src.read_text(encoding='utf-8')
    if page_src.lstrip()[:15].lower().startswith(('<!doctype', '<html')):
        fail('the page includes its own <!doctype>/<html> wrapper; keep only the template source, from <title> to the last </script> (publishing adds the wrapper)')
    wrapped = out / '_wrapped.html'
    wrapped.write_text(SKEL_HEAD + page_src + SKEL_TAIL, encoding='utf-8')
    mode = 'static' if '--static' in flags else 'quick' if '--quick' in flags else 'full'
    if mode != 'static' and not HAVE_PW:
        mode = 'static'
        warn('browser checks SKIPPED: Playwright is not installed (pip install playwright, then: playwright install chromium). Only content checks ran, so layout, gating and phone checks did not happen.')
    lab = lab_via_node(page_src)
    if lab is None and HAVE_PW:
        try: lab = lab_via_browser()
        except Exception as e: fail(f'the page did not load in the browser: {str(e).splitlines()[0][:200]}')
    if lab is None:
        if not FAIL: fail('could not read LAB: the content block failed to run (check it with node --check), or neither Node.js nor Playwright is available')
    else:
        key = content_checks(lab, page_src)
        (out / 'answer-key.md').write_text(''.join(key), encoding='utf-8')
        if mode != 'static':
            jobs = ['desktop-light'] if mode == 'quick' else list(CONFIGS) + ['extras']
            with ProcessPoolExecutor(max_workers=len(jobs), mp_context=multiprocessing.get_context('spawn')) as ex:
                futs = [ex.submit(browser_job, j, str(wrapped), str(out), lab) for j in jobs]
                for fu in futs:
                    fl, wl = fu.result(); FAIL.extend(fl); WARN.extend(wl)
    label = {'full': 'full (content + 4 screen setups + reduced motion + celebrations off)', 'quick': 'quick (content + desktop light only; run the full gate before publishing)', 'static': 'static (content checks only, no browser)'}[mode]
    rep = ['# Study Lab gate report\n', f'Page: {src.name}\n', f'Mode: {label}\n', f'Engine: {engine_version(page_src)}\n', f'\n**Hard failures: {len(FAIL)}**  ·  warnings: {len(WARN)}\n']
    rep += ['\n## Failures\n'] + [f'- {m}\n' for m in FAIL] if FAIL else ['\nNo hard failures.\n']
    rep += ['\n## Warnings\n'] + [f'- {m}\n' for m in WARN] if WARN else []
    (out / 'gate-report.md').write_text(''.join(rep), encoding='utf-8')
    print(''.join(rep))
    sys.exit(1 if FAIL else 0)

if __name__ == '__main__':
    main()
