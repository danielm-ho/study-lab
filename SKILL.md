---
name: study-lab
description: Build a student an interactive, leveled study page (a reading per topic beside its practice, guided step-throughs, write-on-paper steps, graded quiz) as one self-contained HTML file, for a quiz or exam with checkable right answers, such as rules, notation, models, SQL, code tracing or comparing cases. Use when someone asks to prep or study for a quiz or exam, or wants interactive practice from their course materials. Not for essays, printable cheat sheets or bulk memorization.
---

# Study Lab

Builds one self-contained HTML page that teaches a quiz's material from the ground up and ends with a graded quiz. It opens on a short plan (what to do, in what order, for how long). Each topic is a level with two halves: a **Read** half, the explanation-first reference section for that topic (numbered sections, the course's own example, the whole code or query at once, Rule / Trap / Why boxes, the lines for the student's cheat sheet), and a **Practice** half (questions with instant, specific feedback, a guided step-through where the student predicts each deciding change, and a write-it-on-paper step graded against a checklist). The reading stays one tap away from every question: beside it on a wide screen, over it elsewhere, and closing it returns to the same question. A quick check at the top of each level lets a student who already knows it skip ahead. Every screen has an "Ask about this" button that copies the question and the student's answer for a chat. The lab ends with a final quiz and a review pile. Streaks, cleared levels and light confetti keep momentum. It works on a phone, in dark mode, and remembers where the student stopped.

**Build from the bundled template, never from scratch.** Everything is in this skill's folder:
- `assets/template.html`: the tested page (engine 2.0). Its engine handles design, themes, phone layout, the plan, readings, quick checks, celebrations, streak, review pile, resume, keyboard, the cheat sheet list, "Ask about this", and ten step types, including `trace` (the guided step-through) and `write` (write on paper, then self-grade). A new lab replaces only the block between `BEGIN CONTENT` and `END CONTENT`. The example content (a data-modeling lab for an invented course) is the quality bar. Labs built on 1.x (Learn cards, no readings) still run on it unchanged.
- `scripts/build.py`: puts a content block into the template, sets the title, and pulls content out of an existing lab for a refresh.
- `scripts/gate.py`: the quality gate. It clicks through every step and checks function, layout, contrast, word limits and content rules.
- `references/format.md`: the content data format, every step type, the helpers, and how to add a new step type.

## When it fits

Check fit before building. The page is strongest when an answer can be checked as right or wrong and a wrong answer can be shown breaking.

**Strong fit: build it.**
- Rules applied to new cases: database keys and models, normalization, SQL clauses, Big-O, data structure operations, grammar rules.
- Notation and diagrams to read: ER, UML, flowcharts, graphs, circuits.
- Code tracing: predict the output, spot the bug, fill the blank.
- Case courses graded on facts and comparisons: who did what, which case fits which criterion, claim and evidence.
- Multiple-choice or short-answer quizzes, especially the night before or when the student is tired or unsure.

**Fits with changes: build it, adapted, and say what it can't do.**
- The quiz makes them *write* the answer (full SQL, code, paragraphs): use `clause` and `ces` steps, add a write-first step per level (an `info` step with the prompt and the model inside `<details><summary>Show the model</summary>…</details>`, telling them to write theirs on paper first), and say the page trains recognizing right answers more than writing them.
- Cumulative midterm or final: one lab per unit (or the 2 or 3 weakest units first), each under 50 minutes, not one giant page.
- Open-note exam: weight levels toward applying rules fast and knowing where things are in their notes, not recall.
- Calculation-heavy quiz with checkable final answers: one decision per step; say the page checks steps and answers, not full working.
- Under an hour until the quiz: 3 or 4 levels, deliver levels 1 to 3 first.

**Poor fit: don't build it; say why in one line and do this instead.**
- Essays, open-ended arguments, discussion grades: outline and pressure-test arguments in chat, or write a document.
- A sheet to bring into the exam, or anything printable: a document.
- Bulk memorization (dozens of terms, dates or formulas with no reasoning behind them): flashcards.
- Proofs and long derivations, where the grade is the reasoning: worked problems with step-by-step solutions.
- Oral exams and presentations: live practice in chat.

A mixed quiz (multiple choice plus an essay question): build the lab for the checkable part and handle the rest the other way, in the same reply.

## Why it is built this way

