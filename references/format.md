# Study Lab content format

The template (`assets/template.html`) has three parts inside its `<script>`:
1. **Shared helpers**, before `BEGIN CONTENT`. Every lab uses them; don't redeclare their names.
2. **Content**, between `BEGIN CONTENT` and `END CONTENT`. This is the only block a new lab replaces. The example starts with an ER diagram kit, then defines `SRC` and `LAB`.
3. **Engine**, after `END CONTENT`. It renders `LAB`. Leave it alone unless you add a step type.

Read the example content in full before writing; this file is the reference, the example is the quality bar.

## LAB

```js
const SRC = { lec1:'Week 3 lecture', ws:'Worksheet 5', wsm:'Worksheet 5 · no official answer, mine', mine:'my interpretation' };
const LAB = { course:'DB 101', quiz:'Quiz 3', name:'Model Lab', mark:'3', levels:[ /* levels */ ] };
```
`mark` is the 1 or 2 characters in the brand tile. Every `src` on a step or question is a key of `SRC`.

`plan` (2.0): `{ title?, note?, items:[{ t, min }] }`. The page opens on it once (and again after Start over); the rail's "The plan" button reopens it. Four to six items in study order, minutes matching the levels.

`habits` (2.0): the student's recurring mistakes, as plain sentences ("Copying the key from the many end, so one cell needs a list of values."). Every `write` step shows them as a second checklist ("tick each one you avoided"). Take them from their graded work or what the course flags; leave the list out when there is nothing on record.

`notice` (optional): one plain-text sentence shown on every screen under the heading "Not checked against your course materials." Set it whenever the answer key hasn't been audited against the course's own sources, for any reason, saying what it was built from and what to check it against ("Built from general PostgreSQL knowledge before the Oct 27 class; check it against those slides."). Remove it once the audit is done. The gate warns when every source tag is your own work and no notice is set.

## Level

