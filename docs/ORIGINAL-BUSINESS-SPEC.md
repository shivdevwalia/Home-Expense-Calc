# Home Expense Calculator — Business and Feature Specification

## 1. Purpose and scope

Build a personal household expense website where an account holder records monthly expenses, manages household staff salaries, tracks staff absences and salary advances, follows unpaid obligations, and explores spending history.

This specification describes product behavior and business rules. The implementation, architecture, frameworks, hosting, and storage design are unrestricted. It is based on the features reachable in the supplied project. Section 13 identifies gaps and unusual existing behavior so a rebuild does not silently invent business rules.

The product name displayed to users is **Home Expense Calculator**. Money is displayed in Indian rupees (₹), with readable digit grouping. There is one account-holder role; there are no staff logins or shared-household roles.

## 2. Business concepts

These are information requirements, not a prescribed database design.

| Concept | Business information and meaning |
| --- | --- |
| Account | Email, password-based access, and an optional profile image. Owns its household information. |
| Category | Named expense grouping. Two categories have special behavior: **Utilities** and **Household Help**. |
| Subcategory | Named grouping belonging to one category. Under Household Help it represents a staff role. |
| Monthly expense | Account, subcategory, amount, recorded date, and accounting month/year. Represents the month's amount for that subcategory rather than a list of individual purchases. |
| Household staff member | Name, role, monthly base salary, accounting month/year, active status, and end date when removed. A lasting identity connects the same person across monthly records. |
| Absence | Staff member, calendar date, and whether the absence should reduce salary. Belongs to the account. |
| Advance | Staff member's lasting identity, amount, optional note, and date given. Represents salary already advanced. |
| Payment obligation | Account, subcategory, optional staff member, accounting month/year, amount, unpaid/paid state, and payment timestamp. Utility obligations also correspond to an expense. |
| Alert | Account-specific message and persistent dismissed state. |

All personal information and operations must be restricted to the owning account, including totals, charts, images, alerts, staff, and payment actions.

## 3. Screens and navigation

| Screen | Address | Purpose |
| --- | --- | --- |
| Login | `/` | Sign in; link to signup and password recovery. |
| Signup | `/signup` | Create an account; link back to login. |
| Forgot password | `/forgot-password` | Request a password recovery email. |
| Reset password | `/reset-password` | Set a new password using recovery access. |
| Dashboard | `/dashboard` | Alerts, current totals, spending trend, and interactive category breakdown. |
| Househelp | `/dashboard/overview` | Staff overview and selected staff member's detailed management screen. |
| Manage Expenses | `/dashboard/expenses` | Add/update monthly amounts and staff; inspect/delete monthly entries. |
| Reports | `/dashboard/reports` | Unpaid obligations, aging summaries, and historical spending drilldowns. |

Authenticated screens show the product name and navigation for Dashboard, Househelp, Manage Expenses, Reports, and Logout. Indicate the active section. Use a sidebar on wide screens and an openable, closable menu on small screens. Selecting a destination closes the mobile menu.

## 4. Accounts and profile

### 4.1 Signup and login

- Signup requires email and password. Warn when either field is missing.
- Submit signup, show progress, and display success or the authentication error. On success, navigate toward the dashboard; access still requires an authenticated session.
- Login requires email and password, warns for missing fields, shows progress, and displays authentication failures.
- Successful login displays confirmation and opens the dashboard.
- Pressing Enter in the password field submits signup or login.
- Logged-out visitors cannot access protected household screens and return to login.
- Signed-in visitors opening login, signup, or forgot-password are directed to the dashboard. Recovery access must still permit a valid password reset; see section 13.
- Logout ends the session and returns to login.
- No additional name, password-confirmation field, social login, or account settings screen is present.

### 4.2 Password recovery

- Accept an email and send a recovery link opening the reset-password screen on the same website.
- A blank email does not submit. Show sending progress, errors, and confirmation to check email.
- The reset screen accepts a new password. A blank password does not submit.
- Show updating progress and success/error feedback; after success, return toward login, subject to session navigation behavior.
- Password strength and email-confirmation policy are not defined by the available product code.

### 4.3 Profile image

