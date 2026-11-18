"use client";
import { ChatWorkspace } from "@/components/chat-workspace";
import { ProfileControl } from "@/components/profile-control";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  House,
  LayoutDashboard,
  Users,
  Wallet,
  ChartNoAxesCombined,
  LogOut,
  Menu,
  Plus,
  MessageCircle,
  X,
  Leaf,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { api, type AuthSession } from "@/lib/api";
import {
  type Category,
  type Expense,
  type Person,
  type Obligation,
  type Dashboard,
  type Report,
  type Slice,
  type ChartPoint,
  rupees,
  monthLabel,
} from "@/lib/types";
import {
  CategoryChart,
  SpendingChart,
  AbsenceChart,
} from "@/components/charts";
import { StaffDetails } from "@/components/staff-details";

export function Workspace() {
  const router = useRouter(),
    path = usePathname(),
    section = path.split("/")[2] || "dashboard";
  const [session, setSession] = useState<AuthSession | null>(null),
    [dashboard, setDashboard] = useState<Dashboard | null>(null),
    [catalog, setCatalog] = useState<Category[]>([]),
    [expenses, setExpenses] = useState<Expense[]>([]),
    [people, setPeople] = useState<Person[]>([]),
    [payments, setPayments] = useState<Obligation[]>([]),
    [years, setYears] = useState<number[]>([]);
  const [error, setError] = useState(""),
    [feedback, setFeedback] = useState(""),
    [busy, setBusy] = useState(false),
    [menu, setMenu] = useState(false),
    [person, setPerson] = useState<Person | null>(null),
    [cat, setCat] = useState(""),
    [sub, setSub] = useState(""),
    [staffId, setStaffId] = useState(""),
    [name, setName] = useState(""),
    [amount, setAmount] = useState(""),
    [expanded, setExpanded] = useState("");
  const [year, setYear] = useState<number>(0),
    [annual, setAnnual] = useState<ChartPoint[]>([]),
    [report, setReport] = useState<Report | null>(null),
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
  const load = useCallback(async () => {
    const [d, c, e, s, p, y] = await Promise.all([
      api<Dashboard>("/dashboard"),
      api<Category[]>("/catalog"),
      api<Expense[]>("/expenses"),
      api<Person[]>("/staff"),
      api<Obligation[]>("/obligations"),
      api<number[]>("/reports/years"),
    ]);
    setDashboard(d);
    setCatalog(c);
    setExpenses(e);
    setPeople(s);
    setPayments(p);
    setYears(y);
    setYear((v) => v || y.at(-1) || Number(d.period.slice(0, 4)));
    setPerson((old) =>
      old ? s.find((x) => x.identity === old.identity) || null : null,
    );
  }, []);
  useEffect(() => {
    api<AuthSession>("/auth/session")
      .then((s) => {
        setSession(s);
        return load();
      })
      .catch((err) => {
        if (err.message.includes("Sign in")) router.replace("/");
        else setError(err.message);
      });
  }, [load, router]);
  useEffect(() => {
    setMenu(false);
    if (section !== "overview") setPerson(null);
    setDetail(null);
    setAbsence(null);
  }, [path, section]);
  useEffect(() => {
    if (year)
      api<ChartPoint[]>(`/reports/annual?year=${year}`)
        .then(setAnnual)
        .catch((e) => setError(e.message));
  }, [year, dashboard]);
  async function mutate(endpoint: string, method: string, body?: unknown) {
    if (!session) return;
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
  async function selectCategory(
    name: string,
    period = dashboard?.period || "",
  ) {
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
    help = category?.name === "Household Help",
    selectedStaff = people.find((p) => p.id === staffId);
  function changeSub(id: string) {
    setSub(id);
    setStaffId("");
    setName("");
    setAmount(expenses.find((e) => e.subcategory_id === id)?.amount || "");
  }
  async function saveExpense(e: FormEvent) {
    e.preventDefault();
    try {
      if (help) {
        if (selectedStaff)
          await mutate(`/staff-months/${selectedStaff.id}`, "PUT", {
            salary: amount,
            version: selectedStaff.version,
          });
        else
          await mutate("/staff", "POST", {
            name,
            role_id: sub,
            salary: amount,
          });
      } else {
        const existing = expenses.find((x) => x.subcategory_id === sub);
        await mutate(`/expenses/${sub}`, "PUT", {
          amount,
          version: existing?.version,
        });
      }
      setCat("");
      setSub("");
      setAmount("");
      setName("");
      setStaffId("");
    } catch {}
  }
  useEffect(() => {
    const close = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMenu(false);
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, []);
  const navigation = [
    {
      key: "dashboard",
      label: "Dashboard",
      icon: LayoutDashboard,
      href: "/dashboard",
    },
    {
      key: "overview",
      label: "Household Help",
      icon: Users,
      href: "/dashboard/overview",
    },
    {
      key: "expenses",
      label: "Manage Expenses",
      icon: Wallet,
      href: "/dashboard/expenses",
    },
    {
      key: "reports",
      label: "Reports",
      icon: ChartNoAxesCombined,
      href: "/dashboard/reports",
    },
    {
      key: "chat",
      label: "Household Assistant",
      icon: MessageCircle,
      href: "/dashboard/chat",
    },
  ];
  if (!dashboard || !session)
    return (
      <main className="grid min-h-screen place-items-center">
        <p role="status" className="muted">
          {error || "Getting your home in order…"}
        </p>
      </main>
    );
  const title =
    section === "expenses"
      ? "Keep your month in order."
      : section === "overview"
        ? "A little help. A lot of care."
        : section === "reports"
          ? "Everything, accounted for."
          : section === "chat"
            ? "A little help with the details."
            : "A clearer picture of home.";
  const detailView = detail && (
    <section className="card mt-6">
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
      <aside
        className={`${menu ? "translate-x-0" : "-translate-x-full"} fixed inset-y-0 left-0 z-40 flex w-60 flex-col border-r border-[#e3e7dc] bg-white p-6 transition-transform lg:translate-x-0`}
      >
        <button
          className="absolute right-3 top-3 lg:hidden"
          aria-label="Close navigation"
          onClick={() => setMenu(false)}
        >
          <X size={16} />
        </button>
        <Link href="/dashboard" className="mb-12 flex items-center gap-3">
          <span className="rounded-xl bg-[#294335] p-2.5 text-white">
            <House size={22} />
          </span>
          <strong className="text-sm">
            Home Expense
            <br />
            <span className="eyebrow">Calculator</span>
          </strong>
        </Link>
        <p className="eyebrow mb-5 px-3">Your workspace</p>
        <nav className="grid gap-2">
          {navigation.map((n) => (
            <Link
              key={n.key}
              href={n.href}
              className={`flex items-center gap-3 rounded-lg px-3 py-3 text-sm ${section === n.key ? "bg-[#e9f0dc] font-semibold" : "text-[#7d8977] hover:bg-[#f4f6ef]"}`}
            >
              <n.icon size={18} />
              {n.label}
            </Link>
          ))}
        </nav>
        <div className="mt-auto">
          <div className="mb-5 rounded-xl bg-[#f4f6ed] p-5">
            <Leaf size={23} />
            <h2 className="mt-3 text-sm">A little more peace of mind.</h2>
            <p className="muted mt-2 text-xs">
              A clear picture of your home, one month at a time.
            </p>
          </div>
          <button
            className="muted flex items-center gap-3 p-3"
            onClick={() =>
              api("/auth/logout", {
                method: "POST",
                headers: { "x-csrf-token": session.csrf },
              })
                .then(() => router.replace("/"))
                .catch((e) => setError(e.message))
            }
          >
            <LogOut size={17} />
            Log out
          </button>
          <div className="mt-4 border-t border-[#e3e7dc] pt-5">
            <ProfileControl csrf={session.csrf} />
            <p className="truncate text-xs font-semibold">
              {session.user.email}
            </p>
            <p className="muted text-xs">Your personal workspace</p>
          </div>
        </div>
      </aside>
      <main className="px-5 pb-8 lg:ml-60 lg:px-10">
        <header className="flex h-20 items-center justify-between border-b border-[#e3e7dc]">
          <button
            className="lg:hidden"
            aria-label="Open navigation"
            onClick={() => setMenu((v) => !v)}
          >
            <Menu />
          </button>
          <p className="muted hidden text-xs lg:block">
            Workspace <span className="mx-3">/</span>
            {navigation.find((n) => n.key === section)?.label}
          </p>
          <span className="muted text-xs">
            <span className="mr-2 inline-block h-1.5 w-1.5 rounded-full bg-[#8fa971]" />
            Private household · V3
          </span>
        </header>
        <div className="my-8 flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="eyebrow mb-2">Your home, thoughtfully organised</p>
            <h1>{title}</h1>
            <p className="muted mt-2">
              {monthLabel(dashboard.period)} · {session.household.timezone}
            </p>
          </div>
          <Button asChild>
            <Link href="/dashboard/expenses">
              <Plus size={16} />
              Add expense
            </Link>
          </Button>
        </div>
        {error && (
          <p
            role="alert"
            className="mb-5 rounded-lg bg-red-50 p-4 text-sm text-red-800"
          >
            {error}
          </p>
        )}
        {feedback && (
          <p role="status" className="muted mb-4">
            {feedback}
          </p>
        )}
        <div className={busy ? "pointer-events-none opacity-60" : ""}>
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
              <div className="grid gap-5 md:grid-cols-3">
                <Stat
                  label="Current month expense"
                  amount={dashboard.total}
                  primary
                />
                <Stat
                  label="Total overdue payments"
                  amount={dashboard.aging.total}
                />
                <Stat
                  label="Monthly average expense"
                  amount={dashboard.average}
                  note="Last 3 months with records"
                />
              </div>
              <div className="mt-6 grid gap-6 xl:grid-cols-[1.3fr_1fr]">
                <section className="card">
                  <h2>Your spending, over time</h2>
                  <p className="muted mb-6">
                    Last 6 months · base household costs
                  </p>
                  <SpendingChart points={dashboard.trend} />
                </section>
                <section className="card">
                  <h2>Where it all goes</h2>
                  <p className="muted mb-3">Select a category to explore</p>
                  <CategoryChart
                    items={dashboard.breakdown}
                    total={dashboard.total}
                    onSelect={(name) => selectCategory(name)}
                  />
                </section>
              </div>
              {detailView}
              <section className="card mt-6">
                <h2 className="mb-5">The people who help your home</h2>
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
          {section === "expenses" && (
            <div className="grid gap-6 xl:grid-cols-2">
              <section className="card">
                <h2>
                  {help ? "Manage household help" : "Add a monthly expense"}
                </h2>
                <p className="muted mt-2">
                  One amount per subcategory, each month.
                </p>
                <form className="mt-6 grid gap-5" onSubmit={saveExpense}>
                  <div className="grid gap-4 sm:grid-cols-2">
                    <label>
                      Category
                      <select
                        value={cat}
                        onChange={(e) => {
                          setCat(e.target.value);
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
                            setAmount(
                              people.find((p) => p.id === e.target.value)
                                ?.salary || "",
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
                      type="number"
                      min="0"
                      max="1000000000"
                      step="0.01"
                      value={amount}
                      onChange={(e) => setAmount(e.target.value)}
                      required
                    />
                  </label>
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
                    Updates replace amounts. Existing payment obligations keep
                    their original values. Months do not repeat automatically.
                  </p>
                </form>
              </section>
              <section className="card">
                <h2 className="mb-4">This month, in detail</h2>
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
                        className="flex w-full justify-between py-5 text-sm"
                        onClick={() =>
                          setExpanded(expanded === c.id ? "" : c.id)
                        }
                      >
                        {c.name}
                        <strong className="ml-auto mr-3">
                          {rupees(
                            dashboard.breakdown.find((x) => x.name === c.name)
                              ?.amount || "0",
                          )}
                        </strong>
                        <span>{expanded === c.id ? "−" : "+"}</span>
                      </button>
                      {expanded === c.id && (
                        <div>
                          {c.name === "Household Help"
                            ? people.map((p) => (
                                <div
                                  key={p.id}
                                  className="flex items-center justify-between gap-3 py-3 text-xs"
                                >
                                  <span>
                                    {p.role} · {p.name}
                                  </span>
                                  <strong>{rupees(p.salary)}</strong>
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
                                    className="flex items-center justify-between gap-3 py-3 text-xs"
                                  >
                                    <span>{e.subcategory}</span>
                                    <strong>{rupees(e.amount)}</strong>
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
                    A fresh start for your month.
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
          {section === "reports" && (
            <>
              <div className="grid gap-5 md:grid-cols-3">
                <Stat
                  label="Total overdue payments"
                  amount={dashboard.aging.total}
                  primary
                />
                <Stat
                  label="Overdue: 0–30 days"
                  amount={dashboard.aging.recent}
                />
                <Stat
                  label="Overdue: 30–60 days"
                  amount={dashboard.aging.older}
                />
              </div>
              <section className="card mt-6">
                <h2 className="mb-5">Payments to take care of</h2>
                {Array.from(new Set(payments.map((p) => p.label))).map(
                  (label) => (
                    <div key={label} className="border-b border-[#e3e7dc]">
                      <button
                        className="flex w-full justify-between py-4 text-sm"
                        onClick={() =>
                          setExpanded(expanded === label ? "" : label)
                        }
                      >
                        {label}
                        <span>{expanded === label ? "−" : "+"}</span>
                      </button>
                      {expanded === label &&
                        payments
                          .filter((p) => p.label === label)
                          .map((p) => (
                            <div
                              key={p.id}
                              className="flex flex-wrap items-center gap-4 border-t border-[#eef0e8] py-4 text-xs"
                            >
                              <span>{monthLabel(p.period)}</span>
                              <strong>{rupees(p.amount)}</strong>
                              <Button
                                className="ml-auto"
                                variant="outline"
                                disabled={busy}
                                onClick={() =>
                                  mutate(`/obligations/${p.id}/pay`, "POST", {
                                    version: p.version,
                                  }).catch(() => {})
                                }
                              >
                                Mark as paid
                              </Button>
                            </div>
                          ))}
                    </div>
                  ),
                )}
                {!payments.length && (
                  <p className="muted py-10 text-center">
                    All caught up. No unpaid obligations.
                  </p>
                )}
              </section>
              <section className="card mt-6">
                <div className="mb-6 flex justify-between gap-3">
                  <div>
                    <h2>Monthly expenses report</h2>
                    <p className="muted">Select a month to explore</p>
                  </div>
                  <select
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
              <p className="muted mt-5 text-xs">
                Overdue includes this month's unpaid amounts. Paying an
                obligation does not change spending.
              </p>
            </>
          )}
          {section === "chat" && (
            <ChatWorkspace csrf={session.csrf} onChanged={load} />
          )}
        </div>
        <footer className="muted mt-10 flex justify-between border-t border-[#e3e7dc] pt-5 text-xs">
          <span>A little clarity for everyday living.</span>
          <span>Home Expense Calculator</span>
        </footer>
      </main>
    </div>
  );
}
function Stat({
  label,
  amount,
  note,
  primary = false,
}: {
  label: string;
  amount: string;
  note?: string;
  primary?: boolean;
}) {
  return (
    <section className={`card ${primary ? "bg-[#e8efd8]!" : ""}`}>
      <p className="muted text-xs">{label}</p>
      <p className="my-4 text-3xl font-semibold tracking-tight">
        {rupees(amount)}
      </p>
      <p className="muted text-xs">{note || "Your household, accounted for"}</p>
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
          <Link href="/dashboard/expenses">Add household help</Link>
        </Button>
      </div>
    );
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-xs">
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
                <strong>{p.name}</strong>
                <p className="muted text-xs">{p.role}</p>
              </td>
              <td className="p-3">{rupees(p.salary)}</td>
              <td className="p-3">{p.calculation.absences} days</td>
              <td className="p-3">{p.calculation.deductible_absences}</td>
              <td className="p-3">{rupees(p.calculation.advances)}</td>
              <td className="p-3 font-semibold">
                {rupees(p.calculation.remaining)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
