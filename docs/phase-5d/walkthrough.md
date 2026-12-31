# Owner acceptance · about 12 minutes

Use fictional information throughout. The exercise needs the README Python
environment, frontend packages, and free local ports 8015 and 5195.
Use a private browser window so the exercise has its own session cookie.
Do not use the ordinary demonstration server on 5173 for these steps.

## Start · 1 minute

From the repository root in PowerShell run

```powershell
.\backend\.venv\Scripts\python.exe backend\phase5d.py manual
```

Choose one fictional test-only password at the hidden prompt. The three
fixed usernames below use that password. Reenter the same local test value
on subsequent runs for repeatable credentials. The password is not stored
in Git. Leave the terminal open until finished. Once the local URL appears,
open [the isolated app](http://127.0.0.1:5195/).

The launcher creates 100 fresh cases in a disposable SQLite file. It does
not reset your normal workspace. The notice views simulate Wednesday's
start of shift after Tuesday intake. Other interactive actions use the
server clock, so select future dates relative to today.

## Check the workload · 2 minutes

1. Sign in as **Cedar**, the supervisor. Under Cases search for AUD-001.
   Expect Ramp 001 even though it is the oldest case.
2. In Follow-ups choose Suggestions, Fable Repairs and AUD-001. Expect
   one result for Sample Resident001. In Messages inspect Assignments
   for urgent cases needing coverage. Sign out from the profile menu.

## Review off-day work · 2 minutes

3. Sign in as **Aster**, the part-time liaison. The dashboard should show
   60 assignments received outside working hours. Open Review assignments
   and acknowledge one. Check Include reviewed to see the timestamp.
4. In Follow-ups filter by AUD-001. Edit the document request to
   “Collect fictional proof”, choose tomorrow and approve. Expect a task
   link and an outstanding inquiry. Check Tasks for the new item.
   The other agency reminders should still be present.

## Correct an inquiry and decide closure · 4 minutes

5. Under Constituents register Juniper Sample with preferred language
   English. Create a case called Garden access, category Demo maintenance,
   with a short fictional description. Choose Fable Repairs as lead and
   Assign to me with reason “Intake”. Open the case.
6. In Mail choose New message and New agency inquiry. Select Fable Repairs,
   enter desk@fable.test, subject “Gate inspection” and message “Please
   inspect the gate.” Send locally. For this isolated test only, confirm
   the wrong case AUD-002. Before adding a reply choose Correct link,
   select Garden access, explain the error and move the logged message.
   Verify both entries in Link history and the correct case title.
7. Simulate an incoming reply saying “Gate repaired.” Follow the review
   link, choose Agency reports resolution and record the response. The
   case should stay open. Enter an assessment and accept the resolution.
   Follow the case link and close it with a reason, outcome and evidence
   note. Check the logged correspondence and status history.

## Cover and return · 3 minutes

8. Find AUD-001, open Discuss case and send a linked message asking for
   inspection coverage. Choose Create action on your new message,
   Temporary coverage, **Beech**, a return time tomorrow and a short
   summary. Check the prefilled correspondence, obligations and deadlines.
   Confirm the handoff. Aster should lose access. Sign out.
9. Sign in as **Beech**, the full-time liaison. Review assignments,
   locate AUD-001, acknowledge it and verify the task, its deadline and
   the inquiry under Follow-ups. Return through Messages and confirm
   return to the previous owner. Beech should lose access.
10. Sign back in as Aster. Verify the case, task and original reminder
    deadline. In the terminal press Enter to stop the isolated servers
    and discard the exercise database.

Record any discrepancy by step number and fictional case ID. The automated
Edge suite verifies the component workflows. This timed manual sequence
is provided for owner acceptance and has not been timed with a human user.

