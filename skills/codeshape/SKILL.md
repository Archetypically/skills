---
name: codeshape
description: "Reshape dense prose into code-shaped reading: one idea per line, clauses indented by depth, keywords and negations flagged so the eye finds them. Use when the user asks to codeshape a passage, or when a long wall of prose needs to be made scannable in chat. In plain text, bold carries emphasis and italics carry negations in place of the app's colors."
---

# codeshape

Read prose like code. Every sentence becomes a statement on its own line,
clauses step in by depth, and the words that change meaning get flagged.
Nothing in the text changes: no words dropped, reordered, summarized, or
fixed. Every word of the source appears exactly once, punctuation attached.

## When to use it

- The user asks to codeshape a passage, a message, or a document.
- A long wall of prose needs to be scannable in chat.
- Do not apply it unasked to ordinary replies. It is a rendering, not a
  default voice.

## The reshape

Work in this order. Line width is 56 characters unless the user picks Narrow
(40) or Wide (76).

1. **Split into paragraphs** on blank lines. Keep lists and headings intact.
2. **Split each paragraph into sentences.** A sentence ends on `.` `!`
   `?` or `…` when the next word starts capitalized or numeric. Protect
   abbreviations: e.g., i.e., etc., vs., Mr., Mrs., Ms., Dr., St., Jr.,
   Sr., Inc., Ltd., Co., approx., Fig., No., Vol., U.S., a.m., p.m., and
   month names — and single-letter initials (J. Smith stays one
   sentence).
3. **Short sentences stay on one line.** A sentence that fits the line
   width is one statement, unindented.
4. **Break long sentences at clause boundaries.** Break before a
   subordinate opener, before a coordinator or sentence adverb, and after a
   comma, semicolon, colon, or em dash once the segment is already long
   (about 18 characters for punctuation breaks, 14 for a subordinate
   opener or sentence adverb, 24 for a coordinator). Merge a trailing
   fragment under 10 characters back into the line before it.
5. **Indent by depth.** The first clause of a sentence sits at level 0.
   A subordinate clause steps one level deeper, max 2. A coordinate or
   adverb clause sits at level 1. A wrapped continuation indents one
   level past its own line.
6. **Pull long parentheticals out.** A parenthetical of 14 characters or
   more inside (not counting the brackets) gets its own line, indented one
   level deeper than the clause it follows, max 3. Short asides stay
   inline. Nested parentheses stay inside their parent.
7. **Wrap at the line width minus 2 characters per indent level (4 for
   list items).** Break greedily, preferring to break before
   a soft word (that, to, of, in, on, for, with, about, from, into, by,
   as, than, like) near the edge.
8. **Headings stay headings.** A markdown heading becomes a `#` heading
   (its level is flattened to one `#`). A short standalone line (70
   characters or fewer, 10 words or fewer, no trailing punctuation) that
   is alone in its block in a multi-paragraph document becomes a `#`
   heading.
9. **Lists keep their markers.** A `-`, `*`, `•`, `‣`, `▪`, `◦`, or
   numbered item keeps its marker on the first line; continuations indent
   2.

## Emphasis

Flag the words the eye needs, and nothing else. In the app these are
colors; in plain text they are bold and italics. The full word lists live
in `references/word-lists.md`.

- **Bold** carries emphasis: clause keywords, names, acronyms, numbers,
  and quoted strings.
  - Clause keywords: subordinators (because, since, although, though,
    while, whereas, unless, until, if, when, whenever, which, who, whom,
    whose, where, before, after, once), coordinators (and, but, or, so,
    yet, nor), and sentence adverbs (however, therefore, thus, also,
    instead, otherwise, meanwhile, then, still, besides, moreover,
    furthermore, anyway).
  - Names: a capitalized word mid-sentence. Acronyms: a word in ALL-CAPS.
  - Numbers: any number, with its unit or suffix (120, 3.5%).
  - Quoted strings: the whole quoted span, quotes included.
- *Italics* carry negations: not, no, never, nor, none, nothing,
  nobody, nowhere, cannot, can't, won't, don't, doesn't, didn't,
  isn't, aren't, wasn't, weren't, shouldn't, wouldn't, couldn't,
  haven't, hasn't, hadn't, without. A negation flips the meaning, so it
  is never missed. `nor` is italic as a negation, but for clause breaks
  it still behaves as a coordinator.
- Parentheticals need no extra styling: their own indented line is the
  mark. Links stay links. Punctuation stays plain.

## Worked example

Source:

> Why code is easier to read
>
> Code is shaped for scanning. Every statement gets its own line, related
> ideas are indented together, and the important words (keywords, names,
> numbers) are colored so your eyes can find them in a fraction of a
> second. Prose does the opposite: it packs 120 words into a single gray
> block and asks you to hold the whole thing in working memory.
>
> codeshape borrows the first trick and applies it to the second.
> Sentences become statements, clauses that start with "because" or "but"
> step in one level, and words like not and never are flagged in pink so
> you never miss the one word that flips a sentence's meaning.

Reshaped:

```
# Why code is easier to read

Code is shaped for scanning.
Every statement gets its own line,
  related ideas are indented together,
  **and** the important words
    (keywords, names, numbers)
  are colored **so** your eyes can find them
    in a fraction of a second.
Prose does the opposite:
  it packs **120** words into a single gray block
  **and** asks you to hold the whole thing
    in working memory.

codeshape borrows the first trick
  **and** applies it to the second.
Sentences become statements,
  clauses that start with
    **"because"** **or** **"but"** step in one level,
    **and** words like *not* **and** *never* are flagged in pink
  **so** you *never* miss the one word that flips a sentence's
    meaning.
```

Note what the example shows: `that` is not bold (it is a soft word, not a
keyword), `nor` would be italic rather than bold, and the short first
sentence of the passage stays on one line.

## Edge cases

- A standalone `—` or `–` as its own word forces a break whatever the
  segment length.
- A keyword break needs at least 14 characters left in the sentence; a
  punctuation break needs at least 12.
- Unmatched parentheses stay inline as text.
- `I` is never flagged as a name. Acronyms need two or more capitals.
  Quoted strings cap at 240 characters.

## Limits

- The reshaped text is the same text. If a sentence is unclear, the
  reshape shows the structure; it does not fix the sentence.
- Very short text gains nothing: a sentence or two needs no reshaping.
- Tables, code, and math stay as they are. Reshape the prose around them.