Every rule below serves one of these. **When a rule fights its reason, follow the reason.**
- A review of a full semester of use found that labs worked as **practice after understanding** and failed as **the first teacher**. Every lab that helped came after a foundation (homework done, a reference read, a walkthrough); every one that didn't was the first thing the student saw. Explanation-first reference sheets taught new material better. So the reading comes first and stays one tap away.
- Students need the **full picture**: the whole class, the whole query, the whole set of tables, with the part in question marked. A question that shows only the piece being asked about hides how it fits. (A map of topic names is not the full picture; students found it useless.)
- Exams make students **write** SQL, code and answers from memory. Picking right answers trains recognition, so every topic the exam makes them write ends with writing it on paper and grading it against a checklist that includes their own recurring mistakes.
- Depth should follow points. A topic worth a point or two gets a short version first, with the full one folded below.
- Students often study tired, close to the deadline. Anything ambiguous, cryptic or padded loses them. Clipped half sentences are as slow to read as a wall of text, because the student has to rebuild the missing reasoning.
- A screen that assumes context they can't see (the slides, an earlier example, the side panel, numbers from the last question) loses them. Every minute spent working out what a question refers to is a minute not spent learning, so a question that has to be decoded is a bad question, however correct its answer.
- Their time should go where they are weak. Often there is nothing yet to show where that is (the quiz comes before the homework), so the page finds out as they go: a level they already know takes a minute to test out of, and a level they don't gets their full attention.
- Material they already know is faster than material they must learn first. The course's own tables and examples cost nothing to read; every invented table, name and number costs effort before the real question even starts.
- Seeing a rule break (a red cell that needs two values) teaches faster than being told the rule.
- The page's first job is to teach. They need to understand the idea before being asked about it: what it is, why it works and how to use it, in plain, complete sentences. A short explanation that connects the steps teaches faster than terse notes, and much faster than a lecture.
- Visible progress keeps them going, as long as it never gets in the way.

## Fixed: never bend these

