# Study Lab

A Claude skill that turns your course materials into an interactive study page for an upcoming quiz or exam. You get one self-contained HTML file: short lessons, practice with instant feedback, a playground where wrong answers visibly break, and a graded final quiz.

<p>
  <img src="docs/desktop.png" alt="A practice step on desktop: a diagram in the side panel, three answer choices, and a table showing why the chosen answer breaks" width="68%">
  <img src="docs/phone.png" alt="The same lab on a phone in dark mode, with the diagram pinned at the top" width="28%">
</p>

## What the page does

- **Lets you skip what you know.** Each level starts with a one- or two-question quick check. Get them right and say you're sure, and you can skip the level; miss one or guess, and the level teaches it. The check never counts against your streak.
- **Teaches before it asks.** Each level opens with a Learn card: a one-sentence idea, a short plain-language explanation of what it is and why it works, a worked example on a fresh case, and up to three steps revealed one at a time. Everything is written in full sentences, not shorthand.
- **Shows rules breaking.** Choices build real output, and the wrong one breaks in plain sight (say, a cell that needs two values).
- **Has a playground.** Where the material has a mechanism (triggers, SQL updates, algorithms), you run the course's real statements against its own tables, flip switches to the mistakes students make, and watch the tables change, with a sentence explaining each step. Every playground run is checked against the real system.
- **Gives specific feedback.** Every verdict quotes the fact that decides it, and hints say exactly where to look.
- **Keeps context on screen.** The diagram or table a question depends on stays in a side panel, and stays pinned at the top on a phone.
- **No giveaways.** Every answer position is shuffled into a fixed random order (choices, sort items, columns, code pieces), and the options are written so a guess by length, detail or wording doesn't find the right one.
- **Ends with a real quiz.** Pick an answer, then say whether you're sure or guessing. Misses and lucky guesses go to a review pile you can redo.
- **Keeps you going.** A streak, cleared levels, and a little confetti (it respects reduced-motion settings and has an off switch).
- **Works anywhere.** Phone and desktop, light and dark mode, keyboard shortcuts, and it remembers where you stopped.

## When to use it

Good fit: quizzes with checkable right answers, such as database models, SQL, Big-O, data structures, code tracing, notation and diagrams, or case courses graded on facts and comparisons.

Not a fit: essays, printable cheat sheets, memorizing long lists (use flashcards), or proofs where the grade is the reasoning. The skill tells you when a request doesn't fit and suggests something better.

## Install

**Claude apps:** download `study-lab.zip` from this repo's [Releases](../../releases) and upload it as a skill in your Claude settings. On Team and Enterprise plans you can share it with others from there.

Use the release ZIP, not GitHub's green **Code → Download ZIP** button: that one names the folder `study-lab-main`, and a skill upload needs the folder name to match the skill name (`study-lab`).

**Claude Code:** copy the `study-lab` folder into `~/.claude/skills/` (or `.claude/skills/` inside a project).

## Use it

Attach or paste your materials and ask. For example:

> I have a quiz Friday on normalization. Here are the slides and my homework. Make me a study lab.

> Quiz tomorrow on Big-O. No slides. Make me an interactive study page, about 30 minutes.

> Midterm next week on Units 2 to 4. Start with whichever unit my homework shows I'm weakest in.

Claude gathers the material, writes the lessons and questions, runs the quality checker, checks the answers against your sources, and hands you the page.

If something would change what gets built (which lectures the quiz covers, its format, whether your instructor flagged anything), Claude asks once, in the first minute or two, with its best guess filled in so you can just reply "go." If you've already walked away, it waits about 10 minutes, then builds on those guesses and tells you which ones it used. It never stops to ask partway through the build. You can skip the question entirely by saying in your request what the quiz covers and its format.

## Make it yours: add your course materials

The lab is built from whatever you give it, so the more of your own course you share, the more it feels like your class instead of a textbook.

**What to attach or paste**
- **Slides, lecture notes or readings:** the lessons use your course's terms, notation and examples.
- **Homework, worksheets and practice problems:** the practice questions are drawn from them, and the mistakes you actually made become the wrong options and the "common mistakes" level. No homework yet? In-class exercises and any "common mistakes" slides do the same job.
- **Past quizzes or the exam format:** the final quiz matches it (multiple choice, short answer, write a query, and so on).
- **Your datasets, diagrams or code:** questions use them, so you practice on the same material the exam will use.

**What to tell it**
- How much time you have, so it can size the page (a 20-minute review or a 50-minute deep dive).
- What the exam covers, and what to skip.
- Where you feel weakest, so those levels come first and go deeper.
- Whether it's open-note, or whether you'll have to write answers by hand.

**How your materials show up**
- Every lesson and question carries a tag naming its source ("Week 5 slides", "Homework 3"). Anything Claude wrote without a source is labeled as Claude's own.
- Mistakes Claude finds in the materials are pointed out, so you don't copy them.
- With no materials, it still builds the lab from general knowledge, labels it that way, and asks for your slides at the end.

