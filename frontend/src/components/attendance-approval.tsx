import { rupees } from "@/lib/types";

export type AttendancePreview = {
  label: string;
  period?: string;
  day?: string;
  before: Record<string, unknown>;
  after: Record<string, unknown>;
};

function dateLabel(value: string, month = false) {
  return new Date(value.slice(0, 10) + "T12:00:00").toLocaleDateString(
    "en-IN",
    {
      ...(month ? {} : { day: "numeric" as const }),
      month: month ? "long" : "short",
      year: "numeric",
    },
  );
}

export function AttendanceApproval({
  kind,
  preview,
}: {
  kind: string;
  preview: AttendancePreview;
}) {
  const { before, after } = preview;
  const clear = kind === "clear_absences";
  const remove = kind === "remove_absence";
  const alreadyRecorded =
    kind === "record_absence" &&
    Boolean(
      preview.day &&
      before.saved &&
      typeof before.saved === "object" &&
      Object.prototype.hasOwnProperty.call(before.saved, preview.day),
    );
  const hasComparison = before.remaining_salary !== undefined;
  const dates = Array.isArray(after.removed_dates)
    ? after.removed_dates.map(String)
    : [];
  const title = clear
    ? `Remove all absences for ${dateLabel(preview.period!, true)}`
    : alreadyRecorded
      ? `Absence already recorded on ${dateLabel(preview.day!)}`
      : `${remove ? "Remove" : "Add"} absence on ${dateLabel(preview.day!)}`;
  const unchanged =
    hasComparison && before.remaining_salary === after.remaining_salary;
  const rows = [
    ["Absences", "absence_count", false],
    ["Salary-deductible days", "deductible_absences", false],
    ["Remaining salary", "remaining_salary", true],
  ] as const;
  function value(values: Record<string, unknown>, key: string, money: boolean) {
    const result = values[key];
    return result === undefined
      ? "Not included in this older preview"
      : money
        ? rupees(String(result))
        : String(result);
  }
  return (
    <div>
      <p className="mt-3 font-medium text-[#35513d]">{title}</p>
      {clear && (
        <p className="muted mt-2 text-sm">
          Dates to remove:{" "}
          {dates.length
            ? dates.map((d) => dateLabel(d)).join(" · ")
            : "No saved absences"}
          .
        </p>
      )}
      {!clear && !remove && (
        <p className="mt-2 text-sm">
          {alreadyRecorded
            ? "No additional absence will be added. The existing salary-deduction setting is kept."
            : after.deduct === true
              ? "This date will reduce salary."
              : "No salary deduction for this date."}
        </p>
      )}
      <div className="mt-4 overflow-x-auto [overflow-wrap:normal]">
        <table
          className="w-full text-right text-sm tabular-nums"
          aria-label={`Proposed attendance changes for ${preview.label}`}
        >
          <thead>
            <tr className="border-b border-[#dce5d2] text-xs text-[#506561]">
              <th className="py-2 pr-1 text-left">What changes</th>
              <th className="pl-2 py-2">Current</th>
              <th className="pl-2 py-2">After approval</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(([label, key, monetary]) => (
              <tr key={key} className="border-b border-[#edf0e8]">
                <th scope="row" className="py-3 pr-1 text-left font-medium">
                  {label}
                </th>
                <td className="pl-2 py-3">{value(before, key, monetary)}</td>
                <td className="pl-2 py-3 font-semibold">
                  {value(after, key, monetary)}
                  {key === "remaining_salary" && unchanged && (
                    <span className="block text-xs font-normal text-[#506561]">
                      unchanged
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {clear && (
        <p className="mt-3 text-sm">
          The removed dates will no longer count as absences or
          salary-deductible days.
        </p>
      )}
      <details className="mt-3 text-sm">
        <summary className="cursor-pointer text-[#506561]">
          Salary breakdown
        </summary>
        <div className="mt-2 grid gap-2">
          {[
            ["Base salary", "base_salary"],
            ["Absence deductions", "absence_deduction"],
            ["Advance deductions", "total_advance_deductions"],
          ].map(([label, key]) => (
            <p key={key}>
              {label}: {value(before, key, true)} → {value(after, key, true)}
            </p>
          ))}
        </div>
      </details>
      {after.total_advance_deductions !== undefined && (
        <p className="muted mt-3 text-sm">
          Advance deductions after approval:{" "}
          {rupees(String(after.total_advance_deductions))}. Advances are
          separate from attendance deductions.
        </p>
      )}
      {!hasComparison && (
        <p className="mt-3 text-sm text-[#794e15]">
          This older preview does not include the full salary comparison. Cancel
          and request a fresh preview to see it.
        </p>
      )}
      <p className="muted mt-3 text-sm">
        Attendance edits affect the calculated remaining salary, not existing
        payment obligations. Any separate base-salary change appears in its own
        card.
      </p>
    </div>
  );
}
