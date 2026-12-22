# Weak points found, and what changed

"Tested" means the fault was reproduced on the old code. "Read" means it was found by reading the code.

## Security

| Weak point | Found by | Now |
| --- | --- | --- |
| A made-up Google token signed into any account if you knew its email | Tested | Google's signature is verified |
| Study plans could be read and deleted without signing in | Tested | Every private route checks the learner and the owner |
| Login secret had a public default, and logins never expired | Read | The server refuses to start without a strong secret. Logins last 30 days and can be ended on all devices. |
| Unlimited password guesses, uploads and AI use | Read | Limits per learner and address, kept in Redis |
| Correct answers were sent to the browser before the learner answered, and a quiz could be resubmitted for coins | Read | Answers stay on the server. A quiz pays once. |
| Cached AI chat replies were committed to this public repository | Tested | Removed and ignored. They are still in the Git history. |

## Accuracy

| Weak point | Found by | Now |
| --- | --- | --- |
| A biology syllabus became a plan about "Sets and Relations" | Tested | Topics come from the learner's own material |
| No upload gave every learner data-structures topics | Tested | The plan follows the course name |
| Short topics such as "SQL" and "DNA" were dropped | Tested | Kept |
| Option D was right in only 20 of 264 cached AI questions, so guessing paid | Tested | The server shuffles options |
| Nobody checked AI answers | Read | A second model solves each question and disputed ones are dropped |
| Photo questions used an AI model Groq has shut down | Groq's docs | Moved to a current model |
| A learner describing a crisis got study tips | Tested | They get a caring reply with the Tele MANAS helpline (14416) |

## Speed and cost

| Weak point | Found by | Now |
| --- | --- | --- |
| Opening some pages called the AI | Read | Pages read from the database. AI advice is cached. |
| Data lived in a local file that most hosts wipe on restart | Read | Postgres with migrations, plus Redis |
| Searching a learner's notes took 185 ms | Tested | 11 ms in the same kind of test, using a Postgres text index |

## Phone, PC and everyday use

| Weak point | Found by | Now |
| --- | --- | --- |
| No menu or sign-out on phones | Tested | Bottom bar on phones, sidebar on PC, dark mode, installable |
| "Today" followed UTC, so it was the wrong day in India until 5:30 AM | Read | Uses the learner's own time zone |
| Phone photos over 3 MB would fail | Read | Shrunk in the browser first |
| No password reset, account deletion or privacy page | Read | Added |
| Long chat replies could not be saved | Read | Fixed |

## Still open before a paid launch

- Real Groq answers, Google sign-in and reset emails need a check with live keys. Tests use stand-ins.
- Groq's free limits are small, so expect to need its paid tier with more than a handful of daily learners.
- Privacy page and terms should be reviewed by someone qualified, especially if learners are under 18.
- There is no payment system yet.