1. **Correct content.** Every verdict, explanation and answer matches the source. Run code and SQL for real. A wrong answer key is worse than no page. Whenever the key hasn't been audited against the course's own materials, for any reason (none exist yet, none were found, or there wasn't time), say so on the page with `LAB.notice`, never quietly, and remove it once the audit is done.
2. **Honest sources.** Every step and question shows where it came from. Your own answer is tagged as yours ("Worksheet 5 · no official answer, mine", "my interpretation"). Point out errors in the course materials so the student doesn't copy them.
3. **One question, one box.** Everything a question uses (the tables with their starting values, the code, the statement that runs) sits in that question's own `context`, right under the question, with each table labeled ("Departments, before"). Write out the starting values every time, even when the last question used the same tables. Never send the student to the side panel or an earlier screen for a fact; the side panel holds reference only (a template, a notation key). The gate fails a question that points at the panel.
4. **Teach, then try.** Every teaching level has a `read`: a one-sentence idea, then numbered sections that explain what the idea is, why it works and how to use it, in plain sentences with every term defined, worked through on the course's own example, then Rule / Trap / Why boxes and the topic's cheat sheet lines. A student who misses the quick check lands on the reading; one who passes can practice straight away with the reading folded behind its button. Help in the questions fades: a short how-to row on the first question of each kind, a one-line nudge on the second, nothing after.
4a. **The whole, then the part.** Any question about a piece of code, a query, a class or a set of tables shows the whole thing with the piece marked (`whole(text, marks)`), never the piece alone.
5. **Specific feedback that teaches.** Every verdict says whether the answer is right, quotes the fact that decides it, and explains why that fact decides it, in one to three full sentences. A wrong-answer verdict also says what the option gets wrong. Every hint names exactly what to look at.
6. **Clear before short.** Write every idea, explanation, lead and verdict as complete sentences a tired student can follow without decoding. No fragments ("Same eggs, other attribute."), no arrow chains standing in for a sentence ("disfluent → difficulty → System 2"), no shorthand only the writer understands. Cut repetition and padding, never the reasoning. Tables and how-to chips can stay compact, but every cell a student must understand reads as a phrase or sentence. The gate enforces word limits and warns on fragments, arrows and thin verdicts. If the student says it's wordy, cut repetition; if they say it's slow going or cryptic, add the missing reasoning.
7. **The process:** template, gate at zero hard failures, answer-key audit, a cold read of every screen as the student sees it, a look at the screenshots.
8. **Plain writing:** define terms the first time and again on any screen that needs them, plain and complete sentences, no em-dashes or other AI tells. A student's own stated preferences override the defaults in this skill.
9. **On the quiz, or cut.** Every question traces to a specific course item (a slide, an exercise, a homework or lab problem) and tests something the quiz could ask. Behavior you discover while testing (an exact error message, an edge case, what happens with odd input) is not a question unless the course covers it. A question you can't tie to a course item is cut, not tagged as yours. The gate warns when more than 30 percent of questions are tagged as your own.
10. **The course's own examples.** Use the tables, names and numbers from the course materials throughout, including in the readings. Never invent a new table or scenario for a lesson when the course has one; when you must invent, introduce it once and reuse it.
11. **No giveaways, and clarity first.** A student who hasn't learned the rule should find every option believable, so only the rule picks the answer. Each wrong option is a real mistake; options match in length, detail and grammar; either every option has a sub-line or none does; the right one doesn't reuse the question's wording; absolute words (always, never, only) don't mark only the wrong ones; and the lead never names the answer. The engine shuffles every answer position, and the gate flags right answers that stand out by length, sub-line or echoed words (see "Options that don't give the answer away" in `references/format.md`). Even out options by making the wrong ones as clear and specific as the right one, never by making the right one vaguer. When a giveaway warning could only be cleared by making an option harder to understand, keep the clear wording.
12. **No mental math the quiz isn't testing.** When a question needs a number, ask about the setup (which branch runs, which formula applies) or show the arithmetic inside each option. When the real quiz does need hand arithmetic without a calculator, teach the shortcut once on its own step (percents in 1 percent chunks, a division as a simple fraction) and show the full breakdown in every verdict, so practice builds the skill instead of testing it.

## Adapt: defaults, use judgment

- **Size to the material, never to a number.** List the distinct ideas the quiz can test, each with the course item it comes from. Give each idea a level (or merge small ones), 2 to 4 questions per level, and a final quiz of about two questions per idea. A narrow quiz gets a short lab, often 20 to 35 minutes. Never add a level or a question to reach a count; filler is where trivia comes from.
- **Shape.** Follow the order the course teaches in, usually the slides' order, and end with practice in the quiz's format (including write-it-on-paper steps when the quiz makes them write) and the final quiz. Drop anything that isn't on the quiz.
- **Quick check.** Give every teaching level a `check` of one or two questions (three at most) on the level's core rule, with the level's real traps as the wrong options (see "Quick checks" in `references/format.md`). Right and sure on all of them lets the student skip the level; anything else sends them through it. Leave it off (`check:[]`) only on a level with nothing to test out of, like practice in the quiz's format. The check never touches the streak or the review pile.
- **Step-through (a `trace` step).** Build one whenever the material has a mechanism: code that changes data (triggers, SQL updates, functions), an algorithm that moves through a structure, a rule applied step by step to a model. Use a fixed script from the course: one change per press, the whole state shown after each change with what changed marked, a sentence saying what changed and why, and a prediction (`ask`) at the two or three moments that decide the answer. Students remember this part, and unlike free play it never asks them to invent the experiment. Check every frame against the real system (run the code, the statements, the algorithm). The free-play `sandbox` still works, but use it only when the student asked to experiment; no mechanism (pure facts or vocabulary), no step-through, and never invent one.
- **Write it on paper (a `write` step).** End every topic the exam makes them write (SQL, triggers, code, short answers) with one: the task, the course's model answer, and a rubric of 3 to 7 lines, one per thing a full answer needs, each a sentence the student can tick or not. Put the student's recurring mistakes (from their graded work, or what the course flags) in `LAB.habits`; every write step shows them as a second checklist. Run the model answer for real.
- **Points and depth.** Give each level `points` (what it is worth on the exam, as the course states it, or your estimate, said as one). A topic worth a point or two gets `read.short`, a three-sentence version shown first, with the full reading folded below.
- **The plan.** Set `LAB.plan`: four to six lines in study order, each with minutes, matching the levels' `minutes`. It opens the page once and stays a tap away.
- **Cheat sheet lines.** Every reading ends with `sheet`: the two to five lines the student should copy onto their own sheet, each under 25 words, with `!!` in front of the ones not to leave off. The rail gathers them into one list to copy. Write them as plain phrases the student can read cold, not private shorthand.
- **Step types.** `info`, `choice`, `sort` for any subject; `builder` for table columns (PK, FK, left out); `clause` for fill-in-the-pieces code with real output; `grid` to compare cases on the same criteria; `ces` for claim / evidence / so-what; `trace` for the guided step-through; `write` for writing on paper and self-grading; `sandbox` for free play. Use the plainest type that tests the idea; variety is not a goal. Need something else (a code stepper, a timeline)? Add a type (see `references/format.md`).
- **Deviating well:**
  - Vocabulary or reading quiz: mostly sort and choice, no step-through, readings still.
  - Code tracing: a variables table that changes line by line; `clause` for fill-the-blank.
  - Case course (history, policy): who's-who and terms in the panel (`who()`), a timeline table, `grid` to compare cases, `ces` for short answers.
  - Experiments or economics: change one variable and watch the outcome; a builder for IV, DV and confound.

## What good looks like

Read the whole CONTENT block of `assets/template.html` before writing anything. Pairs from it:

| | Good | Bad |
|---|---|---|
| Reading idea | "Copy the key from the end with max 1 into the other table. Copy the other way and a cell needs two values." | A fragment ("Max 1 end → copy key.") or three paragraphs. |
| Reading sections | Three numbered sections: what a foreign key records; why the copy only works from the max-1 end (with the course's tables, one broken cell); what happens when both ends are many. Then Rule / Trap / Why and three sheet lines. | One long block, or a list of terms with no reasoning connecting them. A "topic map" of names. |
| Step-through | The garden model converted one rule per press, the whole list of relations each time with the changed one tinted and the deleted one struck through, and three predictions at the folds. | Six buttons and three tables changing at once, with no script. |
| Write step | "Write every relation for the reviews site," the model, and six rubric lines ("Reviews has rid as its primary key, with member_id and tid as foreign keys"), plus the student's habits. | "Write the answer," with a model and no rubric, so the student can't tell what they lost points for. |
| Worked example | The course's own example worked through, with before and after tables (the slides' fn_add_employee: Departments HR 0, Sales 0, then Jack inserted, then HR 1). | A new invented table for every lesson, so each level opens with names to learn. Prose with no picture. |
| Question box | "Departments, before" (HR 2, Sales 1), the Employees table, and the DELETE statement, all in the box under the question. | "Using the trigger in the dark panel...", with the starting counts changed since the last question and not shown. |
| Question topic | What WHERE fn_remove_employee needs (straight from the slides). | The exact error DROP FUNCTION gives with two overloads (found while testing; not in the course). |
| How-to row | "Find the end with max 1 → Copy that entity's key across → Then try the wrong ones" | A numbered paragraph. |
| Hint | "In the dark panel, find the end of Contains whose max is 1." | "Reread the diagram." "Think about multiplicities." |
| Verdict | "The number next to Plots is 1..n (many), so Elm Street would need two values in one cell, and a cell can hold only one." | "Incorrect. Review the rule." Or telegraphic: "1..n. Broken." |
| Wrong options | Mistakes students really make: folding the wrong way, a type column for "this OR that." | Options nobody would pick. |
| Quick check | Two questions on the level's rule, on the course's other diagram ("How is the write line recorded in the tables?"), each wrong option a real trap. | A trivia question about a detail, a copy of a final-quiz question, or two-option questions a coin flip passes. |
| Option set | "It stops with an error" / "It returns NULL, since no RETURN ran" / "It returns 0, the default for int": the same length and confidence. | "An error: control reached end of function without RETURN" against "Returns 0" and "Returns 1": the right one is the only specific option. |
| Step-through on code | The slides' Departments and Employees tables and the slides' DELETE, one row change per press, the trigger shown whole with the running line marked, a prediction before the count changes, and a sentence per change: "old.dname is HR, so the HR count goes from 2 to 1." | A quiz question wearing a step-through label, or a script on invented tables. |
| Numbers | "1 percent of 5000 is 50 and a quarter percent is 12.50, so it adds 62.50: 5062.50." in the verdict, after a short step on doing percents by hand. | Options 5062.50 and 5050.00 with no way to get there but multiplying 5000 × 1.0125 in your head. |
| Recall | The date or name sits in the panel; the question asks them to use it, or the quiz asks it a level later. | An info step says "The treaty was signed in 1648" and the next screen asks for the year. |
| Source tag | "Worksheet 5 · no official answer, mine" | Tagging your own answer as "Worksheet 5." |

**Course examples first.** A reading works through the course's own example; the level's questions then use the course's other examples, other rows, or the next step of the same example. Invent a case only when the course has none, and then reuse it rather than inventing another.

## Steps

**1. Gather fast, and stop at enough.** This step takes a minute or two, not the whole build, because step 2 may need to ask something while the student is still looking. Use what the student attached or pasted first. You have enough when you hold the unit's teaching material (slides, notes or readings), at least one set of practice problems or homework, and the quiz format. Once you have all three, stop gathering and go to step 2. Only for what's still missing, look further: if the session can search past conversations or has saved memory, look there for slides, exercises, homework, their past attempts, past quiz formats and notes on how earlier quizzes went.

Also collect **where students go wrong**, since it sets the wrong options, the hints, the quick checks and the step-throughs' predictions. The student's own mistakes come first: their homework attempts and the questions they asked about this unit, when they exist. Often they don't (the quiz comes before the homework), so lean on what the course itself flags: in-class exercises and their solutions, slides on common mistakes or "watch out" notes, worked solutions that call out errors, and whatever the instructor stressed or repeated. Only when neither exists, use the mistakes students commonly make on this topic, and keep those to the core ideas. Build from the best text available, tag it honestly, and at the end of the reply ask for the slides or worksheet if they're missing. Defaults if unknown: quiz tomorrow, 45 minutes, multiple choice plus short answer.

**2. Confirm the scope in one message, then never ask again until delivery.** A lab takes a while to build, and the costliest mistake is building the wrong one: the wrong lectures, the wrong format, or slides that don't exist yet. Students also tend to start a build and walk away, so a question that arrives mid-build sits unseen. So any question goes out right after gathering, in one message, and the build never stops to ask.
- **Skip it when nothing is open.** If the request and what you found already settle what the quiz covers, its format, and whether the source material exists, don't ask. Build, and list your assumptions at the top of the delivery.
- **Otherwise send one message** with the plan (one line per level with its minutes, and the total) and at most three questions, each with your best guess written in, ending with something like "Reply go to build it like this, or correct any line." Ask only what changes the build and can't be looked up:
  - what the quiz covers, when the calendar, syllabus or course notes don't say;
  - the format (multiple choice, write the query, by hand, open-note), when nothing on record says;
  - whether the instructor said anything will definitely be on it, which never shows up in the slides and is the one question about weak spots a student can answer;
  - when the class the quiz covers hasn't happened yet: build a provisional lab now or wait for the slides;
  - when the quiz date has already passed: what the lab is for (retake, next quiz, final).
- **Never ask what the lab measures better:** "what are you shaky on?", "how confident are you?" The quick checks find that out.
- **Don't stall.** Ask in plain text rather than a blocking question tool. If the session can schedule a message back into this conversation, set one for about 10 minutes that says to build on the best guesses if no answer has come, then end the turn. If the student answers first, cancel the scheduled message and build from the answer; if it fires and the lab is already built, do nothing. If the session can't schedule, ask only when the student plainly just sent the request, and otherwise build on the best guesses. Either way, the delivery says at the top which guesses it used.

**3. Map it** (private outline): the ideas the quiz can test, each with the course item it comes from and what it is worth (this list sets the lab's size and each reading's depth); the concepts in build-up order; per level, the one-sentence idea, the reading's sections (the reason the rule works, the terms to define, the whole code or query the questions will mark parts of), a worked example from the course's own material using the same visual as its questions, and its cheat sheet lines; which topics the exam makes them write (each gets a `write` step); the mechanism worth a step-through, if any, and its script; what each step's panel or context must show; the traps (their own mistakes when there are any, otherwise the ones the course flags) and which level's quick check tests each; which facts are the course's and which are yours.

**4. Write the content as data,** following `references/format.md` and the example. Write answer options in whatever order reads naturally: the engine shuffles every answer position once at load (choice options, grid options, claim/evidence/so-what lists, quiz options, sort items, builder columns and clause pieces, which also start on a seeded choice), seeded by the step or question id, so position carries no pattern and stays put across reloads. Then make sure nothing else points to the answer (Fixed rule 9). Never point at an option by position ("the first option", "option 2") in a hint or explanation; name it by its content. Set `keepOrder:true` only where order is the content itself, like a scale from low to high. Every level needs `rule` (the one line kept in "Rules so far"), `read` (or, on the quiz level, `learn`), `minutes`, `points`, and a `check` (or `check:[]` where there is nothing to test out of); every step needs `src`; every quiz question needs `lv` and, if it refers to a diagram or table, `ctx`. Set `LAB.plan`, and `LAB.habits` when the student has recurring mistakes on record.

**5. Build.** Write only the content block to its own file (`content.js`: the code that defines `SRC` and `LAB`, plus any helpers it needs), then build the page in one command:

```
python3 scripts/build.py content.js lab.html --title "Quiz 3 Modeling Lab"
```

It copies the template, puts your content between the `BEGIN CONTENT` and `END CONTENT` markers, and sets the `<title>` (2 to 4 words). After an edit, change `content.js` and run the same command again rather than editing `lab.html`. To start from the example, `python3 scripts/build.py --extract assets/template.html content.js` gives you its content block. Building anything other than a database lab? Read "Non-database labs" in `references/format.md` first. Keep the ER diagram kit at the top of the example content only if the new lab draws ER diagrams. Lab-specific CSS goes in the marked section at the end of the `<style>` block. The file has no `<!doctype>` or `<html>` wrapper on purpose; if your environment needs a full document, add `--wrap` to the build command.

**6. Check before delivering.**
1. While building: `python3 scripts/gate.py lab.html outdir --quick` (content checks plus one desktop run, under a minute) or `--static` (content only, seconds). Treat every giveaway warning as a rewrite; the gate fails the page when the right answer is the longest (or the shortest) option in more than half the questions.
2. Before delivering: the full `python3 scripts/gate.py lab.html outdir` (four screen setups in parallel, about a minute and a half). Repeat until **zero hard failures**, and read every warning.
   - Full checks need Playwright with Chromium (`pip install playwright`, then `playwright install chromium`). Static checks need Node.js. If neither can be installed, the gate says what it skipped; tell the student which checks didn't run.
3. Audit `outdir/answer-key.md` line by line against the sources, including every step-through frame, prediction and write-step model. For each free-play sandbox, `outdir/sandbox-runs.md` lists every switch setting with every statement run in order and the tables after; reproduce those runs on the real system (for SQL, a script that runs the same statements on PostgreSQL for each switch setting and compares the tables) and fix every difference. Run every query and code example for real: Python's `sqlite3` for plain SQL; a real PostgreSQL (or whatever the course uses) for engine-specific behavior, and say which you checked against.
4. Read `outdir/cold-read.md` top to bottom, cold, as the student. It lists every question exactly as it reads on screen. For each one, ask: can I answer it from what is on its own screen? Is every name and number defined there? Would it be on the quiz? Is every option a plain, complete phrase? Fix every no, rebuild, and read again. Where you can start a separate agent, have one that didn't see the build do this read.
5. Look at the screenshots in `outdir` (desktop light and phone dark), fix what they show, and look again after any visible fix.
- For a high-stakes exam, offer a second check: someone (or a separate agent) who didn't write the page audits the answer key against the sources.

## Deliver and after

The student has probably stepped away by now, so deliver in a way that reaches them later (a notification, a message they'll see on their phone) where the environment offers one. If the environment can publish an HTML page or artifact, publish it; otherwise hand over the HTML file, which opens in any browser. Progress saving uses browser storage; where storage is blocked (some previews) the page still works, just without resuming. The page holds course material and answers, so it stays private to the student unless they choose to share it; mention checking the course's rules before sharing.

Reply briefly: what it covers and how long it takes, what it was built from, any guesses from step 2 that went unanswered, any gap (missing slides, answers tagged as yours), at most one question, and an invitation to say afterwards what came up on the quiz and what they missed. Use that next time to weight the levels. When a step confuses them, answer in chat with the context restated, then fix the step, rerun the gate and redeliver.

**Moving a 1.x lab to 2.0:** it runs on the new engine as it is. To give it the 2.0 shape, turn each level's `learn` into a `read` (the idea stays; the explain and worked example become sections; add Rule / Trap / Why and sheet lines), replace a free-play `sandbox` with a `trace`, add a `write` step to each topic the exam makes them write, and set `points` and `LAB.plan`.

**Refreshing or fixing an existing lab** (new slides arrived, an answer was wrong, a newer engine): move its content onto the current template with `python3 scripts/build.py --extract old_lab.html content.js` (it also reports the engine version the lab was built on; a published page works as the input), make the change in `content.js`, rebuild with the lab's existing title, rerun the full gate and the answer-key audit, and republish to the same address so existing links keep working. Remove `LAB.notice` only once the key has been audited against the course's own materials.
