# codeshape

[![skills.sh](https://skills.sh/b/Archetypically/skills)](https://skills.sh/Archetypically/skills)

Read prose like code. codeshape takes a wall of text and reshapes it the
way code is shaped for scanning: one idea per line, clauses indented by
depth, and the words that change meaning flagged so your eyes find them.
A sentence becomes a statement. A clause starting with "because" or "but"
steps in one level. Words like *not* and *never* get flagged because they
flip the whole sentence.

In plain text, where there are no colors, **bold** carries emphasis
(keywords, names, acronyms, numbers, quotes) and *italics* carry
negations. Nothing in the text itself changes: no words dropped,
reordered, summarized, or fixed.

## Install

```bash
npx skills add Archetypically/skills --skill codeshape
```

## Credits

The method is codeshape (codeshape.vercel.app): one idea per line,
indented clauses, highlighted keywords, all in the browser with nothing
sent anywhere. The skill adapts its rendering for plain text, where bold
and italics stand in for its colors.
