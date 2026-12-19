<a href="https://slashdev.io/software-project-rescue"><img src="assets/banner.jpg" alt="Taking over a software project? What to check when your developer or agency leaves, with a free tool and five templates. By Slashdev" width="100%"></a>

# Software project handover checklist: how to take over from another developer or agency

**Get access first: the domain, the code, the hosting and the accounts should be in your company's name before you judge anything. Then find out what you have, make one small change safely, and only after that decide whether to fix or rebuild.**

This is for owners whose developer or agency is leaving, or has already left, and for a new CTO or team taking over. You don't need to be technical for the first half.

**What's inside:** a [free tool](handover.py) that reads the project and gives you questions for the old team, an [access list](templates/access-inventory.md), a [first-week plan](templates/first-week.md), a [fix-or-rebuild worksheet](templates/fix-or-rebuild.md), [handover meeting questions](templates/meeting-questions.md) and a [polite email](templates/access-email.md) to ask for access.

**Last checked: December 19, 2026.**

**On this page:** [Get access](#get-access-before-anything-else) · [Run the tool](#see-what-you-have-run-the-tool) · [Fix or rebuild](#fix-it-or-rebuild-it) · [Warning signs](#warning-signs) · [First week](#the-first-week) · [Questions](#common-questions)

---

## Get access before anything else

<img src="assets/how-it-works.jpg" alt="Four steps to take over a project. Get access to the domain, code and accounts. See what you have with handover.py. Make one small change and undo it. Then decide to fix, replace parts or rebuild" width="100%">

If you own the accounts, a new team can work out the rest. Work from the top, because the first two are often used to recover the others.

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
- **GitHub:** [at least two people should be owners](https://docs.github.com/en/organizations/managing-peoples-access-to-your-organization-with-roles/maintaining-ownership-continuity-for-your-organization) of your organization. A repository can be [transferred](https://docs.github.com/en/repositories/creating-and-managing-repositories/transferring-a-repository) with its issues and history. The old owner stays on as a collaborator, and secrets and deploy keys stay too, so review those afterwards.
- **Apple App Store:** the old Account Holder [starts the transfer and yours accepts it](https://developer.apple.com/help/app-store-connect/transfer-an-app/overview-of-app-transfer/). The app keeps its ratings and reviews, but [not every app qualifies](https://developer.apple.com/help/app-store-connect/transfer-an-app/app-transfer-criteria/). Before the transfer, TestFlight testing must be turned off and Xcode Cloud data removed. Apps with auto-renewing subscriptions need an app-specific shared secret, passed to the new owner.
- **Google Play:** [users, ratings and reviews move with the app](https://support.google.com/googleplay/android-developer/answer/6230247), but earnings, payout and bulk export reports don't. Download those first.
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

It looks at:

- **Can someone new start?** Setup notes, the exact version of each package, and the names of the settings the app needs.
- **Would you notice a mistake?** Tests, and an automated build that runs them.
- **How does a change go live?** Deploy files and database migrations.
- **Who do you need to ask?** Outside services, and recent changes counted by person.
- **What's left over?** Unmerged branches, old code, and large files that may hold customer data.

**Safe to run on code you don't trust yet:**

- It never changes a file, goes online or runs the project's code.
- It never opens `.env` files, where live passwords are often kept. It reads setting names from the code and from example files such as `.env.example`, and throws the values away.
- It never prints the names or emails of people who wrote the code, or the names of branches. Email addresses in file names are hidden.
- It runs git only to read, with hooks, pagers and outside programs switched off. It won't open a git folder that points to another place on your computer. A fresh `git clone` fixes that.

**The report can still be sensitive.** It shows file names, setting names and services, so share it with care. If a file is named after a person, that name will show.

### What it prints

This is part of the [real output](assets/sample-output.txt) for our made-up [sample project](sample-project), a small boat rental site. To run it yourself: `python3 tests/demo.py new-folder`.

<!-- sample output -->
```text
5. Tests: FOUND
   - 1 test file: web/test/price.test.js. We didn't run them
   Ask: Do the tests pass today, and what do they leave out?

6. Automated build that runs the tests: NOT FOUND
   - .github/workflows/build.yml: there's an automated build, but it only has steps like install, build and lint
   Ask: What has to pass before a change goes live, and who can skip it?

8. Settings the app needs (names only): FOUND
   - Listed in .env.example: DATABASE_URL, SENDGRID_API_KEY, STRIPE_SECRET_KEY
   - Used in the code but not in an example file: PORT, RECEIPT_FROM, REPORTS_BUCKET
   Ask: Where is each live value stored, who can see it, and which ones should we replace?

13. Who made the recent changes (counts only): FOUND
   - Newest change: 4 months ago
   - In the 12 months before that: 6 changes by 3 people
   - The busiest person made 4 of those 6 changes
   - 13 files changed. 10 of them were changed by the same one person and nobody else
   - 1 change by bots left out
   - This counts changes, not effort or quality. Work that was squashed into one change is credited to one person
   Ask: Who else could fix this if the person who knows it best is away?

16. Files over 5 MB in git, now or in the past: FOUND
   - exports/old-backup.sql (7 MB, only in the history or another branch)
   Ask: Were backups or customer data ever saved in git?
```

**How we'd read it:** four things stand out.

1. **There are tests, but the automated build only has steps like install, build and lint** (5 and 6). If nobody runs them, a broken change could reach customers.
2. **Three settings are used in the code and missing from the example file** (8). Ask for those before you try to start it.
3. **One person made 4 of the 6 recent changes, and 10 of the 13 changed files were changed only by them** (13). Book time with that person first.
4. **An old backup was removed, but it's still in the history** (16). Everyone with a copy of the code has it. Ask if it held customer data.

### What the results mean

- **Found:** the tool saw it. It doesn't know if it works.
- **Not found:** it isn't there, or it's done in a way the tool doesn't know. Ask before you assume.
- **Couldn't check:** something got in the way, such as a missing history or a build that calls a script. The report says what, and what to ask.

**What it can't see:** who owns your accounts, the live system, backups, bugs, or work that was never saved to git.

**There's no score, on purpose.** A number would hide the questions that matter.

---

## Fix it or rebuild it?

**Fix it first in most cases. A full rebuild is often the wrong choice,** because the old code holds years of small rules that nobody wrote down, and customers get nothing new until the new version catches up.

There's also a middle road: keep the old system running, and replace one part at a time.

| What you see | Usually points to | Why |
|---|---|---|
| Messy code, but customers use it every day | **Fix** | Ugly and broken are different problems |
| No notes and no tests | **Fix** | You can add both, and you'd need them for a rebuild too |
| A few parts cause most of the trouble | **Replace those parts** | The rest keeps working |
| Core system works, but reports and daily tasks are painful | **Build beside it** | See [adding new tools next to an older business system](https://slashdev.io/playbooks/side-by-side-modernizing-legacy-industry-erps) |
| Framework or database no longer gets security updates | **Upgrade, or replace in parts** | It can't wait for long, but a full rebuild may take longer than an upgrade |
| Every small change breaks something far away | **Replace in parts** | Put tests around it first, so you can see what breaks |
| Nobody can get the source code back | **Rebuild** | There's nothing to fix. Save the data first |
| It's a prototype with few users and little data | **Either one** | A rebuild costs the least now |
| The business has changed, and the product solves the wrong problem | **Rebuild, smaller** | Fixing it wouldn't help your customers |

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
| Live passwords are in the code or in chat | "Which systems use this one?" | It's a live key. Plan to replace it, starting with payments and customer data |
| The history starts last week | "Can we have the original repository?" | Their access to the original is ending |

**We don't check security here.** For that, use our [security checklist and free scanner](https://github.com/slashdevhq/ai-built-app-security-audit).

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

**New CTO?** Do the same week before you promise a roadmap, and ask the team what worries them.

---

## Common questions

**Who can take over a failing software project?**
A software company or a senior engineer who has worked on existing systems, not only new ones. Ask how they'd spend the first two weeks, and when they would not rebuild. We [take over stuck projects](https://slashdev.io/software-project-rescue) ourselves, and these are fair questions to ask us too.

**Our developer left. What do we need?**
Access to seven things: the domain, company email, source code, hosting with the database and backups, payments, app stores, and any other paid service. Use the [access list](templates/access-inventory.md) so you don't miss one.

**Our developer disappeared and won't answer. What now?**
Contact each company directly, starting with the domain registrar, and have invoices and company papers ready. Then look for copies of the code on your servers and on your team's computers. Don't log in with someone else's account without their permission. If you can't agree on who owns something, ask a lawyer.

**How long does a handover take?**
Access can take a day if everyone helps, and much longer if a registrar or app store has to check who you are. Plan one week to see what you have. Ask the old team to answer questions for a few weeks after that.

**What if we don't have the source code?**
Check your hosting account, because the server may hold a copy. Save the database and files before you change anything.

**Do we own the code we paid for?**
Not always. It depends on your contract and your country's law, so read the contract and ask a lawyer.

**Can the tool tell us if the code is good?**
No. Someone with experience still needs to read the code and run it.

**Is it OK to run this on someone else's project?**
Only if it's yours or you have permission to review it.

---

## How we wrote and tested this

- **Sources:** we opened the official pages linked above on December 19, 2026. The order of the steps, the fix-or-rebuild table, the warning signs and the templates are our own judgment.
- **Tests:** 85 automated tests cover the output above, odd and slow files, broken dates, git folders that point to another project, and the 199 commands in [this list](tests/build-commands.txt), one per line. One puts a marker program in git settings, hooks and file filters, and checks that none run. Run them with `python3 -m unittest discover tests`.
- **Public projects:** we ran it on 12 open-source projects, including Django, Flask, Express and Laravel's starter project. It found the test command in four builds and showed the right line each time. For seven it said "couldn't check", and one has no build file in a place it knows. One false alarm: it listed made-up settings from Flask's own tests.
- **The build check is careful, so it often says "couldn't check".** It says "found" only for a short list of plain commands, such as `npm test` or `pytest`, alone on a line. It says "not found" only when there's no build file, or when every step is on a short list, such as install, build, lint and deploy. It takes a name like `npm run build` at its word.
- **What it misses:** tools and services it doesn't know, settings written in small letters, and setup notes that aren't in English. It doesn't read package lists for Java, Android and .NET, or the rest of a line after 2,000 characters. Work merged with "squash" can look unmerged.
- **Not tested:** we ran the tests on a Mac with Python 3.10, 3.12 and 3.14, and not on Windows or Linux. We haven't walked through a domain or app transfer for this guide.

**Found a mistake?** [Tell us](CONTRIBUTING.md).

---

## Who makes this

**[Slashdev](https://slashdev.io) is an AI-first software development company.** We take over existing projects, find out what's there, and fix, finish or replace them.

| If you need | Start here |
|---|---|
| Someone to take over a late, broken or abandoned project | [Software project rescue](https://slashdev.io/software-project-rescue) |
| A technical lead to own the decisions and the team's direction | [Outsourced CTO](https://slashdev.io/outsourced-cto) |
| To know that customers can't see each other's data in a product you took over | [Keeping each customer's data separate](https://slashdev.io/playbooks/multi-tenant-data-isolation-rls-audits-ai-saas) |
| To keep an older system and add new tools beside it | [How side-by-side modernization works](https://slashdev.io/playbooks/side-by-side-modernizing-legacy-industry-erps) |

Taking over a project now? **[Book a call](https://slashdev.io/book)**.

---

## License

The guide and templates are under [CC BY 4.0](LICENSE): use them anywhere, with credit and a link to Slashdev. The tool, tests and sample project are under the [MIT License](LICENSE-CODE).

Product names are trademarks of their owners. Slashdev is not affiliated with or endorsed by them.
