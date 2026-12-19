<a href="https://slashdev.io/software-project-rescue"><img src="assets/banner.jpg" alt="Taking over a software project? What to check when your developer or agency leaves, with a free tool and five templates. By Slashdev" width="100%"></a>

# Software project handover checklist: how to take over from another developer or agency

**Get access first: the domain, the code, the hosting and the accounts should be in your company's name before you judge anything. Then find out what you have, make one small change safely, and only after that decide whether to fix or rebuild.** Most projects that look hopeless in the first week are missing notes and access, so check those before you blame the code.

This is for owners whose developer or agency is leaving, or has already left, and for a new CTO or team taking over. You don't need to be technical for the first half.

**What's inside:** a [free tool](handover.py) that reads the project and gives you questions for the old team, an [access list](templates/access-inventory.md), a [first-week plan](templates/first-week.md), a [fix-or-rebuild worksheet](templates/fix-or-rebuild.md), [handover meeting questions](templates/meeting-questions.md) and a [polite email](templates/access-email.md) to ask for access.

**Last checked: December 19, 2026.**

**On this page:** [Get access](#get-access-before-anything-else) · [Run the tool](#see-what-you-have-run-the-tool) · [Fix or rebuild](#fix-it-or-rebuild-it) · [Warning signs](#warning-signs) · [First week](#the-first-week) · [Questions](#common-questions)

---

## Get access before anything else

<img src="assets/how-it-works.jpg" alt="Four steps to take over a project. Get access to the domain, code and accounts. See what you have with handover.py. Make one small change and undo it. Then decide to fix, replace parts or rebuild" width="100%">

If you own the accounts, a new team can work out the rest. If you don't, even perfect code won't help you. Work from the top, because the first two are often used to recover the others.

| | Get this | Why it comes first | What to ask for |
|---|---|---|---|
| 1 | **Domain name and DNS** | It controls your website and your email | The account at the registrar (the company where the domain is registered) in your company's name |
| 2 | **Company email** | Password resets for everything else go there | An administrator account of your own |
| 3 | **Source code** | It's the product | Ownership of the account, plus a full copy with its history |
| 4 | **Hosting, database and backups** | It's the live product and your customers' data | An owner login, and the date of the last backup |
| 5 | **Payments** | It's your money | Ownership, and a check that payouts go to your bank |
| 6 | **App stores** | Only the account holder can move an app | Your own developer account, and a transfer |
| 7 | **Analytics, email sending, AI and other paid services** | They stop when someone's card stops | A list of each one, and who pays |

**Do this today:** copy the [access list](templates/access-inventory.md) to a private place, fill in what you know, and send the [access email](templates/access-email.md) for the rest.

**What the official pages say:**

- **Domain:** look yours up at [lookup.icann.org](https://lookup.icann.org/) to see the registrar. If you've lost control of it, contact the registrar quickly. ICANN, which coordinates domain names, [can't transfer or return a domain to anyone](https://www.icann.org/resources/pages/lost-domain-names).
- **GitHub:** [at least two people should be owners](https://docs.github.com/en/organizations/managing-peoples-access-to-your-organization-with-roles/maintaining-ownership-continuity-for-your-organization) of your organization. A repository can be [transferred](https://docs.github.com/en/repositories/creating-and-managing-repositories/transferring-a-repository) with its issues and history. The old owner stays on as a collaborator, and existing secrets and deploy keys stay too, so review those afterwards.
- **Apple App Store:** the old Account Holder [starts the transfer and yours accepts it](https://developer.apple.com/help/app-store-connect/transfer-an-app/overview-of-app-transfer/). The app keeps its ratings and reviews. Not every app qualifies, and apps with subscriptions, TestFlight or Xcode Cloud need extra steps first.
- **Google Play:** [users, ratings and reviews move with the app](https://support.google.com/googleplay/android-developer/answer/6230247), but earnings, payout and bulk export reports don't. Download those first. Both accounts must be active and follow Google's policies.
- **Amazon Web Services:** the main login (the root user) should use [a group email address your business manages](https://docs.aws.amazon.com/IAM/latest/UserGuide/root-user-best-practices.html), so that it doesn't leave with one person.

**Don't** remove the old team's access on the first day. Something may run on their accounts, and you'd find out when it stops. Confirm your own access, then remove theirs. The exception is when you think someone may misuse it.

**If someone refuses, or you disagree about who owns the code, ask a lawyer.** It depends on your contract and your country. This guide is general information, not legal advice.

---

## See what you have: run the tool

`handover.py` reads a project folder and tells you what's there, what isn't, and what to ask about it. You need Python 3.10 or newer, and git for the history. There's nothing else to install.

```bash
git clone https://github.com/slashdevhq/software-project-handover-audit.git
cd software-project-handover-audit
python3 handover.py path/to/the/project
```

Use a full copy of the project made with `git clone`. A ZIP download has no history, so the tool can't check people, branches or old code.

| It looks for | Why you want to know |
|---|---|
| Languages and size | Which skills you need |
| Setup instructions | Whether someone new can start |
| Lockfiles, the exact version of each package | Whether you can build the same thing twice |
| Tests, and an automated build that runs them | Whether you'd notice a mistake before customers do |
| Database migrations | Whether the database can be rebuilt from the code |
| Names of the settings the app needs | Which passwords and keys to ask for |
| Deploy files | How a change goes live |
| Outside services | Which accounts to ask about |
| Recent changes, counted by person | Whether one person holds most of the knowledge |
| Unmerged branches, old code, large files | Unfinished work, and old backups that may hold customer data |

**Safe to run on code you don't trust yet:**

- It never changes a file, goes online or runs the project's code.
- It never opens `.env` files, where live passwords are often kept. It reads setting names from the code and from example files such as `.env.example`, and throws the values away.
- It never prints the names or emails of people who wrote the code, or the names of branches. Email addresses in file names are hidden.
- It runs git only to read, with hooks, pagers and outside programs switched off.
- It won't open a git folder that points somewhere else, because that could make the report describe another project on your computer. A few normal setups do this too. A fresh `git clone` fixes it.

**The report can still be sensitive.** It shows file names, setting names and services, so share it only with people who should see them. If a file is named after a person, that name will show.

### What it prints

This is the real output for our made-up [sample project](sample-project), a small boat rental site with a made-up history. You can run it too: `python3 tests/demo.py new-folder`.

<details>
<summary><b>Show the full output</b></summary>

<!-- sample output -->
```text
Looked at 16 files and opened 14. Nothing was changed or sent anywhere.

1. Languages and size: FOUND
   - JavaScript: 6 files, 37 lines
   - Python: 1 file, 11 lines
   - SQL: 2 files, 7 lines
   Ask: Which parts are live today, and which are unfinished?

2. Setup instructions: FOUND
   - README.md: has a setup section with commands. We didn't try them
   Ask: Can someone new follow these steps on a clean computer and get it running? Please show us once.

3. Lockfiles (the exact version of each package): FOUND
   - web/package.json: package-lock.json
   Ask: Which exact versions run on the live system today?

4. Lockfiles (the exact version of each package): NOT FOUND
   - reports/requirements.txt: 2 packages with no exact version
   Ask: Which exact versions run on the live system today?

5. Tests: FOUND
   - 1 test file: web/test/price.test.js. We didn't run them
   Ask: Do the tests pass today, and what do they leave out?

6. Automated build that runs the tests: NOT FOUND
   - .github/workflows/build.yml: there's an automated build, but we didn't see a test command in it. Ask whether the tests run
   Ask: What has to pass before a change goes live, and who can skip it?

7. Database migrations (the steps that build the database): FOUND
   - 2 files in db/migrations
   Ask: Does the live database match these files, or was it also changed by hand?

8. Settings the app needs (names only): FOUND
   - Listed in .env.example: DATABASE_URL, SENDGRID_API_KEY, STRIPE_SECRET_KEY
   - Used in the code but not in an example file: PORT, RECEIPT_FROM, REPORTS_BUCKET
   Ask: Where is each live value stored, who can see it, and which ones should we replace?

9. Outside services named in the code: FOUND
   - Stripe (payments): web/package.json, setting STRIPE_SECRET_KEY
   - Amazon Web Services: reports/requirements.txt
   - SendGrid (email): web/package.json, setting SENDGRID_API_KEY
   - A database: reports/requirements.txt, web/package.json and 1 more
   Ask: Whose account is each one in, who pays for it, and what breaks if it stops?

10. Deploy files: FOUND
   - web/Dockerfile
   Ask: Please put one small change live while we watch. How do you undo it?

11. Code or files kept somewhere else: NOT FOUND
   - No linked repositories or Git LFS
   Ask: Can you give us every other code repository and file store this project needs?

12. Change history (git): FOUND
   - 10 changes on the open branch. The first was 4 years ago
   Ask: Is this the full history, or was the project moved here from somewhere else?

13. Who made the recent changes (counts only): FOUND
   - Newest change: 4 months ago
   - In the 12 months before that: 6 changes by 3 people
   - The busiest person made 4 of those 6 changes
   - 13 files changed. 10 of them were changed by the same one person and nobody else
   - 1 change by bots left out
   - This counts changes, not effort or quality. Work that was squashed into one change is credited to one person
   Ask: Who else could fix this if the person who knows it best is away?

14. Code with no change for 2 years: FOUND
   - 2 of 9 code files, oldest first: db/migrations/001_bookings.sql, web/src/old-export.js
   Ask: Which parts are finished and stable, not used any more, or hard to change?

15. Branches that were never merged: FOUND
   - 2 of 3 branches in this copy not merged into main. 1 of them had no change for 6 months
   - Work merged with 'squash' can show up here too. Branch names aren't printed, because they often include a person's name
   Ask: Is there unfinished or live work that isn't in the main branch?

16. Files over 5 MB in git, now or in the past: FOUND
   - exports/old-backup.sql (7 MB, only in the history or another branch)
   Ask: Were backups or customer data ever saved in git?

13 found, 3 not found, 0 couldn't check. This is a list of questions, not a score.
'Found' isn't always good, and 'not found' isn't always bad. Ask before you judge.
This can't see who owns your accounts, the live system, backups, bugs, or work that was never saved to git.
It doesn't check security. For that, see github.com/slashdevhq/ai-built-app-security-audit
```

</details>

**How we'd read it:** four things stand out.

1. **There are tests, but we didn't see a test command in the automated build** (5 and 6). Ask whether the tests run before a change goes live. If nobody runs them, a broken change could reach customers.
2. **Three settings are used in the code and missing from the example file** (8). Ask for those before you try to start it.
3. **One person made 4 of the 6 recent changes, and 10 of the 13 changed files were changed only by them** (13). Book time with that person first.
4. **An old backup was removed, but it's still in the history** (16). Everyone with a copy of the code has it. Ask if it held customer data.

None of this says whether the product is good or bad. It tells you what to ask.

### What the results mean

- **Found:** the tool saw it. It doesn't know if it works.
- **Not found:** it isn't there, or it's done in a way the tool doesn't know. Ask before you assume.
- **Couldn't check:** something got in the way, such as a missing history, a locked folder, or a build that calls scripts the tool doesn't follow.

**There's no score, on purpose.** A number would hide the questions that matter, and a count of changes says nothing about how good someone's work is. The count can also mislead: when work is squashed into one change, one person gets the credit for everybody's.

---

## Fix it or rebuild it?

**Fix it first in most cases. A full rebuild is often the wrong choice,** because the old code holds years of small rules that nobody wrote down, and customers get nothing new until the new version catches up. New teams tend to prefer a rebuild, partly because their own code is easier to read. Ask for facts.

There's also a middle road: keep the old system running, and replace one part at a time.

| What you see | Usually points to | Why |
|---|---|---|
| Messy code, but customers use it every day | **Fix** | Ugly and broken are different problems |
| No notes and no tests | **Fix** | You can add both, and you'd need them for a rebuild too |
| Nobody on the new team knows the language | **Fix, with help** | Finding people who know it may be easier than starting over |
| A few parts cause most of the trouble | **Replace those parts** | The rest keeps working |
| Core system works, but reports and daily tasks are painful | **Build beside it** | See [adding new tools next to an older business system](https://slashdev.io/playbooks/side-by-side-modernizing-legacy-industry-erps) |
| Framework or database no longer gets security updates | **Upgrade, or replace in parts** | It can't wait for long, but a full rebuild may take longer than an upgrade |
| Every small change breaks something far away | **Replace in parts** | Put tests around it first, so you can see what breaks |
| Nobody can get the source code back | **Rebuild** | There's nothing to fix. Save the data first |
| It's a prototype with few users and little data | **Either one** | A rebuild costs the least now |
| The business has changed, and the product solves the wrong problem | **Rebuild, smaller** | Fixing it wouldn't help your customers |

**This is our judgment, not a standard.** Real projects show several of these at once.

**Before you agree to a rebuild, ask for these three things:**

1. The result of trying to fix one real problem in the current code.
2. A list of everything the old system does, including reports and nightly jobs.
3. The plan for customers and data while both versions run, and how to go back if it fails.

The [worksheet](templates/fix-or-rebuild.md) helps you compare all three choices side by side.

---

## Warning signs

Each of these has an innocent explanation, so ask first.

| You notice | Ask | Act today if |
|---|---|---|
| The domain or code is in someone's personal account | "Can we move it to the company this week?" | The domain is about to expire |
| Nobody knows when the last backup was made | "Can you show us the latest one?" | There isn't one. Make it before any other change |
| Only one person can put a change live | "Can we watch, then do the next one?" | That person is leaving |
| The live site is different from the code | "What was changed on the server?" | You were about to put a change live. It could undo theirs |
| "It's 90% done" for months | "Can you show us the finished parts working?" | More money is due before you've seen it |
| Live passwords are in the code or in chat | "Which systems use this one?" | It's a live key. Plan to replace it, starting with payments and customer data |
| Bills go to a card you don't know | "Whose card is it, and when does it expire?" | It's for hosting or the domain |
| The history starts last week | "Can we have the original repository?" | Their access to the original is ending |

**We don't check security here.** For that, use our [security checklist and free scanner](https://github.com/slashdevhq/ai-built-app-security-audit). It was made for apps built with AI tools, and most of its checks fit any web app.

---

## The first week

| Day | Goal | Done when |
|---|---|---|
| 1 | Make sure nothing gets lost | You have the domain, a full copy of the code and a recent backup |
| 2 | See what you have | You've run the tool and booked the [handover meeting](templates/meeting-questions.md) |
| 3 | Run it on a clean computer | The missing steps are written down |
| 4 | Make one tiny change live, then undo it | You know you can fix things |
| 5 | Lock up and decide | Old passwords and keys have a replacement plan, and the worksheet is started |

The [full plan](templates/first-week.md) has a checklist for each day.

**New CTO?** Do the same week before you promise a roadmap. Ask the team what worries them, and ship something small with them. You'll learn more from that than from a code review.

---

## Common questions

**Who can take over a failing software project?**
A software company or a senior engineer who has worked on existing systems, not only new ones. Ask them to show how they'd spend the first two weeks, to put what they find in writing, and to explain when they would not rebuild. Be careful with anyone who recommends a rebuild before they've read the code. We [take over stuck projects](https://slashdev.io/software-project-rescue) ourselves, and these are fair questions to ask us too.

**Our developer left. What do we need?**
You need access to seven things: the domain, company email, source code, hosting with the database and backups, payments, app stores, and any other paid service. Start with the domain and the code. Use the [access list](templates/access-inventory.md) so you don't miss one.

**Our developer disappeared and won't answer. What now?**
Contact each company directly, starting with the domain registrar, and have invoices and company papers ready. Then look for copies of the code on your servers and on your team's computers. Don't log in with someone else's account without their permission. If you can't agree on who owns something, ask a lawyer.

**Should we fix it or rebuild it?**
Try to fix it first, unless the source code is lost or the product no longer fits your business. If a few parts cause most of the trouble, replace only those. The [table above](#fix-it-or-rebuild-it) and the [worksheet](templates/fix-or-rebuild.md) help you decide with facts.

**How long does a handover take?**
Access can take a day if everyone helps, and much longer if a registrar or app store has to check who you are. Plan one week to see what you have. Ask the old team to answer questions for a few weeks after that.

**What if we don't have the source code?**
Check your hosting account, because the server may hold a copy. For some kinds of apps, the live copy is the code itself, and for others it's a version that people can't easily work with. Save the database and files before you change anything.

**Do we own the code we paid for?**
Not always. It depends on your contract and your country's law, so read the contract and ask a lawyer. Having a copy of the code and owning it aren't the same thing.

**Should we remove the old team's access right away?**
Usually not on day one. First confirm that you can get into everything, then check that nothing runs on their accounts, and then remove them. Replace shared passwords and keys one at a time. If you think someone may misuse their access, act sooner and get advice.

**Can the tool tell us if the code is good?**
No. It tells you what's there and what to ask. Someone with experience still needs to read the code and run it.

**Is it OK to run this on someone else's project?**
Only if it's yours or you have permission to review it.

---

## How we wrote and tested this

- **Sources:** we opened the official pages linked above on December 19, 2026. The order of the steps, the fix-or-rebuild table, the warning signs and the templates are our own judgment.
- **Tests:** 62 automated tests cover the output above, odd files, files made to be slow, incomplete copies, broken dates, git folders that point to another project, and one person with two email addresses. One test puts a harmless marker program in git settings, hooks and file filters that could start a program, and checks that none of them run. Run them with `python3 -m unittest discover tests`. They leave small made-up projects in your computer's temporary files.
- **Public projects:** we ran it on 12 open-source projects, including Flask, Django, Express, Laravel's starter project and an Android app. We then read every command it took for a test run in their build files. Nine builds run tests, and it found all nine. Two call scripts it doesn't follow, so it says "couldn't check". One has no build file in a place it knows. Earlier versions got some of these wrong, and each mistake we found is now a test. It also listed made-up setting names from Flask's own tests, and services that Laravel supports but you may not use. We left those as they are, so expect some extra items.
- **What it misses:** tools and services it doesn't know, settings written in small letters, comments at the end of a line, and setup notes that aren't in English. Work merged with "squash" can look unmerged. Someone who used two different names and emails counts as two people, and people who share an email count as one.
- **The build check only reads the build file.** It knows common test commands, not all of them. It doesn't follow scripts, make targets or other build files, and it can't see tests that run inside a ready-made action, on a website or on someone's computer. So "not found" means we didn't see a test command, not that nothing is tested.
- **Package lists for Java, Android and .NET aren't read,** so those say "couldn't check".
- **Not tested:** we ran the tests on a Mac with Python 3.10, 3.12 and 3.14, and not on Windows or Linux. We haven't walked through the domain, GitHub or app store transfers for this guide. We read the official pages, so follow those when you do it.

**Found a mistake?** [Tell us](CONTRIBUTING.md).

---

## Who makes this

**[Slashdev](https://slashdev.io) is an AI-first software development company.** We take over existing projects, find out what's there, and fix, finish or replace them.

| If you need | Start here |
|---|---|
| Someone to take over a late, broken or abandoned project | [Software project rescue](https://slashdev.io/software-project-rescue) |
| A technical lead to own the decisions and the team's direction | [Outsourced CTO](https://slashdev.io/outsourced-cto) |
| To keep an older system and add new tools beside it | [How side-by-side modernization works](https://slashdev.io/playbooks/side-by-side-modernizing-legacy-industry-erps) |

Taking over a project now? **[Book a call](https://slashdev.io/book)**.

---

## License

The guide and templates are under [CC BY 4.0](LICENSE): use them anywhere, with credit and a link to Slashdev. The tool, tests and sample project are under the [MIT License](LICENSE-CODE).

Product names are trademarks of their owners. Slashdev is not affiliated with or endorsed by them.