- Show the saved profile image, or a generic person placeholder when none exists.
- Selecting the avatar allows the user to upload an image and replace the current one.
- Show upload progress and useful failure/success feedback.
- Persist the chosen image for later visits.
- When an avatar exists, offer **Remove Avatar** and restore the placeholder after removal.
- The current project does not define a file-size limit, cropping workflow, or custom image-validation policy.

## 5. Monthly expense management

### 5.1 Common form behavior

- Show category, subcategory, and **Amount (₹)** fields.
- Offer categories and subcategories alphabetically. The subcategory list contains only children of the selected category.
- Changing category clears the selected subcategory and staff selection/new-name state.
- Category, subcategory, and amount are required. The amount control permits zero and disallows negative values.
- Show **Add Expense** for a new entry and **Update Expense** for an existing monthly expense or selected staff member.
- Successful submission gives feedback and clears the form. A failed save gives an error.
- Entry is for the current calendar month; there is no date picker or historical-month editor in this form.

### 5.2 Ordinary expenses

For any category other than Household Help:

1. Select a category and subcategory.
2. If the user already has an expense for that subcategory in the current month/year, prefill its amount and enter update mode.
3. Otherwise, allow a new monthly amount.
4. Saving a new entry records the current date and accounting period.
5. Saving an existing entry replaces the amount; it does not add to it.
6. Maintain one monthly amount per account/subcategory/month/year.

For **Utilities**, creating a monthly expense also creates an unpaid obligation for the same subcategory, period, and amount. Other ordinary categories do not create payment obligations through this workflow.

### 5.3 Household Help expenses

Selecting Household Help changes the form to staff management:

- Subcategory is the staff role.
- Show active staff for that role in the current month/year.
- Allow either selecting an existing person or entering a new person's name. These choices disable each other while populated.
- Selecting an existing person prefills their base salary; saving updates that salary.
- Adding a new person requires a name and salary amount. Multiple people may share a role.
- Reject a duplicate name among the active people listed for the selected role/current period, ignoring case and surrounding spaces.
- Create a lasting identity for a new person. Existing history with the same account, role, and exact name can reuse its identity.
- Creating a person also creates an unpaid salary obligation for the current period, initially equal to their base salary.
- The ordinary expense amount is not separately created for the same staff salary.

### 5.4 Monthly breakdown and removal

- Below the form, show current-month category totals in an expandable list.
- Expand one category at a time; clicking it again collapses it.
- Ordinary categories list subcategory names and amounts.
- Household Help lists individual staff as **Role - Name**, with base salaries.
- Each detailed entry has a delete action and success/error feedback.
- Zero-valued ordinary expenses are omitted from the positive-expense breakdown.
- Removing an ordinary expense removes the latest monthly entry for that user's subcategory. Other historical expense entries remain.
- Removing a Utilities expense also removes all unpaid obligations for that user's subcategory, including other periods. Paid obligations are retained.
- Removing a staff member deactivates the selected monthly staff record and records its end date; it does not erase the person record. Remove all payment obligations attached to that record, including paid ones. Other monthly records for the same lasting identity are not explicitly deactivated.

## 6. Household staff overview and details

### 6.1 Overview

List active Household Help staff for the current month/year, showing:

- Role and name.
- Total Salary: base monthly salary.
- Present Salary: calculated remaining salary.
- Total Absences: all recorded absences in the current month for that staff record.
- Deductible Absences: current-month absences marked for salary deduction.
- Advances: sum of advances associated with the person's lasting identity.

Click a row to open that person's details. **Back to Overview** returns to the table and reloads its values.

### 6.2 Salary calculation

Use the actual number of calendar days in the current month, including February and leap years:

```text
daily_rate = base_monthly_salary / days_in_current_month
absence_deduction = deductible_absence_count × daily_rate
remaining_salary = max(0, round(base_monthly_salary - absence_deduction - total_advances))
```

Only deductible absences reduce salary. There is no free-absence allowance or deduction threshold. Round the final remaining salary to the nearest whole rupee and clamp it to zero. Do not round the daily rate first.

Example: salary ₹9,000, a 30-day month, two deductible absences, and ₹1,000 in advances produce ₹7,400 remaining salary.

The details screen shows the person's name and role, base salary, remaining salary labeled **This Month Salary**, and total current-month absence count.

The current advance sum includes **all dates** for the lasting identity. There is no monthly reset, repayment, settlement, or carry-forward calculation; see section 13.

### 6.3 Absence calendar

