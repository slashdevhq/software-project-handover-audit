# Suggest a change

Corrections, missed things and wrong results are all welcome.

**Never post real passwords, customer data, or details of someone else's private project.** Please don't name or criticize a previous developer or agency here either.

## Something in the guide is wrong

Open an issue that says what should change, with a link to an **official** page that says so. We don't use blog roundups as proof.

## The tool missed something, or got it wrong

Open an issue with a few lines of **made-up** files that show it, and the language or framework you use.

## Changing the code yourself

1. Change `handover.py`. Keep it to Python's standard library, read-only and offline. Git may only be used to read.
2. Add a test in `tests/test_handover.py` that fails without your change.
3. Run the tests:

   ```bash
   python3 -m unittest discover tests
   ```

4. If the sample's output changes, update it in the README. A test checks that they match.
5. Open a pull request.

Two rules we won't change: no score, and no names or emails of the people who wrote the code.