**After the quiz,** tell Claude what came up and what you missed. The next lab gets weighted toward those question styles and gaps (when it's built in the same conversation, or with Claude's memory turned on).

## What's inside

```
study-lab/
├── SKILL.md              Instructions Claude follows
├── assets/template.html  The tested page engine, with an example lab
├── scripts/build.py      Puts a lab's content into the engine (and back out, for refreshes)
├── scripts/gate.py       Quality checker
├── references/format.md  Content format, question types, adding new types
├── docs/                 Screenshots for this README
├── VERSION               Release number (the mirror and ZIP carry the same one)
├── requirements.txt      Python dependency for the checker
├── .github/workflows/    Builds the release ZIP when you publish a Release
├── LICENSE
└── README.md
```

The example lab in the template covers data modeling for an invented course. It's the quality bar new labs are built against, and you can open the file in any browser to try it.

## The quality checker

`scripts/gate.py` clicks through every step of a lab the way a student would, at phone and desktop size, in light and dark mode. It checks:

- that every answer gets the right verdict
- that quick checks work both ways: a miss leads to the lesson, right and sure offers the skip, and a skipped level is remembered
- that Next unlocks only when it should
- that the streak and review pile count correctly
- that celebrations never block clicks and stay off under reduced motion
- the layout: no sideways scroll, no clipped or overlapping text, readable contrast
- content rules: word limits, a source on every question, specific hints, and teaching text that reads as full sentences (no fragments, arrow shorthand or one-line verdicts)
- questions that send you to the side panel for a fact, and labs where many questions don't trace to the course's own materials
- options that give the answer away: a right answer that is usually the longest (or shortest), the only one with a sub-line, or the only one repeating the question's words

It also exports the full answer key so it can be checked line by line, and a cold read: every question exactly as it reads on screen, so the builder can check each one makes sense on its own, without the slides or an earlier screen, and would actually be on the quiz.

```
python3 scripts/gate.py lab.html outdir             # full check, about 80 seconds
python3 scripts/gate.py lab.html outdir --quick     # one desktop run, under a minute
python3 scripts/gate.py lab.html outdir --static    # content only, a few seconds
```

The full check needs Python 3.8 or newer with [Playwright](https://playwright.dev/python/) and Chromium (`pip install -r requirements.txt`, then `playwright install chromium`). The static check needs only Node.js. Without Playwright, the checker runs the content checks and says which browser checks it skipped.

## Customizing

- **Your own course:** see "Make it yours" above. Most customizing happens just by attaching your materials and saying what you need.
- **New subject by hand:** write a content block (`python3 scripts/build.py --extract assets/template.html content.js` gives you the example's to start from), then build the page with `python3 scripts/build.py content.js lab.html --title "My Lab"`. `references/format.md` documents every field, and has a section on non-database labs (code, case studies).
- **New question types:** the page has eight (info, choice, sort, column builder, fill-in-the-pieces code, compare-the-cases grid, claim/evidence/so-what, and the playground sandbox). `references/format.md` explains how to add one, and the checker refuses a type it can't test.
- **Look and feel:** colors are CSS variables at the top of the template, with separate light and dark sets.

## Good to know

- **The answer key is only as good as its sources.** Every question shows where it came from, and anything Claude wrote without a source is labeled as Claude's. A lab built without your course materials says so in a banner on every screen. For high-stakes exams, have someone check the answer key.
- **A page holds your course material and answers.** Check your course's rules before sharing one.
- **Practice builders train recognizing right answers more than writing them.** If your exam makes you write code or paragraphs, the page adds "write it on paper first" steps, but practice writing too.
- **Progress is saved in your browser.** Some preview windows block storage; the page still works there, but won't resume where you stopped.

## Building the release ZIP

From the folder that contains `study-lab/`:

```
zip -r study-lab.zip study-lab -x "study-lab/.git/*" "study-lab/.github/*" "*/__pycache__/*" "study-lab/gate/*"
```

Then attach `study-lab.zip` to a new GitHub Release. Or let CI do it: publish a Release on GitHub (Releases → Draft a new release, with a new tag like `v1.9.1` on `main`), and the workflow in `.github/workflows/release.yml` runs the full gate, builds the ZIP and attaches it to that release.

## What's next

Version 1.9.1 is the first public release. A review of how the labs were used through the fall 2026 finals found they work best as practice after you understand the material, not as the first thing you read. Version 2.0 is planned around that:

- The explanation (a full reference section) and the practice sit on one page, side by side, so the full picture is never more than a tap away.
- Every question about code or a query shows the whole thing, with the part being asked about marked.
- Guided step-throughs, one change per press with a prediction at the deciding moments, replace free-play playgrounds.
- Each topic you'll have to write on an exam ends with a write-it-on-paper step and a checklist to grade yourself.
- A new look, chosen from five design directions.

## License

MIT. See [LICENSE](LICENSE).

## Credits

Made by Daniel Ho, with Claude.