- Load saved current-month absence dates and visually mark them on a navigable calendar.
- Clicking a date toggles it in the pending selection. Multiple dates may be selected.
- **Deduct Salary?** defaults to unchecked and applies to newly added absences in that confirmation batch.
- **Confirm** saves newly selected dates and removes dates that were saved but are now deselected, then reloads counts and dates.
- Unchanged saved absences retain their existing deduction flag. Changing the checkbox alone does not reclassify them.
- **Cancel** restores the last saved selection and clears the deduction checkbox.
- Clear the checkbox after confirmation as well.
- Treat each absence as a calendar day associated with the person across monthly history.
- The current calendar does not restrict navigation to the current month or block future dates. Salary counts and initially loaded selections remain current-month based.

### 6.4 Advances

- List advances with amount, note, date, and Edit/Delete actions. Show **No advances given** when empty.
- **Add Advance** opens an inline amount/note form. Disable another Add action while that form is open.
- Amount is required; note is optional. Assign today's date when saving a new advance.
- Save creates the advance, reloads the list and total, and clears/closes the form. Cancel discards pending input.
- Edit prefills amount and note. Save updates those fields without changing the original date; Cancel discards edits.
- Delete removes the advance and reloads the total.
- Adding, editing, or deleting advances changes the calculated remaining salary. Advances are not added again to expense charts.
- Additional numeric validation for advances is not specified by the existing form; see section 13.

### 6.5 Individual salary history

- Show a **Salary Chart** with a year selector.
- Available years are those with salary history for that person's lasting identity, sorted ascending; default to the latest available year.
- Display twelve monthly bars, January through December, filling missing months with zero.
- Sum recorded base salaries for the person in each month. This chart does not subtract absences or advances and does not exclude inactive historical records.
- Changing year reloads the chart; show a loading indicator while fetching.

## 7. Dashboard and expense calculations

### 7.1 Summary actions

Show **Current Month Expense**, **Total Overdue Payments**, and a **Manage Expenses** shortcut.

```text
month_total = ordinary_expense_amounts_in_period + active_staff_base_salaries_in_period
current_month_expense = round(month_total_for_current_month)
total_overdue = sum(amount of every unpaid obligation)
```

Staff salaries count as household costs, not income. Totals use base salaries, irrespective of salary deductions, advances, or whether an obligation has been marked paid. Paying an obligation reduces unpaid totals without removing the expense from spending reports.

### 7.2 Six-month spending trend and average

- Show **Last 6 Months Expenses** as a bar chart, oldest to newest, including the current month.
- Each bar uses that month's ordinary expenses plus active staff base salaries. Missing months show zero. Display rounded whole-rupee totals.
- Show **Monthly Average Expense** beside the chart. Despite its placement, its window is the current month plus the preceding two months, not six months.
- Sum those three months' ordinary expenses and active staff salaries; divide by the number of months containing qualifying records. Months with no records do not enter the denominator; a month with a zero-valued record does.
- Return zero when no months qualify. Round the average down to a whole rupee.
- Match month/year pairs correctly across December/January.

### 7.3 Current-month category drilldown

- Show a doughnut chart titled **This Month's Expenses by Category**, with category legend and total in its center.
- Group positive ordinary expenses by their parent category and add active current-month staff salaries to Household Help.
- Tooltip shows category, rupee amount, and share of the displayed total to one decimal place.
- Clicking a category slice or legend entry opens its subcategory doughnut, showing its subtotal and legend. Selecting the same category toggles it closed.
- Ordinary subcategories aggregate their expense amounts. Household Help subcategories aggregate base salaries by role.
- Subcategory tooltips show amount and percentage of that category subtotal.
- Provide a close action for the subcategory chart.

### 7.4 Staff absence trend drilldown

- Clicking a role's legend entry inside Household Help's subcategory chart opens **Absences Over Last 6 Months – [Role]**.
- Use one line per currently active staff member in that role, connected across monthly history by lasting identity.
- Show chronological month/year labels, whole-day counts, and person names in the legend/tooltips. Include zero-count months.
- Count all absences, whether deductible or not.
- Provide a close action. Selecting another category through a slice clears the deeper role selection; closing the category detail also closes the absence trend.

## 8. Alerts

Evaluate alert conditions when the dashboard loads:

