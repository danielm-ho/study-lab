#!/usr/bin/env python3
"""Study Lab builder: put a lab's content into the page engine in one step.

Usage:
  python3 build.py content.js lab.html --title "Quiz 3 Modeling Lab"
      Build a new lab. content.js holds only your content block (the code that
      defines SRC and LAB, plus any helpers it needs). The template's BEGIN and
      END CONTENT marker lines are kept for you; if content.js includes them,
      they are dropped.

  python3 build.py --extract old_lab.html content.js
      Pull the content block out of an existing lab (a published page works
      too) and print its title and the engine version it was built on.

  python3 build.py --refresh old_lab.html lab.html
      Move an existing lab onto the current engine: extract its content, then
      build it into the current template with the same title. Make your fixes
      to lab.html (or extract, edit, build) and run the gate.

Options:
  --template PATH   engine to build into (default: ../assets/template.html
                    next to this script)
  --wrap            add a <!doctype html> wrapper, for environments that need a
                    full document (the template has none on purpose)

Exit code 1 on any problem, with a one-line reason.
"""
import re
import sys
from pathlib import Path

BEGIN = '/* ===================== BEGIN CONTENT'
END = '/* ===================== END CONTENT'
HERE = Path(__file__).resolve().parent
DEFAULT_TEMPLATE = HERE.parent / 'assets' / 'template.html'
WRAP_HEAD = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
             '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
             '</head><body>\n')
WRAP_TAIL = '\n</body></html>\n'


def fail(msg):
    print('build.py: ' + msg, file=sys.stderr)
    sys.exit(1)


def split_page(src, label):
    """Return (before, begin_line, content, end_and_after) for a page."""
    lines = src.splitlines(keepends=True)
    b = [i for i, l in enumerate(lines) if l.lstrip().startswith(BEGIN)]
    e = [i for i, l in enumerate(lines) if l.lstrip().startswith(END)]
    if len(b) != 1 or len(e) != 1:
        fail(f'{label}: expected one BEGIN CONTENT and one END CONTENT marker, '
             f'found {len(b)} and {len(e)}')
    b, e = b[0], e[0]
    if e <= b:
        fail(f'{label}: END CONTENT comes before BEGIN CONTENT')
    return (''.join(lines[:b]), lines[b], ''.join(lines[b + 1:e]),
            ''.join(lines[e:]))


def strip_markers(content):
    keep = [l for l in content.splitlines(keepends=True)
            if not l.lstrip().startswith((BEGIN, END))]
    out = ''.join(keep)
    return out if out.endswith('\n') else out + '\n'


def unwrap(src):
    """Drop a <!doctype ...><html><head>...</head><body> wrapper if present."""
    m = re.match(r'\s*<!doctype[^>]*>.*?<body[^>]*>', src, re.I | re.S)
    if m and '<title>' not in src[:m.end()]:
        src = src[m.end():]
        src = re.sub(r'</body>\s*</html>\s*$', '', src, flags=re.I)
    return src.lstrip('\n')


def title_of(src):
    m = re.search(r'<title>(.*?)</title>', src, re.S)
    return m.group(1).strip() if m else None


def engine_of(src):
    m = re.search(r"const ENGINE='([^']+)'", src)
    return m.group(1) if m else 'unknown (before 1.4.0)'


def set_title(page, title):
    if not 2 <= len(title.split()) <= 6:
        print(f'build.py: note: title "{title}" is outside the usual 2 to 4 words',
              file=sys.stderr)
    t = title.replace('&', '&amp;').replace('<', '&lt;')
    if re.search(r'<title>.*?</title>', page, re.S):
        return re.sub(r'<title>.*?</title>', f'<title>{t}</title>', page,
                      count=1, flags=re.S)
    return f'<title>{t}</title>\n' + page


def build(content, template_path, title, wrap):
    tpl = Path(template_path)
    if not tpl.exists():
        fail(f'template not found: {tpl}')
    before, begin_line, _, after = split_page(tpl.read_text(encoding='utf-8'),
                                              str(tpl))
    content = strip_markers(content)
    if 'const LAB' not in content and 'LAB =' not in content:
        fail('the content block never defines LAB')
    page = set_title(before + begin_line + content + after, title)
    if wrap:
        page = WRAP_HEAD + page + WRAP_TAIL
    return page


def main(argv):
    args = list(argv)
    template = DEFAULT_TEMPLATE
    wrap = False
    title = None
    if '--template' in args:
        i = args.index('--template')
        template = Path(args[i + 1])
        del args[i:i + 2]
    if '--wrap' in args:
        args.remove('--wrap')
        wrap = True
    if '--title' in args:
        i = args.index('--title')
        title = args[i + 1]
        del args[i:i + 2]

    if not args or args[0] in ('-h', '--help'):
        print(__doc__)
        return 0

    if args[0] in ('--extract', '--refresh'):
        if len(args) != 3:
            fail(f'{args[0]} takes two paths')
        mode, old, out = args
        src = unwrap(Path(old).read_text(encoding='utf-8'))
        _, _, content, _ = split_page(src, old)
        old_title = title_of(src) or 'Study Lab'
        print(f'Title: {old_title}\nBuilt on engine: {engine_of(src)}')
        if mode == '--extract':
            Path(out).write_text(content, encoding='utf-8')
            print(f'Content block written to {out}')
            return 0
        page = build(content, template, title or old_title, wrap)
        Path(out).write_text(page, encoding='utf-8')
        print(f'Moved onto engine {engine_of(page)}: {out}')
        return 0

    if len(args) != 2:
        fail('expected: content.js lab.html --title "..." (see --help)')
    if not title:
        fail('--title is required for a new lab (2 to 4 words, like "Quiz 3 Modeling Lab")')
    content_path, out = args
    page = build(Path(content_path).read_text(encoding='utf-8'), template,
                 title, wrap)
    Path(out).write_text(page, encoding='utf-8')
    print(f'Built {out} on engine {engine_of(page)}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
