"use client";
import { ChatWorkspace } from "@/components/chat-workspace";
import { useState, useEffect, type FormEvent } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  CalendarDays,
  Plus,
  X,
  ArrowUpRight,
  ReceiptText,
  ChevronRight,
  UserPlus,
  CheckCircle2,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import {
  type Person,
  type Report,
  type Slice,
  rupees,
  monthLabel,
} from "@/lib/types";
import {
  CategoryChart,
  CategoryIcon,
  SpendingChart,
  AbsenceChart,
} from "@/components/charts";
import { StaffDetails } from "@/components/staff-details";
import { useWorkspace } from "@/components/workspace-shell";

export function Workspace() {
  const router = useRouter(),
    path = usePathname(),
    section = path.split("/")[2] || "dashboard";
  const {
    session,
    dashboard,
    catalog,
    expenses,
    people,
    payments,
    years,
    load,
    shellError,

    person,
    setPerson,
    year,
    setYear,
    annual,
  } = useWorkspace();
  const [error, setError] = useState(""),
    [feedback, setFeedback] = useState(""),
    [busy, setBusy] = useState(false),
    [cat, setCat] = useState(() =>
      section === "expenses" && location.hash === "#team"
        ? catalog.find((c) => c.name === "Household Help")?.id || ""
        : "",
    ),
    [sub, setSub] = useState(""),
    [staffId, setStaffId] = useState(""),
    [name, setName] = useState(""),
    [amount, setAmount] = useState(""),
    [original, setOriginal] = useState(""),
    [version, setVersion] = useState<number>(),
    [expanded, setExpanded] = useState("");
  const [report, setReport] = useState<Report | null>(null),
    [detail, setDetail] = useState<{
      name: string;
      period: string;
      items: Slice[];
      subtotal: string;
    } | null>(null),
    [absence, setAbsence] = useState<{
      people: string[];
      months: Record<string, string | number>[];
    } | null>(null);
  async function mutate(endpoint: string, method: string, body?: unknown) {
    setFeedback("");
    setBusy(true);
    setError("");
    try {
      await api(endpoint, {
        method,
        headers: { "x-csrf-token": session.csrf },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
      try {
        await load();
      } catch {
        setFeedback(
          "Your change was saved. Reload to refresh the latest records before editing again.",
        );
        return;
      }
      setFeedback("Saved successfully");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Please try again");
      throw e;
    } finally {
      setBusy(false);
    }
  }
  async function selectCategory(name: string, period = dashboard.period) {
    if (detail?.name === name && detail.period === period) {
      setDetail(null);
      setAbsence(null);
      return;
    }
    try {
      setDetail({
        name,
        period,
        ...(await api<{ items: Slice[]; subtotal: string }>(
          `/reports/details?category=${encodeURIComponent(name)}&period=${period.slice(0, 7)}`,
        )),
      });
      setAbsence(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }
  const category = catalog.find((c) => c.id === cat),
    help = category?.name === "Household Help";
  // Send back the version the amount came from: records can refresh while the form is open.
  function prefill(record?: {
    amount?: string;
    salary?: string;
    version: number;
  }) {
    setAmount(record?.amount || record?.salary || "");
    setOriginal(record?.amount || record?.salary || "");
    setVersion(record?.version);
  }
  function changeSub(id: string) {
    setSub(id);
    setStaffId("");
    setName("");
    prefill(expenses.find((e) => e.subcategory_id === id));
  }
  function focusAmount() {
    requestAnimationFrame(() => {
      const input = document.getElementById(
        "entry-amount",
      ) as HTMLInputElement | null;
      input?.focus();
      input?.select();
    });
  }
  async function saveExpense(e: FormEvent) {
    e.preventDefault();
    try {
      if (help) {
        if (staffId)
          await mutate(`/staff-months/${staffId}`, "PUT", {
            salary: amount,
            version,
          });
        else
          await mutate("/staff", "POST", {
            name,
            role_id: sub,
            salary: amount,
          });
      } else {
        await mutate(`/expenses/${sub}`, "PUT", { amount, version });
      }
      setCat("");
      prefill();
      setSub("");
      setAmount("");
      setName("");
      setStaffId("");
    } catch {}
  }
  const title = (
    {
      dashboard: "Overview",
      expenses: "Expenses",
      overview: "Household help",
      reports: "Reports",
      chat: "Assistant",
      payments: "Payments",
    } as Record<string, string>
  )[section];
  const payroll = (getAmount: (person: Person) => string) =>
    (
      people.reduce(
        (sum, p) => sum + Math.round(Number(getAmount(p)) * 100),
        0,
      ) / 100
    ).toFixed(2);
  const isNew =
    !people.length &&
    !expenses.length &&
    !dashboard.trend.some((point) => Number(point.amount) > 0);
  const previous = dashboard.trend.at(-2);
  const delta = Number(dashboard.total) - Number(previous?.amount);
  const [confirmPayment, setConfirmPayment] = useState("");
  useEffect(() => {
    if (detail)
      document
        .getElementById("category-detail")
        ?.scrollIntoView?.({ block: "nearest" });
  }, [detail]);
  const detailView = detail && (
    <section id="category-detail" className="card mt-6">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2>{detail.name}</h2>
          <p className="muted">{monthLabel(detail.period)}</p>
        </div>
        <Button
          variant="outline"
          aria-label="Close category"
          onClick={() => {
            setDetail(null);
            setAbsence(null);
          }}
        >
          <X size={15} />
        </Button>
      </div>
      <CategoryChart
        items={detail.items}
        total={detail.subtotal}
        onSelect={
          detail.name === "Household Help"
            ? (role) =>
                api<{
                  people: string[];
                  months: Record<string, string | number>[];
                }>(`/attendance/trend?role=${encodeURIComponent(role)}`)
                  .then(setAbsence)
                  .catch((e) => setError(e.message))
            : undefined
        }
      />
      {absence && (
        <div className="mt-6">
          <h2>Absences over the last six months</h2>
          <AbsenceChart {...absence} />
          <Button variant="outline" onClick={() => setAbsence(null)}>
            Close attendance chart
          </Button>
        </div>
      )}
    </section>
  );
  return (
    <div className="min-h-screen">
      <main className="workspace lg:ml-60">
        <header className="page-heading">
          <div>
            <p className="period" title={session.household.timezone}>
              <CalendarDays size={15} />
              {monthLabel(dashboard.period)}
            </p>
            <h1>{title}</h1>
          </div>
          {section === "overview" ? (
            <Button asChild>
              <Link href="/dashboard/expenses#team">
                <UserPlus size={17} />
                Add person
              </Link>
            </Button>
          ) : (
            section !== "expenses" &&
            section !== "chat" && (
              <Button asChild>
                <Link href="/dashboard/expenses">
                  <Plus size={18} />
                  Add expense
                </Link>
              </Button>
            )
          )}
        </header>
        {[shellError, error].filter(Boolean).map((message) => (
          <p
            key={message}
            role="alert"
            className="mb-5 rounded-lg bg-red-50 p-4 text-sm text-red-800"
          >
            {message}
          </p>
        ))}
        {feedback && (
          <p
            role="status"
            className="mb-4 rounded-xl bg-emerald-100 p-3 text-sm text-emerald-900"
          >
            {feedback}
          </p>
        )}
        <div
          className={
            (section === "dashboard" ? "home-content " : "") +
            (busy ? "pointer-events-none opacity-60" : "")
          }
        >
          {section === "dashboard" && (
            <>
              {dashboard.alerts.map((a) => (
                <div
                  key={a.id}
                  className="mb-3 flex items-center justify-between rounded-lg bg-[#f2ecd8] p-4 text-sm"
                >
                  <span>{a.text}</span>
                  <button
                    aria-label="Dismiss alert"
                    onClick={() =>
                      mutate(`/alerts/${a.id}/dismiss`, "POST").catch(() => {})
                    }
                  >
                    <X size={16} />
                  </button>
                </div>
              ))}
              <div className="summary-grid">
                <section className="hero">
                  <h2>Monthly spending</h2>
                  <strong>{rupees(dashboard.total)}</strong>
                  <p>
                    {previous && Number(previous.amount) > 0
                      ? delta === 0
                        ? "Same as last month"
                        : rupees(Math.abs(delta).toFixed(2)) +
                          (delta > 0 ? " more" : " less") +
                          " than " +
                          monthLabel(previous.period).split(" ")[0]
                      : "Expenses and base salaries"}
                  </p>
                </section>
                <Link href="/dashboard/payments" className="bills">
                  <h2>
                    <ReceiptText size={20} />
                    Unpaid bills
                    <ArrowUpRight className="ml-auto" size={20} />
                  </h2>
                  <strong>{rupees(dashboard.aging.total)}</strong>
                  <p>
                    {payments.length ? (
                      <>
                        {payments.length} pending · <u>Review payments</u>
                      </>
                    ) : (
                      "All caught up"
                    )}
                  </p>
                </Link>
              </div>
              {isNew ? (
                <section className="card mt-5">
                  <h2>Set up your first month</h2>
                  <p className="muted mt-2 mb-5">
                    Start with a regular cost like rent or electricity. Your
                    spending breakdown will appear here.
                  </p>
                  <div className="flex flex-wrap gap-3">
                    <Button asChild>
                      <Link href="/dashboard/expenses">
                        <Plus size={17} />
                        Enter a monthly cost
                      </Link>
                    </Button>
                    <Button asChild variant="outline">
                      <Link href="/dashboard/expenses#team">
                        <UserPlus size={17} />
                        Add household help
                      </Link>
                    </Button>
                  </div>
                </section>
              ) : (
                <>
                  <div className="dashboard-grid">
                    <section className="card trend">
                      <div className="section-heading">
                        <h2>Spending trend</h2>
                        <Link href="/dashboard/reports">
                          View reports <ArrowUpRight size={15} />
                        </Link>
                      </div>
                      <p className="muted mb-5 mt-1">
                        Last 6 months · 3-month average{" "}
                        <strong title="Months with entries, including this month so far">
                          {rupees(dashboard.average)}
                        </strong>
                      </p>
                      <SpendingChart points={dashboard.trend} />
                    </section>
                    <section className="card categories">
                      <h2>Spending by category</h2>
                      <CategoryChart
                        items={dashboard.breakdown}
                        total={dashboard.total}
                        onSelect={(name) => selectCategory(name)}
                      />
                    </section>
                  </div>
                  {detailView}
                  <section className="card team-panel">
                    <div className="section-heading mb-4">
                      <h2>Household team</h2>
                      <Link href="/dashboard/overview">
                        Manage <ArrowUpRight size={15} />
                      </Link>
                    </div>
                    <StaffTable
                      people={people}
                      onSelect={(p) => {
                        router.push("/dashboard/overview");
                        setPerson(p);
                      }}
                    />
                  </section>
                </>
              )}
            </>
          )}
          {section === "expenses" && (
            <div className="ledger grid items-start gap-5 xl:grid-cols-[1fr_1.1fr]">
              <section className="card">
                <h2>
                  {help ? "Manage household help" : "Add a monthly expense"}
                </h2>
                <p className="muted mt-2">
                  {help
                    ? "Choose a role to add someone or update a salary."
                    : "Enter the full amount for this month."}
                </p>
                <form className="mt-6 grid gap-5" onSubmit={saveExpense}>
                  <div className="grid gap-4 sm:grid-cols-2">
                    <label>
                      Category
                      <select
                        value={cat}
                        onChange={(e) => {
                          setCat(e.target.value);
                          prefill();
                          setSub("");
                          setStaffId("");
                          setName("");
                          setAmount("");
                        }}
                        required
                      >
                        <option value="">Choose a category</option>
                        {catalog.map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.name}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      {help ? "Staff role" : "Subcategory"}
                      <select
                        value={sub}
                        onChange={(e) => changeSub(e.target.value)}
                        required
                        disabled={!cat}
                      >
                        <option value="">Choose an item</option>
                        {category?.subcategories.map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.name}
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>
                  {help && (
                    <div className="grid gap-4 sm:grid-cols-2">
                      <label>
                        Existing person
                        <select
                          value={staffId}
                          disabled={Boolean(name)}
                          onChange={(e) => {
                            setStaffId(e.target.value);
                            prefill(
                              people.find((p) => p.id === e.target.value),
                            );
                          }}
                        >
                          <option value="">Choose a team member</option>
                          {people
                            .filter(
                              (p) =>
                                p.role ===
                                category?.subcategories.find(
                                  (s) => s.id === sub,
                                )?.name,
                            )
                            .map((p) => (
                              <option key={p.id} value={p.id}>
                                {p.name}
                              </option>
                            ))}
                        </select>
                      </label>
                      <label>
                        Or someone new
                        <input
                          value={name}
                          onChange={(e) => setName(e.target.value)}
                          disabled={Boolean(staffId)}
                          maxLength={100}
                          required={!staffId}
                        />
                      </label>
                    </div>
                  )}
                  <label>
                    {help ? "Monthly base salary" : "Amount"} (₹)
                    <input
                      id="entry-amount"
                      type="number"
                      min="0"
                      max="1000000000"
                      step="0.01"
                      value={amount}
                      onChange={(e) => setAmount(e.target.value)}
                      required
                    />
                  </label>
                  {original && (
                    <p className="rounded-xl bg-[#e7f3ed] p-3 text-sm">
                      Replacing {rupees(original)}
                      {amount && Number(amount) >= 0
                        ? " with " + rupees(amount)
                        : ""}
                      . Existing bills keep their original amount.
                    </p>
                  )}
                  <Button disabled={busy || !sub}>
                    {help
                      ? staffId
                        ? "Update salary"
                        : "Add team member"
                      : expenses.some((e) => e.subcategory_id === sub)
                        ? "Update expense"
                        : "Add expense"}
                  </Button>
                  <p className="muted text-xs">
                    Entries apply to {monthLabel(dashboard.period)} only.
                  </p>
                </form>
              </section>
              <section className="card">
                <h2 className="mb-4">Monthly ledger</h2>
                {catalog.map((c) => {
                  const entries =
                    c.name === "Household Help"
                      ? people
                      : expenses.filter(
                          (e) => e.category === c.name && Number(e.amount) > 0,
                        );
                  if (!entries.length) return null;
                  return (
                    <div
                      key={c.id}
                      className="border-b border-[#e3e7dc] last:border-0"
                    >
                      <button
                        aria-expanded={expanded === c.id}
                        className="flex w-full items-center justify-between py-4 text-sm font-medium"
                        onClick={() =>
                          setExpanded(expanded === c.id ? "" : c.id)
                        }
                      >
                        <CategoryIcon name={c.name} />
                        {c.name}
                        <strong className="ml-auto mr-3">
                          {rupees(
                            dashboard.breakdown.find((x) => x.name === c.name)
                              ?.amount || "0",
                          )}
                        </strong>
                        <ChevronRight
                          size={16}
                          className={expanded === c.id ? "rotate-90" : ""}
                        />
                      </button>
                      {expanded === c.id && (
                        <div>
                          {c.name === "Household Help"
                            ? people.map((p) => (
                                <div
                                  key={p.id}
                                  className="flex items-center justify-between flex-wrap gap-3 py-3 text-sm"
                                >
                                  <span>
                                    {p.role} · {p.name}
                                  </span>
                                  <strong className="ml-auto">
                                    {rupees(p.salary)}
                                  </strong>
                                  <button
                                    className="edit"
                                    onClick={() => {
                                      setCat(c.id);
                                      setSub(
                                        c.subcategories.find(
                                          (r) => r.name === p.role,
                                        )?.id || "",
                                      );
                                      setName("");
                                      setStaffId(p.id);
                                      prefill(p);
                                      focusAmount();
                                    }}
                                  >
                                    Edit
                                  </button>
                                  <button
                                    className="text-red-700"
                                    onClick={() => {
                                      if (
                                        confirm(
                                          "Deactivate this monthly staff record and remove all its obligations, including paid ones? History is retained.",
                                        )
                                      )
                                        mutate(
                                          `/staff-months/${p.id}?version=${p.version}&confirm_scope=true`,
                                          "DELETE",
                                        ).catch(() => {});
                                    }}
                                  >
                                    Remove
                                  </button>
                                </div>
                              ))
                            : expenses
                                .filter(
                                  (e) =>
                                    e.category === c.name &&
                                    Number(e.amount) > 0,
                                )
                                .map((e) => (
                                  <div
                                    key={e.id}
                                    className="flex items-center justify-between flex-wrap gap-3 py-3 text-sm"
                                  >
                                    <span>{e.subcategory}</span>
                                    <strong className="ml-auto">
                                      {rupees(e.amount)}
                                    </strong>
                                    <button
                                      className="edit"
                                      onClick={() => {
                                        setCat(c.id);
                                        changeSub(e.subcategory_id);
                                        focusAmount();
                                      }}
                                    >
                                      Edit
                                    </button>
                                    <button
                                      className="text-red-700"
                                      onClick={() => {
                                        if (
                                          confirm(
                                            c.name === "Utilities"
                                              ? "Delete this expense and all unpaid obligations for this utility across all months? Paid obligations remain."
                                              : "Delete this month's expense?",
                                          )
                                        )
                                          mutate(
                                            `/expenses/${e.id}?version=${e.version}&confirm_scope=true`,
                                            "DELETE",
                                          ).catch(() => {});
                                      }}
                                    >
                                      Delete
                                    </button>
                                  </div>
                                ))}
                        </div>
                      )}
                    </div>
                  );
                })}
                {!expenses.length && !people.length && (
                  <p className="muted py-12 text-center">
                    No expenses yet for {monthLabel(dashboard.period)}.
                  </p>
                )}
              </section>
            </div>
          )}
          {section === "overview" &&
            (person ? (
              <StaffDetails
                person={person}
                csrf={session.csrf}
                onBack={() => setPerson(null)}
                onSaved={load}
              />
            ) : (
              <>
                {people.length > 0 && (
                  <div className="stats mb-5">
                    <Stat
                      label="Base salaries"
                      amount={payroll((p) => p.salary)}
                    />
                    <Stat
                      label="Advances · all dates"
                      amount={payroll((p) => p.calculation.advances)}
                    />
                    <Stat
                      primary
                      label="Remaining salaries"
                      amount={payroll((p) => p.calculation.remaining)}
                    />
                  </div>
                )}
                <div className="card mb-6">
                  <h2>Your household team</h2>
                  <p className="muted mb-6">
                    Select a person to manage attendance, advances and salary
                    history.
                  </p>
                  <StaffTable people={people} onSelect={setPerson} />
                </div>
                <p className="muted">
                  Base salaries remain separate from remaining salaries and
                  unpaid obligations.
                </p>
              </>
            ))}
          {section === "payments" && (
            <>
              <div className="stats">
                <Stat
                  label="Total unpaid"
                  amount={dashboard.aging.total}
                  primary
                />
                <Stat label="0–29 days" amount={dashboard.aging.recent} />
                <Stat label="30–59 days" amount={dashboard.aging.older} />
              </div>
              <section className="card mt-6">
                <h2>Unpaid bills & salaries</h2>
                <p className="muted mt-2 mb-4">
                  Includes this month and older bills, even those over 59 days.
                  Age starts on the first of the billing month. Recording a
                  payment leaves spending unchanged.
                </p>
                {payments.map((p) => (
                  <div key={p.id} className="payment-row">
                    <div>
                      <strong>{p.label}</strong>
                      <p className="muted">{monthLabel(p.period)}</p>
                    </div>
                    <strong className="ml-auto">{rupees(p.amount)}</strong>
                    {confirmPayment === p.id ? (
                      <div className="basis-full rounded-xl bg-amber-50 p-4">
                        <p className="mb-3">
                          Mark {rupees(p.amount)} as paid for {p.label}? This
                          records a payment and cannot be undone here.
                        </p>
                        <Button
                          disabled={busy}
                          onClick={() =>
                            mutate(`/obligations/${p.id}/pay`, "POST", {
                              version: p.version,
                            })
                              .then(() => setConfirmPayment(""))
                              .catch(() => {})
                          }
                        >
                          <CheckCircle2 size={16} />
                          Confirm payment
                        </Button>
                        <Button
                          variant="outline"
                          className="ml-2"
                          onClick={() => setConfirmPayment("")}
                        >
                          Cancel
                        </Button>
                      </div>
                    ) : (
                      <Button
                        variant="outline"
                        onClick={() => setConfirmPayment(p.id)}
                      >
                        Mark as paid
                      </Button>
                    )}
                  </div>
                ))}
                {!payments.length && (
                  <p className="muted py-10 text-center">
                    All caught up. No unpaid obligations.
                  </p>
                )}
              </section>
            </>
          )}
          {section === "reports" && (
            <>
              <section className="card">
                <div className="mb-6 flex justify-between gap-3">
                  <div>
                    <h2>Monthly expenses report</h2>
                    <p className="muted">Select a month to explore</p>
                  </div>
                  <select
                    aria-label="Report year"
                    className="max-w-28"
                    value={year}
                    onChange={(e) => {
                      setYear(Number(e.target.value));
                      setReport(null);
                      setDetail(null);
                    }}
                  >
                    {(years.length ? years : [year]).map((y) => (
                      <option key={y}>{y}</option>
                    ))}
                  </select>
                </div>
                <SpendingChart
                  points={annual}
                  onSelect={(p) => {
                    setDetail(null);
                    api<Report>(`/reports?period=${p.slice(0, 7)}`)
                      .then(setReport)
                      .catch((e) => setError(e.message));
                  }}
                />
              </section>
              {report && (
                <section className="card mt-6">
                  <div className="mb-4 flex justify-between">
                    <h2>
                      {monthLabel(report.period)} · {rupees(report.total)}
                    </h2>
                    <button
                      aria-label="Close month"
                      onClick={() => {
                        setReport(null);
                        setDetail(null);
                      }}
                    >
                      <X />
                    </button>
                  </div>
                  <CategoryChart
                    items={report.categories}
                    total={report.total}
                    onSelect={(name) => selectCategory(name, report.period)}
                  />
                </section>
              )}
              {detailView}
            </>
          )}
          {section === "chat" && (
            <ChatWorkspace csrf={session.csrf} onChanged={load} />
          )}
        </div>
      </main>
    </div>
  );
}
function Stat({
  label,
  amount,
  primary = false,
}: {
  label: string;
  amount: string;
  primary?: boolean;
}) {
  return (
    <section className={primary ? "card highlight" : "card"}>
      <p>{label}</p>
      <strong>{rupees(amount)}</strong>
    </section>
  );
}
function StaffTable({
  people,
  onSelect,
}: {
  people: Person[];
  onSelect: (p: Person) => void;
}) {
  if (!people.length)
    return (
      <div className="py-8 text-center">
        <p className="muted mb-5">
          Add household help to manage salaries, attendance and advances.
        </p>
        <Button asChild variant="outline">
          <Link href="/dashboard/expenses#team">Add household help</Link>
        </Button>
      </div>
    );
  return (
    <div className="overflow-x-auto">
      <table className="staff-table w-full text-left text-sm">
        <thead className="text-[#8b9780]">
          <tr>
            {[
              "TEAM MEMBER",
              "BASE SALARY",
              "ABSENCES",
              "DEDUCTIBLE",
              "ADVANCES",
              "REMAINING",
            ].map((x) => (
              <th key={x} className="whitespace-nowrap p-3 font-normal">
                {x}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {people.map((p) => (
            <tr
              key={p.id}
              className="cursor-pointer border-t border-[#edf0e7] hover:bg-[#f7f9f2]"
              onClick={() => onSelect(p)}
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  onSelect(p);
                }
              }}
            >
              <td className="whitespace-nowrap p-3">
                <span className="avatar" aria-hidden>
                  {p.name
                    .split(" ")
                    .slice(0, 2)
                    .map((x) => x[0])
                    .join("")}
                </span>
                <strong>{p.name}</strong>
                <p className="muted text-xs">{p.role}</p>
              </td>
              <td className="p-3">{rupees(p.salary)}</td>
              <td className="p-3">
                {p.calculation.absences}{" "}
                {p.calculation.absences === 1 ? "day" : "days"}
              </td>
              <td className="p-3">{p.calculation.deductible_absences}</td>
              <td className="p-3">{rupees(p.calculation.advances)}</td>
              <td className="p-3 font-semibold">
                <span className="sr-only">Remaining</span>
                {rupees(p.calculation.remaining)}
                <ChevronRight className="ml-2 inline max-lg:hidden" size={16} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
