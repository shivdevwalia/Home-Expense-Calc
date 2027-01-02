"use client";
import { useEffect, useMemo, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import {
  type Person,
  type Advance,
  type ChartPoint,
  rupees,
  monthLabel,
} from "@/lib/types";
import { SpendingChart } from "@/components/charts";

export function StaffDetails({
  person,
  csrf,
  onBack,
  onSaved,
}: {
  person: Person;
  csrf: string;
  onBack: () => void;
  onSaved: () => Promise<void>;
}) {
  const current = person.period.slice(0, 7),
    [month, setMonth] = useState(current),
    [saved, setSaved] = useState<Record<string, boolean>>({}),
    [selected, setSelected] = useState<Set<string>>(new Set()),
    [visited, setVisited] = useState<Set<string>>(new Set()),
    [deduct, setDeduct] = useState(false),
    [advances, setAdvances] = useState<Advance[]>([]),
    [history, setHistory] = useState<
      (ChartPoint & { salary: string; active: boolean })[]
    >([]),
    [year, setYear] = useState(0),
    [form, setForm] = useState(false),
    [edit, setEdit] = useState<Advance | null>(null),
    [amount, setAmount] = useState(""),
    [note, setNote] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [notice, setNotice] = useState("");
  async function loadAttendance(p: string, reset = false) {
    try {
      const records = await api<Record<string, boolean>>(
        `/staff/${person.identity}/attendance?period=${p}`,
      );
      setSaved((old) => (reset ? records : { ...old, ...records }));
      setSelected(
        (old) => new Set([...(reset ? [] : old), ...Object.keys(records)]),
      );
      setVisited((old) => new Set([...(reset ? [] : old), p]));
    } catch (e) {
      setError((e as Error).message);
    }
  }
  async function reloadAdvances() {
    setAdvances(await api<Advance[]>(`/staff/${person.identity}/advances`));
  }
  useEffect(() => {
    let stopped = false;
    Promise.all([
      api<Advance[]>(`/staff/${person.identity}/advances`),
      api<(ChartPoint & { salary: string; active: boolean })[]>(
        `/staff/${person.identity}/history`,
      ),
      api<Record<string, boolean>>(
        `/staff/${person.identity}/attendance?period=${current}`,
      ),
    ])
      .then(([a, h, dates]) => {
        if (stopped) return;
        setAdvances(a);
        setHistory(h);
        setYear(Math.max(...h.map((x) => Number(x.period.slice(0, 4)))));
        setSaved(dates);
        setSelected(new Set(Object.keys(dates)));
        setVisited(new Set([current]));
      })
      .catch((e) => setError(e.message));
    return () => {
      stopped = true;
    };
  }, [person.identity, current]);
  async function write(endpoint: string, method: string, body?: unknown) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api(endpoint, {
        method,
        headers: { "x-csrf-token": csrf },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
      // The change is saved. A failed refresh must not look like a failed save, or saving
      // again would record it twice.
      try {
        await Promise.all([onSaved(), reloadAdvances()]);
      } catch {
        setNotice(
          "Your change was saved. Reload to refresh the latest records before editing again.",
        );
        return;
      }
      setNotice("Saved successfully");
    } catch (e) {
      setError((e as Error).message);
      throw e;
    } finally {
      setBusy(false);
    }
  }
  async function attendance() {
    try {
      await write(`/staff/${person.identity}/attendance`, "PUT", {
        saved,
        selected: [...selected],
        visited_periods: [...visited].map((p) => p + "-01"),
        deduct_new: deduct,
      });
      setSaved(
        Object.fromEntries(
          [...selected].map((day) => [day, saved[day] ?? deduct]),
        ),
      );
      setDeduct(false);
    } catch {}
  }
  async function advance(e: FormEvent) {
    e.preventDefault();
    try {
      await write(
        edit ? `/advances/${edit.id}` : `/staff/${person.identity}/advances`,
        edit ? "PUT" : "POST",
        { amount, note, ...(edit ? { version: edit.version } : {}) },
      );
      setForm(false);
      setEdit(null);
      setAmount("");
      setNote("");
    } catch {}
  }
  const [y, m] = month.split("-").map(Number),
    days = new Date(y, m, 0).getDate(),
    start = (new Date(y, m - 1, 1).getDay() + 6) % 7;
  const years = [
    ...new Set(history.map((x) => Number(x.period.slice(0, 4)))),
  ].sort();
  // Reusing the element keeps typing and calendar taps from redrawing the chart.
  const salaryChart = useMemo(
    () => (
      <SpendingChart
        label="Monthly base salary"
        points={Array.from({ length: 12 }, (_, i) => {
          const period = year + "-" + String(i + 1).padStart(2, "0") + "-01";
          return {
            period,
            amount: history.find((x) => x.period === period)?.salary || "0",
          };
        })}
      />
    ),
    [year, history],
  );
  return (
    <>
      <button className="muted mb-6 underline" onClick={onBack}>
        ← Back to household help
      </button>
      <div className="mb-6">
        <h2 className="text-2xl">{person.name}</h2>
        <p className="muted mt-2">
          {person.role} · {monthLabel(person.period)}
        </p>
      </div>
      {error && (
        <p
          role="alert"
          className="mb-4 rounded-lg bg-red-50 p-4 text-sm text-red-800"
        >
          {error}
        </p>
      )}
      {notice && (
        <p className="muted mb-4" role="status">
          {notice}
        </p>
      )}
      <section className="card mb-5">
        <div className="salary">
          {[
            ["Base salary", person.salary],
            ["Absence deductions", person.calculation.deduction],
            ["All advances", person.calculation.advances],
            ["Remaining salary", person.calculation.remaining],
          ].map(([label, value]) => (
            <div key={label}>
              <p>{label}</p>
              <strong>{rupees(value)}</strong>
            </div>
          ))}
        </div>
        <p className="muted mt-4">
          {person.calculation.absences} absent ·{" "}
          {person.calculation.deductible_absences} deductible. Advances from all
          dates reduce remaining salary, rounded to the nearest rupee with a
          minimum of ₹0.
        </p>
      </section>
      <div className="grid gap-6 xl:grid-cols-2">
        <section className="card">
          <h2>Attendance calendar</h2>
          <p className="muted mt-2">
            Select absent days. Underlined days already deduct salary.
          </p>
          <label className="my-5">
            Month
            <input
              aria-label="Attendance month"
              type="month"
              value={month}
              onChange={(e) => {
                setMonth(e.target.value);
                if (!visited.has(e.target.value))
                  void loadAttendance(e.target.value);
              }}
            />
          </label>
          <div className="grid grid-cols-7 gap-1 text-center text-xs">
            {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d) => (
              <span key={d} className="muted py-2 text-xs">
                {d}
              </span>
            ))}
            {Array.from({ length: start }, (_, i) => (
              <span key={`blank-${i}`} />
            ))}
            {Array.from({ length: days }, (_, i) => {
              const day = month + "-" + String(i + 1).padStart(2, "0");
              return (
                <button
                  key={day}
                  aria-label={day}
                  aria-pressed={selected.has(day)}
                  className={`rounded-lg py-3 ${selected.has(day) ? "bg-[#e1ebcf]" : "hover:bg-[#f3f6ec]"} ${saved[day] ? "underline decoration-[#a68b51] decoration-2 underline-offset-4" : ""}`}
                  onClick={() =>
                    setSelected((old) => {
                      const copy = new Set(old);
                      if (copy.has(day)) copy.delete(day);
                      else copy.add(day);
                      return copy;
                    })
                  }
                >
                  {i + 1}
                </button>
              );
            })}
          </div>
          <label className="mt-5 flex items-center gap-3">
            <input
              className="w-auto"
              type="checkbox"
              checked={deduct}
              onChange={(e) => setDeduct(e.target.checked)}
            />
            Deduct salary for newly added absences
          </label>
          <div className="mt-5 flex gap-3">
            <Button
              variant="outline"
              disabled={busy}
              onClick={() => {
                setMonth(current);
                setDeduct(false);
                void loadAttendance(current, true);
              }}
            >
              Cancel
            </Button>
            <Button disabled={busy} onClick={attendance}>
              Confirm attendance
            </Button>
          </div>
          <p className="muted mt-4 text-xs">
            Unchanged saved days retain their deduction flags. Current salary
            counts remain based on {monthLabel(person.period)}.
          </p>
        </section>
        <section className="card">
          <div className="flex items-center justify-between gap-3">
            <div>
              <h2>Salary advances</h2>
              <p className="muted mt-2">
                {rupees(person.calculation.advances)} across all dates
              </p>
            </div>
            <Button
              variant="outline"
              disabled={form}
              onClick={() => {
                setForm(true);
                setEdit(null);
                setAmount("");
                setNote("");
              }}
            >
              Add advance
            </Button>
          </div>
          {form && (
            <form
              onSubmit={advance}
              className="mt-5 grid gap-4 rounded-xl bg-[#f3f6eb] p-4"
            >
              <h2>{edit ? "Edit advance" : "New advance"}</h2>
              <label>
                Amount (₹)
                <input
                  type="number"
                  min="0.01"
                  step="0.01"
                  max="1000000000"
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                  required
                />
              </label>
              <label>
                Note (optional)
                <input
                  maxLength={300}
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                />
              </label>
              <div className="flex gap-3">
                <Button disabled={busy}>Save advance</Button>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => {
                    setForm(false);
                    setEdit(null);
                  }}
                >
                  Cancel
                </Button>
              </div>
            </form>
          )}
          <div className="mt-5">
            {advances.map((a) => (
              <div
                key={a.id}
                className="flex flex-wrap items-center gap-3 border-b border-[#e3e7dc] py-4 text-xs"
              >
                <div className="mr-auto">
                  <strong>{rupees(a.amount)}</strong>
                  <p className="muted text-xs">
                    {a.note || "Salary advance"} · {a.date}
                  </p>
                </div>
                <button
                  className="underline"
                  onClick={() => {
                    setEdit(a);
                    setAmount(a.amount);
                    setNote(a.note);
                    setForm(true);
                  }}
                >
                  Edit
                </button>
                <button
                  className="text-red-700"
                  onClick={() => {
                    if (
                      confirm(
                        "Delete this advance? Remaining salary will be recalculated.",
                      )
                    )
                      write(
                        `/advances/${a.id}?version=${a.version}`,
                        "DELETE",
                      ).catch(() => {});
                  }}
                >
                  Delete
                </button>
              </div>
            ))}
            {!advances.length && (
              <p className="muted py-12 text-center">No advances given.</p>
            )}
          </div>
          <p className="muted mt-5 text-xs">
            All advances reduce remaining salary, including previous months. No
            automatic settlement occurs.
          </p>
        </section>
      </div>
      <section className="card mt-6">
        <div className="mb-6 flex justify-between">
          <div>
            <h2>Salary history</h2>
            <p className="muted">
              Base salaries, including inactive historical records.
            </p>
          </div>
          {years.length > 0 && (
            <select
              className="max-w-28"
              aria-label="Salary history year"
              value={year}
              onChange={(e) => setYear(Number(e.target.value))}
            >
              {years.map((y) => (
                <option key={y}>{y}</option>
              ))}
            </select>
          )}
        </div>
        {year ? (
          salaryChart
        ) : (
          <p className="muted">No salary history recorded.</p>
        )}
      </section>
    </>
  );
}