```js
{ id, short, title, minutes, points, rule, check, read, panel, steps:[...] }
```
- `points` (2.0): what the topic is worth on the exam, as a short phrase ("About 12 of 50 points"). Shown on the reading and the level tile. Say when it's your estimate.
- `read` (2.0): the Read half. See "Readings" below. A level has `read` or `learn`, not both; the quiz level keeps `learn`.
- `short`: tile label; `minutes`: estimated time (the page shows it; add them up against the student's time).
- `rule`: the one line kept on the Level cleared card and in "Rules so far."
- `context` (optional): the question box shared by every step in the level that doesn't set its own `context` (a step's own, even `''`, wins). Use it when several questions use the same diagram or tables; it is shown in full on each of them.
- `panel`: HTML for the Keep in view panel (dark): reference only, such as a template or a notation key. Never put a fact a question depends on here; that goes in the question's `context`. A step's own `panel` overrides it.
- `check`: the quick check, 1 to 3 questions shown before the Learn card, in the quiz question shape without `lv`: `{ id, ctx?, q, o:[...], a, why, src }`. A student who gets every one right and taps Sure may skip the level: it is marked cleared, its rule goes into Rules so far, and its tile gets a striped mark. Anything else (a miss, a guess, or "New to this? Go to the lesson") opens the Learn card. The check runs once per level, never changes the streak or the review pile, and its options are shuffled like quiz options. See "Quick checks" below for what to ask. Set `check:[]` on a level with nothing to test out of (practice in the quiz's format); the gate warns about any teaching level with no `check` at all. The quiz level never has one.
- `learn` (1.x labs, and the quiz level): `{ title, go, idea, explain, example, steps }`
  - `title`: wrap the key phrase in `**`. `go`: the start button ("Try 6 lines").
  - `idea`: one complete plain-text sentence (40 words max).
  - `explain`: an array of 1 to 3 plain-text paragraphs (or one string), 60 to 170 words in all, shown under the idea. It teaches: what the idea is, why it works, and how to use it, with every term defined the first time. `**phrase**` makes a term bold. Required on every level except the quiz.
  - `example`: HTML built around a visual (`darkbox(dia(...))`, `tbl(...)`, `rel(...)` inside `<div class="codeish">`, two things side by side in `<div class="pair">`). Work through the course's own example where it has one (with before and after tables); the level's questions then use other rows or other course examples.
  - `steps`: 1 to 3 plain-text sentences (30 words max each), revealed one at a time, each a complete sentence. The idea, explain and steps together stay under 260 words.

The final quiz level adds `type:'quiz'`, `questions`, `checklist` (quiz-day reminders), and its own `panel` (default `QUIZRULES`; the example uses `QUIZRULES+BASICS`).

## Readings

```js
read:{ title, go, idea, short?, sections:[{ h, html }], boxes:{ rule, trap, why }, sheet:[lines] }
```
- `title` with a `**` highlight, and `go`, the start button ("Try 6 lines"), as for `learn`.
- `idea`: one complete plain-text sentence, 40 words max.
- `sections`: 1 to 8 numbered sections, each a heading `h` (plain text) and a body `html`. Explain what the idea is, why it works and how to use it, in plain full sentences, with every term defined where it first appears. Work through the course's own example, and show the whole code, query or set of tables at least once (`darkbox(...)`, `tbl(...)`, `rel(...)`, `whole(...)`). Keep each section under about 380 words; the gate warns above that, and above 1600 words for the whole reading.
- `boxes`: the Rule (what to do), Trap (the mistake students make) and Why (the reason the rule works), each one plain sentence.
- `sheet`: 2 to 5 lines for the student's own cheat sheet, each under 25 words. Start a line with `!!` to mark it as one not to leave off. Write them so they make sense cold, months later.
- `short` (optional): HTML, about three sentences, for a topic worth a point or two. It shows first, with the full reading folded below "The full version". Set `points` with it.

The reading opens when a student misses the quick check (or skips it), and during the questions an "Open the reading" button (or the R key) shows it again: beside the questions on screens 1400px and wider, over them on smaller ones. Closing it returns to the same question. A student who passes the quick check and chooses to practice goes straight to the questions.

Helpers for readings and questions:
- `whole(text, marks, cap?)`: the whole code or query, with the part in question marked. `marks` is a list of strings (the first match of each is marked) or `{lines:[3,4]}`. Pass `cap:false` to drop the caption. Use it in every question about a piece of something bigger.
- `rtw({rule, trap, why})`: the Rule / Trap / Why boxes, if you want them inside a section rather than at the end.

## Steps

Common fields: `{ id, type, src, title, lead, how?, panel?, context?, keepOrder? }`
- **Answer order is shuffled for you.** At load, the engine shuffles each `choice` step's `options`, each `grid` row's `opts` (remapping `ans`), each `ces` list, each quiz and quick-check question's `o` (remapping `a`), each `sort` step's `items` (the buttons keep their order), each `builder` step's `cols`, and each `clause` slot's `opts` (remapping `want` and `badBy`), seeded by the lab and the id. A clause slot then starts on a seeded choice, which may already be right, and at least one slot always starts wrong; `previews`, `preview(modes)` and `badBy` are still written against the options as you listed them, because the engine maps positions back. The order is the same on every reload and in the gate, but the right answer lands in a different position from step to step. So write options in a natural order, and never refer to one by position in a hint, lead or explanation (the gate fails that). `keepOrder:true` on a step or question keeps it as written; use it only when the order is the content (a low-to-high scale).
- `title`: wrap the key phrase in `**` (it gets the highlighter).
- `lead`: one or two complete sentences saying what to do, restating any context the task needs (35 words max).
- `how`: the how-to row, up to 3 chips of a few words each. Give the full row on the first question of each kind in a level, one chip (a nudge) on the second, none after. Chips name exactly what to look at.
- `context`: HTML shown right under the title and lead, above the answers. It holds everything the question uses: each table labeled with its moment ("Departments, before") and its starting values written out, the code, and the statement that runs. Since it sits under the lead, a lead that mentions it says "below".

**info**: `{ html }`. Reading only; Next is always open.

**choice**: `{ options:[{ label, sub, verdict:'ok'|'bad'|'meh', head?, why, result?, pulse?, note? }], hint }`
- `head` overrides the verdict heading (defaults: Works / Not quite / "Works, but not the expected answer"). The ER playground uses "Broken" for a fold that needs two values in a cell.
- At least one `ok` or `meh`; `meh` passes with a caveat. `why` is one to three full sentences: whether this answer works, the deciding fact, and why that fact decides it (the gate warns under 12 words).
- `result`: HTML the option builds (a table, the relations), shown under the verdict. This is how a playground shows a rule breaking.
- `pulse`: id of a multiplicity tag to pulse in the panel: the association verb lowercased with non-letters removed, plus `-l` or `-r` (`'Tended By'` → `tendedby-l`).
- `hint`: specific; never "reread" or "think again" (the gate rejects those).

**sort**: `{ buttons:['Entity','Attribute',...], items:[[text, rightIndex, why], ...] }`

**builder** (table columns): `{ rel, cols:[{ name, start, want, ok, bad, badBy? }], model, note }`
- Modes: 0 plain, 1 PK, 2 FK, 3 PK + FK, 4 left out. `badBy:{mode:'text'}` gives a message for one specific wrong mode.
- Include one distractor column (want 4). The starting modes must fail. Columns are shown in shuffled order, so the distractor isn't always last; `model` shows the relation in its proper order.

**clause** (fill-in-the-pieces code): `{ pre, slots:[{ label, opts:[...], start, want, ok, bad, badBy? }], post, model, note, boxTitle?, preview?|previews? }`
- Each slot cycles through `opts` when tapped. The answer reads `pre + chosen opts + post`.
- `preview: modes => HTML` (or `previews:{'0-1-2': HTML}` keyed by the modes joined with `-`) shows the real output of that combination after Check. Compute it for real; mark wrong cells with `{cls:'broken'}` in `tbl()`.
- The engine picks each slot's starting choice (see the shuffle note above); `start` is only the fallback wrong choice it uses when every slot would otherwise start right. Give every slot at least two believable options.

**grid** (compare cases): `{ cases:['1991','2003'], rowHead, rows:[{ label, opts:[...], ans:[index per case], why:[text per case] }] }`
Every cell must be right to continue; a wrong pick shows that cell's `why`.

**ces** (claim / evidence / so what): `{ prompt, claims:[{t, v, why}], evidence:[{t, want, why}], sowhat:[{t, v, why}], model, note? }`
`v` is `'ok'|'meh'|'bad'`. Include evidence that doesn't belong (`want:false`). `model` is an HTML outline of a full answer.

## Options that don't give the answer away

Shuffling hides where the answer sits; these rules hide which one it is. A student who hasn't learned the rule should find every option believable.
- **Each wrong option is a mistake students really make**, and its `why` names that mistake. If you can't say who would pick it, replace it.
- **Match length, detail and grammar.** The right answer is often the longest and most careful option; write the wrong ones just as clearly and specifically ("It returns NULL, since no RETURN ran"). Never make the right one vaguer to match; clarity outranks matching. Error messages and exact outputs go in the verdict, not the label.
- **Sub-lines on every option or on none.** A lone sub-line under the right answer marks it.
- **Don't echo the question.** If the lead says "the line keeps its own relation, Entries," the option "In Entries" is free. Move the deciding fact into the context or reword the option.
- **Keep absolutes balanced.** Words like always, never, only and nothing shouldn't appear only in wrong options.
- **Spread answer kinds.** If "an error" is right in most questions, students learn that. Mix outcomes.
- **Quiz `why` can be specific**: it shows after the pick, so the detail belongs there.

The gate warns per question when the right answer is much longer than every wrong one, is the only one with a sub-line, or repeats the question's words that no wrong option uses. It fails the page when the right answer is the longest, or the shortest, option in more than half the questions with three or more options (warning above 40 percent).

**trace** (the guided step-through, 2.0): `{ start?, frames:[{ show, say, ask? }] }`
- `frames`: the course's own script, one change per frame. `show` is HTML for the whole state after the change, with what changed marked (a tinted row, `class="new"` in a `.rels` list, a struck-through `class="gone"`, a `{cls:'new'}` table cell, or `whole(...)` with the running line marked). `say` is one or two plain sentences: what changed and why.
- `ask` (on the two or three frames that decide the answer): `{ q, o:[...], a, why }`. The frame first shows the state before the change (the previous frame's `show`, or `start` for the first frame) and asks; the change appears after the pick, with a verdict. A right prediction adds to the streak; a wrong one never resets it. Options are shuffled. `why` explains why that is what happens (10 words or more).
- Put what every frame needs (the diagram, the code) in the step's `context`; the gate checks the cold read of each prediction like any question.
- Run the real code or statements to confirm every frame.

**write** (write on paper, then self-grade, 2.0): `{ ask?, model, rubric:[...], note?, habits? }`
- The student writes on paper (or types in the optional box), then taps "Show the model and grade mine". `model` is plain text (indentation kept). `rubric` is 2 to 10 sentences, one per thing a full answer needs, phrased so the student can tick it or not ("Reviews has rid as its primary key, with member_id and tid as foreign keys."). `LAB.habits` shows under it unless `habits:false`.
- Ticking every rubric line adds one to the streak, once. Next opens after the reveal.
- Run the model for real (SQL on the course's database engine, code through a compiler or interpreter).

**sandbox** (free play, not graded; in 2.0 labs prefer `trace`): `{ start, controls?, code?, actions, goal?, tries? }`
- `start`: the course's own tables, `{ Departments:{ cols:['*dname','count'], rows:[['HR',0],['Sales',0]] }, ... }`. Column syntax as in `tbl`.
- `controls`: up to three switches, `{ id, label, opts:[...], start }`, each offering the right version and the wrong versions students write. The gate tries every combination, so keep the product of option counts at 24 or fewer.
- `code: ctl => text`: the code as the switches currently set it, shown above the statements. `ctl` holds each switch's chosen option text (`ctl.remWhere === 'old.dname'`).
- `actions`: the statements, as buttons. `{ label, run:(db, ctl) => ({ log:[sentences], changed?:{ Table:[row indexes] }, error? }) }`. `run` gets a copy of the tables (`db.Employees.rows`), changes it the way the real system would, and returns plain sentences saying what ran and why ("old.dname is HR, so the HR count goes from 2 to 1."). Return `error` (a sentence) to discard the copy, as the real system undoes a failed statement. Rows listed in `changed` are tinted.
- `goal`: a "Try this" line that names a sequence worth running. `tries`: statements before Next unlocks (default 2).
- Layout: on desktop the statements sit beside the tables and the log; on a phone the results sit above the statements and scroll into view after each run.
- The gate runs every switch combination through every statement in order, fails on any crash or silent run, and writes each run's explanation and final tables to `sandbox-runs.md`. Reproduce those runs on the real system and compare.

```js
{ type:'sandbox', id:'du-play', src:'sl', title:'Playground: the **headcount** triggers', lead:'Run the statements one at a time...',
  start:{ Departments:{cols:['*dname','count'], rows:[['HR',0],['Sales',0]]}, Employees:{cols:['*ename','dname'], rows:[]} },
  controls:[{ id:'remWhere', label:'fn_remove_employee: WHERE dname =', opts:['old.dname','new.dname'], start:0 }],
  code: ctl => `UPDATE Departments SET count = count - 1 WHERE dname = ${ctl.remWhere};`,
  actions:[{ label:"DELETE FROM Employees WHERE ename = 'Pat';", run:(db, ctl) => { /* change db, return { log:[...] } */ } }] }
```

## Writing to teach

The page's first job is to teach, so every text field a student reads is written for understanding:
- Complete sentences. No fragments ("Same eggs, other attribute."), no arrow chains in prose ("disfluent → difficulty → System 2"; write "a hard font feels difficult, which pushes people toward careful thinking"). Arrows are fine inside a diagram or a formula.
- Say why, not just what. A verdict that names the right answer without the reason forces the student to reconstruct it.
- Define terms on the screen that uses them, in the panel or the context, not only in an earlier level.
- Short is good when nothing is lost. Cut repetition and filler; never cut the step that connects the fact to the answer.
- The gate warns on arrows in teaching text, text that doesn't end as a sentence, and verdicts under 12 words. Treat every such warning as a rewrite.

## Quick checks

The check decides whether a student who already knows a level can skip it, so it has to be hard to pass by luck and fair to someone who really knows it.
- **Test the level's rule, not a detail.** Ask what someone who understood the Learn card's idea would get right and someone who didn't would miss. If the level has two ideas, one question each.
- **Wrong options are the level's real traps.** Use the mistakes the student made in their homework when there are any; otherwise the ones the course itself flags (in-class exercises, "common mistakes" slides, what the instructor stressed). Three or four options where you can, so a guess rarely passes.
- **New wording, same course material.** Use the course's own examples (other rows, the other line of the same diagram), but never repeat a final-quiz question word for word (the gate fails that) or copy a practice step's question, so the rest of the lab still tests something new.
- **Self-contained, like every question.** `ctx` holds the diagram, table or code the question uses. The check comes before the Learn card, so don't rely on terms only the Learn card defines; say what a term means in the question if it needs it.
- **Short.** One or two questions per level, three at most. A check that takes as long as the level saves nothing.

## Quiz questions

`{ id, lv, ctx?, q, o:[...], a, why, src }`
- `lv`: the 0-based index of the level that teaches it (misses route back there).
- `ctx`: HTML for the diagram, table or code the question needs. Any question that says "this diagram" or names a table needs it.
- The student picks an answer, then taps Sure or Guessing; misses and lucky guesses go to the review pile.

## Shared helpers

| Helper | Makes |
|---|---|
| `esc(s)` | HTML-escaped text |
| `rel(name, cols)` | a relation line, `Name(*key, ~fk, col)` |
| `tbl(cap, head, rows, o?)` | a table. `head` uses the column syntax below. A cell is a string, `null`, or `{v, cls, html}`; `cls` can be `'broken'` (hatched red), `'dup'` (duplicate key), `'new'`. `o.newCol` highlights a column. |
| `pane(title, body, text)` | a box in the Keep in view panel |
| `darkbox(html, caption?)` | a dark box for a diagram on a light card |
| `amb(s)`, `n(s)` | an amber highlight; a deciding number |
| `who([[name, html], ...])` | a who's-who or terms list. The gate checks that a task naming one of these shows it. |
| `pin(html)` | wraps what should stay pinned on a phone |
| `codeblock(text)` | code shown as written: indentation kept, text escaped |
| `QUIZRULES` | the default quiz panel |

Column syntax for `tbl` and `rel`: `*name` primary key, `~name` foreign key, `*~name` both.

**ER diagram kit** (top of the example content; keep only for ER labs): `ent(name, attrs)` an entity box; `dia(A, multA, verb, multB, B, lineAttrs?)` two entities and a labeled line (A and B can be names or `ent(...)`); `words('1..n')` a multiplicity in words; `parseM(m)`; `BASICS` a notation box; `foldStep({...})` a ready-made playground step that computes its verdicts from the multiplicities. Its fields: `verb, A, Ak, B, Bk, mA, mB, Ai, Bi, links, fkInB, fkInA, jt, jA, jB, extra?, extra2?, story, src, how?` (`links` pairs indexes of `Ai` and `Bi`, plus the line attribute's value when there is one). See the playground level in the example.

**Self-containment.** The gate collects names drawn with `ent(...)` and `who(...)`. When a step's title or lead names one of them but its panel, context and options don't show it, the gate warns. Fix every such warning.

## Adding a step type

All seven steps, or the gate fails the page:
1. In the engine, `R.<type> = st => ({ body, done, gateText })`: `body` is HTML, `done()` says whether Next unlocks, `gateText` explains why it's locked. Give controls stable ids or `data-` attributes.
2. `H.<type> = (target, st) => true|false` handles its clicks; the engine calls it before the shared handlers. Keep state in `S.builder[st.id]` (saved, and cleared by Start over), then call `render()`.
3. At the success moment, `later(()=>fx('burst', element))`; for a graded build, `bumpStreak()` exactly once.
4. CSS in the lab-specific section at the end of `<style>`, using the existing tokens, with a phone rule (`@media (max-width:900px)`) if it has columns.
5. In `scripts/gate.py`: add the type to `GRADED`, a walker branch in `walk()` that tries a wrong answer and then the right one (copy the `clause` or `grid` branch), and answer-key lines in `content_checks()`.
6. Prove it: break the type's handler in a copy of the page; the gate must fail.
7. If it would help other labs, keep the type and its gate branch in your copy of the template.

Testing hooks: `window.__lab` exposes `S` (state), `go(level)`, `entryView(level)`, `render()`, `next()`, `skip()`, `fx(kind)`, `toggleRead()` and `askText()` (the text "Ask about this" copies).

## Non-database labs

The example is a database lab, so a few things are worth knowing before building anything else:
- **Drop the ER kit** (`ent`, `dia`, `BASICS`, `foldStep`) with the rest of the example content. Your visuals become `tbl(...)`, `codeblock(...)`, `pane(...)` and your own small helpers defined at the top of your content.
- **Code:** use `codeblock(text)`, which keeps indentation and escapes `<`. Inside `.codeish` without it, whitespace collapses.
- **Plain text or HTML.** These fields are plain text (escaped, so write `<` freely): `title` (with `**` highlights), `lead`, option `sub`, `note`, sort items and their explanations, `ces` choices, quiz `q` and `why`, Learn `idea` and `steps`. A choice `label` is plain text unless it starts with `<`. These are HTML (write `&lt;` for a literal `<`): choice `why`, `hint`, `context`, `html`, `panel`, `result`, `model`, Learn `example`, quiz `ctx`.
- **Tables work anywhere:** in a `pane`, a `context`, a `result` or a Learn example.
- **Update the example's leftovers:** the `<title>` on line 1, the quiz Learn card's question count ("18 mixed questions"), `LAB.course`, `quiz` and `mark`.
- **No course materials?** Build from general knowledge and say so in the tag, e.g. `SRC = { gen:'General knowledge · no course materials, mine' }`, then ask for the slides at the end of the reply.
- **Code-tracing example shape:** a `choice` whose `context` is a `codeblock` of a loop and whose options are runtimes, with each `why` counting the iterations ("the inner loop runs i times, so 1 + 2 + … + n, which is n²/2"); a `sort` of functions into growth classes; a `clause` that fills in a loop bound and shows the step count each choice produces.
