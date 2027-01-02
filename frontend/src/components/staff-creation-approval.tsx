import { monthLabel, rupees } from "@/lib/types";
import type { AttendancePreview } from "@/components/attendance-approval";

export function StaffCreationApproval({
  preview,
}: {
  preview: AttendancePreview;
}) {
  const after = preview.after;
  return (
    <div className="mt-3 text-sm">
      <p className="font-medium">
        Add {preview.label} as {String(after.role)} for{" "}
        {monthLabel(preview.period!)}.
      </p>
      <p className="muted mt-2">
        Currently not on the active staff list for this month. Added only after
        approval.
      </p>
      <dl className="mt-4 grid grid-cols-[1fr_auto] gap-x-3 gap-y-3 border-y border-[#dce5d2] py-4 tabular-nums [&>dd]:text-right">
        <dt>Monthly base pay</dt>
        <dd className="font-semibold">
          {rupees(String(after.base_salary))} / month
        </dd>
        <dt>Calculated remaining salary</dt>
        <dd>{rupees(String(after.remaining_salary))}</dd>
        <dt>New unpaid salary obligation</dt>
        <dd>{rupees(String(after.unpaid_salary_obligation))}</dd>
      </dl>
      {after.reuses_history === true && (
        <p className="mt-3 text-[#794e15]">
          Existing history is retained. Saved attendance and all-time advances
          still apply to remaining salary.
        </p>
      )}
      <p className="muted mt-4">
        This creates a staff record, this month’s salary and an unpaid
        obligation. It does not send a payment or automatically create future
        months.
      </p>
    </div>
  );
}