1. **Spending increase:** if the previous month's total is greater than zero and the current total is strictly greater than 115% of it, show: “Your expenses this month are over 15% higher than last month.” Exactly 15% does not qualify. Use ordinary expenses plus staff salaries applicable to each period. Existing alert salary eligibility is based on the person's creation/end dates at month-end, unlike the period-based charts.
2. **Staff absences:** when an active staff record has more than two absences in the current month, show: “[Name] has been absent more than 2 days this month.” Count deductible and non-deductible absences alike.

Do not create duplicate alerts with identical text for the same account. Dismissal persists across visits, and a dismissed identical message is not recreated just because its condition remains true. Existing alerts have no month-specific identity, so an identical message can stay suppressed in later months.

Display non-dismissed alerts prominently on the dashboard, each with a close action. Hide the alert area when none exist. Remove staff-absence alerts when no active staff member with that name remains. Other alerts are not automatically cleared merely because their threshold stops being met.

## 9. Unpaid payments and aging

The UI calls unpaid obligations **Overdue Payments** even if they belong to the current month. There is no separately entered due date.

- Show summary cards for **Total Overdue Payments**, **Overdue: 0–30 Days**, and **Overdue: 30–60 Days**.
- Total includes every unpaid obligation, even one older than 60 days.
- For aging, use the first calendar day of the obligation's accounting month as its due date.

```text
days_overdue = floor((now - first_day_of_obligation_month) / one_day)
0–30 bucket: 0 <= days_overdue < 30
30–60 bucket: 30 <= days_overdue < 60
```

- Future-dated obligations do not enter those two aging buckets, although the total sums all unpaid obligations.
- Group the unpaid list by utility subcategory or **Role - Name** for staff.
- Allow one group expanded at a time. Each item shows accounting month/year, amount, and **Mark as Paid**.
- Marking paid records its payment timestamp, gives feedback, and refreshes the totals/list. The paid obligation disappears from the unpaid list.
- There is no undo payment, partial payment, bulk payment, receipt, or payment-history screen.
- Obligations initially use the full utility expense or base salary. Remaining salary is a separate calculation; absence/advance changes do not automatically alter obligation amounts in the available behavior.

## 10. Historical expense reports

- Show **Monthly Expenses Report** with a year selector and twelve monthly bars, January through December.
- Available years come from the user's expense dates and staff creation dates. Sort ascending and default to the latest year.
- Each month sums ordinary expenses and active staff base salaries recorded for that month/year; missing months show zero and totals are rounded to whole rupees.
- Clicking a monthly bar opens that month/year's category doughnut, with a total and legend.
- Clicking a category slice opens its subcategory doughnut, with a subtotal and legend. Selecting that slice again closes the deeper breakdown.
- Selecting a different month resets the selected category and subcategory breakdown.
- Allow closing the category chart and its dependent subcategory chart, or closing only the subcategory chart.
- Category/subcategory calculations use the selected historical period. Ordinary breakdown amounts must be positive. Staff breakdowns use active monthly salary records and, for subcategory detail, exclude staff ended before that period's month-end.
- Display loading feedback while report data is fetched.
- These are spending reports, not cash-flow or payroll settlement reports: payment status, advances, and absence deductions do not change reported base expenses.

## 11. Feedback and interaction requirements

- Provide clearly labeled fields, actions, selected navigation, and identifiable icon controls.
- Show progress for authentication, avatar uploads, dashboard loading, and chart/report loading.
- Give success feedback for saved expenses, salary changes, staff creation/removal, absences, advances, and paid obligations; surface failures without presenting them as successful operations.
- Preserve saved information across navigation, reloads, and later sessions.
- Layout and navigation must support desktop and mobile use; charts, legends, forms, and staff details must remain accessible on small screens.
- Persisted values must be reflected when their views reload. A rebuild may refresh them immediately after saves; stale lists in the existing project are not a separate business rule.

## 12. Acceptance examples

