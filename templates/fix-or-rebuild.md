# Fix-or-rebuild worksheet

Fill this in after the first week, with someone who has read the code. **Write down what you saw, not what you feel.** If you can't answer a question yet, write "don't know" and find out before you decide.

## 1. The product

| Question | Answer | How do you know? |
|---|---|---|
| Who uses it today, and for what? | | |
| What would stop working for customers during a rebuild? | | |
| Which rules are built into the code that nobody wrote down? | | |
| What do you need it to do in the next 12 months that it can't do now? | | |

## 2. The facts

| Question | Yes, no or don't know | What you saw |
|---|---|---|
| Can a new person run it by following the notes? | | |
| Did one small change go live, and could you undo it? | | |
| Are the main parts tested, and do the tests pass? | | |
| Is the data correct, and can you export all of it? | | |
| Are its language, framework and database still supported? | | |
| Do the problems sit in a few places? | | |
| Can one part be replaced without touching the rest? | | |
| Can you find people who know these tools? | | |

**Mostly yes:** fix it. **Mostly no:** look at replacing it one part at a time, before you think about a full rebuild. **Mostly "don't know":** you aren't ready to decide.

This is our rule of thumb, not a standard. One strong reason can outweigh all the others.

## 3. Compare three plans, not two

| | Fix | Replace one part at a time | Rebuild everything |
|---|---|---|---|
| What customers get first, and when | | | |
| Cost until then | | | |
| Cost of keeping the old one running meanwhile | | | |
| How the data moves, and how you check it | | | |
| What happens if it's half done when the money runs out | | | |
| How you go back if it fails | | | |

## 4. Before you choose a rebuild

- [ ] We tried to fix one real problem first, and wrote down what happened.
- [ ] We listed everything the old system does, including reports and nightly jobs.
- [ ] Someone looks after the old system until the new one has taken over.
- [ ] We have practiced moving the data with a copy.
- [ ] The first version is small enough to use soon.
- [ ] The person who recommends a rebuild has told us what could go wrong with it.

## 5. The decision

- We will:
- Because (three facts from above):
- We'll know that it works when:
- We'll look at this again on:
- Who decides:
