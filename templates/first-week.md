# First-week plan

The goal of the first week is control, not new features. **Try not to change the live system until day 4**, unless something is down, someone who shouldn't have access still does, or data is at risk.

## Day 1: make sure nothing gets lost

- [ ] Start the [access list](access-inventory.md). Domain, email and code come first.
- [ ] Check renewal dates and which card pays. Fix anything due in the next 30 days.
- [ ] Download a full copy of the code, with its history.
- [ ] Confirm that a recent backup exists. If there isn't one, make one now and keep it somewhere private.
- [ ] Send the [access email](access-email.md).

## Day 2: see what you have

- [ ] Run `handover.py` and read the questions. Check the report for sensitive names before you share it.
- [ ] Write down how customers use the product, and which parts make money.
- [ ] List what's broken today, from support messages and error alerts.
- [ ] Book the [handover meeting](meeting-questions.md).

## Day 3: try to run it

- [ ] Start the project on a clean computer with test settings, never with live ones.
- [ ] Write down each step that was missing. That becomes your new setup guide.
- [ ] Run the tests and save the result, including the failures.

## Day 4: make one small, safe change

- [ ] Restore a backup to a test copy, to prove that it works.
- [ ] Change something tiny, such as a word on a page, and put it live using the normal steps.
- [ ] Undo it.

## Day 5: lock up and decide

- [ ] Check that two of your own people have full access to each account.
- [ ] List every shared password and key. Replace them one at a time, and check the app after each one. Know what uses a key before you turn it off.
- [ ] Remove old access, after you confirm that yours works and know that nothing runs on the old team's accounts.
- [ ] Start the [fix-or-rebuild worksheet](fix-or-rebuild.md).
- [ ] Run a security check, such as our [free scanner and checklist](https://github.com/slashdevhq/ai-built-app-security-audit).
- [ ] Tell the team and the customers who to contact now.

**Skip ahead to removing access** if you think someone may misuse it. Make a backup first, and talk to a lawyer about what you may do.
