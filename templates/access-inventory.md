# Access list

Fill this in before you change anything. Copy it somewhere private first. **Never write passwords, keys or recovery codes in it.** Those belong in a password manager.

**Owner** means the account is in your company's name and one of your own email addresses can recover it. "The developer set it up for us" isn't ownership yet.

| What | Where it is (company or website) | Owner of the account | Who can get in today | Who pays, and which card | Renewal date | Recovery email and phone | Two of our people have full access? | Status |
|---|---|---|---|---|---|---|---|---|
| Domain name (registrar) | | | | | | | | |
| DNS (points the domain at your site and email) | | | | | | | | |
| Company email | | | | | | | | |
| Source code (GitHub, GitLab, Bitbucket) | | | | | | | | |
| Hosting and servers | | | | | | | | |
| Database | | | | | | | | |
| Backups | | | | | | | | |
| File storage | | | | | | | | |
| Apple App Store | | | | | | | | |
| Google Play | | | | | | | | |
| Payments | | | | | | | | |
| Email and text sending | | | | | | | | |
| Analytics and ads | | | | | | | | |
| Error alerts and monitoring | | | | | | | | |
| AI services | | | | | | | | |
| Maps, search and other paid services | | | | | | | | |
| Design files | | | | | | | | |
| Passwords shared with the old team | | | | | | | | |

**Status:** ours, asked for, stuck, or not used.

## How to find what's missing

- **Bills.** Search your card statements and email for the past 13 months, so you also catch yearly renewals.
- **The code.** `handover.py` lists settings and services named in the code. Add any that aren't in the table.
- **Email.** Search for "verify your email", "invoice", "receipt", "renewal" and "API key".
- **The domain.** Look it up at [lookup.icann.org](https://lookup.icann.org/) to see the registrar and the expiry date.
- **The old team.** Use the [access email](access-email.md).

## How to recover each one

| What | If you can't get in |
|---|---|
| Domain name | Contact the registrar as the registered owner, with proof. [ICANN says](https://www.icann.org/resources/pages/lost-domain-names) it can't transfer or return a domain to anyone |
| Source code | Ask an owner of the account to add you or transfer it. If nobody answers, look for copies on your servers and on your own team's computers |
| Hosting | Use the recovery steps of the hosting company. Have invoices and company papers ready |
| App stores | Ask the old account's holder for a transfer. See the [steps in the README](../README.md#get-access-before-anything-else) |
| Company email | Contact the email company as the domain owner. Fix the domain first, because it's often the proof they ask for |
| Payments | Contact the payment company yourself. Check that payouts go to your own bank account |
| Analytics | Ask anyone with the Administrator role to [add you as an Administrator](https://support.google.com/analytics/answer/9305788) (Google Analytics) |

**Who owns an account, the code or the design can be a legal question.** If someone disagrees or refuses, talk to a lawyer before you act. Don't log in as someone else without their permission, even if you know the password.