1. Add ₹2,000 for a non-staff subcategory, reselect it in the same month, and change it to ₹2,500. The period contains ₹2,500, not ₹4,500.
2. Add a utility expense of ₹1,200. It appears in monthly spending and creates an unpaid ₹1,200 obligation. Mark it paid: unpaid totals fall by ₹1,200 while spending remains unchanged.
3. Add two differently named people to one Household Help role. Both appear individually in expense management and Househelp; their salaries aggregate under the role in charts.
4. Try adding the same active name with different letter case/spaces to the same role. Reject it as a duplicate; an unrelated role may contain that name.
5. With salary ₹9,000 in a 30-day month, record three absences, only two deductible, and a ₹1,000 advance. Show three total absences, two deductible absences, and ₹7,400 remaining salary. Expense charts still count ₹9,000.
6. Select absence dates and Cancel: no saved changes. Confirm: only selection differences are applied. An unchanged date's deduction flag is preserved.
7. If deductions and advances exceed salary, display zero remaining salary.
8. If the three-month average window contains totals ₹10,000, no records, and ₹14,000, show an average of ₹12,000. A zero-valued record in the otherwise empty month changes the denominator to three and the average to ₹8,000.
9. With last month's eligible spending ₹10,000, ₹11,500 this month creates no increase alert; ₹11,501 does. A third staff absence triggers the absence alert; a second does not.
10. Dismiss an alert and reload: it remains dismissed. Mark an obligation paid and reload: it remains paid.
11. An unpaid obligation aged exactly 30 days belongs only to the 30–60 bucket. One aged exactly 60 days belongs to neither displayed bucket but remains in total overdue.
12. Select a report year, a month bar, and a category slice: each detail corresponds to that period and grouping. Individual salary history remains connected across the same person's monthly records.
13. Sign in with a different account: no personal data from the first account appears or can be changed.

## 13. Known gaps and behavior to keep explicit

These points must not be silently filled in with invented features. They describe uncertainty or limitations in the available project, not an architecture prescription.

- **Category catalog:** the repository does not supply the actual seeded category/subcategory catalog. Utilities and Household Help are confirmed special category names; other names and staff roles come from existing external data. A faithful catalog requires that data. No category-management interface exists.
- **Monthly recurrence:** records support monthly history, but no supplied behavior explains automatic month rollover, salary copying, or recurring utility generation. Do not assume recurring amounts are automatically generated or infer a rollover schedule.
- **Recovery navigation:** the existing forgot-password action points to `/login`, although login is implemented at `/`. Existing access rules also redirect authenticated recovery visitors away from reset-password. Reproduce the recovery feature's intent with a working login destination and usable recovery flow; these routing defects are not desired business outcomes.
- **Advances across months:** the current salary calculation subtracts all advances for the lasting person identity, without date filtering or settlement. Do not change this to current-month-only advances without an explicit product decision.
- **Obligation updates:** changing an existing ordinary expense or staff salary changes only that amount in the available behavior; it does not explicitly synchronize an existing unpaid obligation. Absences and advances also do not adjust the obligation. Consequently, obligation amounts can differ from current expense/salary values. A synchronization policy would be a new business decision.
- **Removal scope:** utility deletion removes all unpaid obligations for the subcategory; staff deactivation removes all obligations attached to that monthly staff record. These scopes are broader than deleting only a single unpaid period and are documented above deliberately.
- **Historical active status:** general expense reports exclude inactive staff salary records; individual salary history includes them. Deactivation can therefore change general totals for the affected period while the individual history remains visible.
- **Alert salary basis:** spending-increase alerts use employment dates to decide salary eligibility, while most charts use accounting month/year and active status. Their totals can disagree. No unified alternative formula is established in the project.
- **Advance validation:** current advance forms require a nonempty amount but do not define positivity, decimal precision, an upper limit, or a salary cap. A rebuild should make any additional business validation explicit.
- **Calendar period:** users can navigate/select dates outside the current month, while counts and initial saved selections use the current month. A policy for editing arbitrary historical attendance is not established.
- **Empty datasets:** zero totals are supported, but report/staff chart handling when no selectable year exists is incomplete. A rebuild should show a finished empty state instead of indefinite loading.
- **Inactive or unfinished features:** a guided-tour definition and extra helper functions exist, but no reachable guided-tour flow or standalone absence-editing screen is wired into the product. They are not additional required features.

## 14. Features outside the observed scope

No budgets, income tracking, bank connections, transaction imports, CSV/PDF exports, multi-currency conversion, shared household accounts, role administration, staff self-service, automatic salary payment, tax calculations, push/email alert delivery, search/filterable transaction ledger, or category CRUD interface is present. Do not add these merely to complete the implementation.
