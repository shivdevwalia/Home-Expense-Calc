"use client";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  House,
  LayoutDashboard,
  Users,
  Wallet,
  ChartNoAxesCombined,
  LogOut,
  MessageCircle,
  X,
  ReceiptText,
  MoreHorizontal,
} from "lucide-react";
import { ProfileControl } from "@/components/profile-control";
import { api, type AuthSession } from "@/lib/api";
import {
  type Category,
  type Expense,
  type Person,
  type Obligation,
  type Dashboard,
  type ChartPoint,
} from "@/lib/types";

export const navigation = [
  {
    key: "dashboard",
    label: "Overview",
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
    label: "Expenses",
    icon: Wallet,
    href: "/dashboard/expenses",
  },
  {
    key: "payments",
    label: "Payments",
    icon: ReceiptText,
    href: "/dashboard/payments",
  },
  {
    key: "reports",
    label: "Reports",
    icon: ChartNoAxesCombined,
    href: "/dashboard/reports",
  },
  {
    key: "chat",
    label: "Assistant",
    icon: MessageCircle,
    href: "/dashboard/chat",
  },
];

type Records = {
  dashboard: Dashboard;
  catalog: Category[];
  expenses: Expense[];
  people: Person[];
  payments: Obligation[];
  years: number[];
};
type WorkspaceData = Records & {
  session: AuthSession;
  load: () => Promise<void>;
  shellError: string;

  person: Person | null;
  setPerson: (person: Person | null) => void;
  year: number;
  setYear: (year: number) => void;
  annual: ChartPoint[];
};
const WorkspaceContext = createContext<WorkspaceData | null>(null);
export function useWorkspace() {
  const value = useContext(WorkspaceContext);
  if (!value) throw new Error("useWorkspace needs a WorkspaceShell");
  return value;
}

// The readable half of the session cookie pair changes on every sign-in and sign-out,
// including one made in another tab.
const signInCookie = () =>
  document.cookie
    .split("; ")
    .find((c) => c.startsWith("hx_csrf="))
    ?.slice("hx_csrf=".length) || "";

const OUT_OF_DATE =
  "Could not refresh your records. What you see may be out of date. Check your connection and reload before making changes.";

/** Holds the records and sidebar across sections; each section's own state lives in Workspace. */
export function WorkspaceShell({ children }: { children: ReactNode }) {
  const router = useRouter(),
    path = usePathname(),
    section = path.split("/")[2] || "dashboard";
  const [session, setSession] = useState<AuthSession | null>(null),
    [cookie, setCookie] = useState(""),
    [records, setRecords] = useState<Records | null>(null),
    [error, setError] = useState(""),
    [menu, setMenu] = useState(false),
    [person, setPerson] = useState<Person | null>(null),
    [chosenYear, setYear] = useState(0),
    [annual, setAnnual] = useState<ChartPoint[]>([]);
  const started = useRef(0),
    applied = useRef(0);
  const year =
    chosenYear ||
    records?.years.at(-1) ||
    Number(records?.dashboard.period.slice(0, 4) || 0);
  const load = useCallback(async () => {
    const ticket = ++started.current;
    const [dashboard, catalog, expenses, people, payments, years] =
      await Promise.all([
        api<Dashboard>("/dashboard"),
        api<Category[]>("/catalog"),
        api<Expense[]>("/expenses"),
        api<Person[]>("/staff"),
        api<Obligation[]>("/obligations"),
        api<number[]>("/reports/years"),
      ]);
    // A load that started later (after a save, or another switch) has newer records.
    if (ticket < applied.current) return;
    applied.current = ticket;
    if (ticket === started.current)
      setError((old) => (old === OUT_OF_DATE ? "" : old));
    setRecords({ dashboard, catalog, expenses, people, payments, years });
    setPerson((old) =>
      old ? people.find((x) => x.identity === old.identity) || null : null,
    );
  }, []);
  // Signed out, or in as someone else: these records must not be shown again.
  const signInChanged = session !== null && cookie !== signInCookie();
  useEffect(() => {
    if (!signInChanged) return;
    if (signInCookie()) location.reload();
    else router.replace("/");
  }, [signInChanged, router]);
  useEffect(() => {
    // Runs once per section visit and reads the other values as they are at that moment.
    let left = false;
    setMenu(false);
    setError("");
    if (section !== "overview") setPerson(null);
    if (chosenYear) {
      setYear(0);
      setAnnual([]);
    }
    async function refresh() {
      let ticket = 0;
      try {
        if (!session) {
          const current = signInCookie();
          const signedIn = await api<AuthSession>("/auth/session");
          setCookie(current);
          setSession(signedIn);
        }
        ticket = started.current + 1;
        await load();
      } catch (err) {
        if (left || (ticket && ticket < applied.current)) return;
        fail(err as Error);
      }
    }
    void refresh();
    return () => {
      left = true;
    };
  }, [path]);
  function fail(err: Error) {
    if (err.message.includes("Sign in")) router.replace("/");
    else setError(applied.current ? OUT_OF_DATE : err.message);
  }
  useEffect(() => {
    if (!year) return;
    let stopped = false;
    api<ChartPoint[]>(`/reports/annual?year=${year}`)
      .then((points) => {
        if (!stopped) setAnnual(points);
      })
      .catch((err) => {
        if (!stopped) fail(err);
      });
    return () => {
      stopped = true;
    };
  }, [year, records]);
  useEffect(() => {
    const close = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMenu(false);
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, []);
  if (!records || !session || signInChanged)
    return (
      <main className="grid min-h-screen place-items-center">
        <p role="status" className="muted">
          {error || "Getting your home in order…"}
        </p>
      </main>
    );
  return (
    <>
      {menu && (
        <button
          aria-label="Dismiss navigation"
          className="fixed inset-0 z-30 bg-black/35 lg:hidden"
          onClick={() => setMenu(false)}
        />
      )}
      <aside
        className={`sidebar fixed inset-y-0 left-0 z-40 flex w-60 flex-col overflow-y-auto bg-white px-4 py-6 ${menu ? "" : "invisible lg:visible"}`}
      >
        <button
          className="absolute right-3 top-3 lg:hidden"
          aria-label="Close navigation"
          onClick={() => setMenu(false)}
        >
          <X size={16} />
        </button>
        <Link href="/dashboard" className="brand">
          <span>
            <House size={23} />
          </span>
          Home Expense
        </Link>
        <nav className="mt-12 grid gap-1">
          {navigation.map((n) => (
            <Link
              key={n.key}
              href={n.href}
              aria-current={section === n.key ? "page" : undefined}
              onClick={() => setMenu(false)}
            >
              <n.icon size={19} />
              {n.label}
              {n.key === "payments" && records.payments.length > 0 && (
                <span aria-hidden className="count">
                  {records.payments.length}
                </span>
              )}
            </Link>
          ))}
        </nav>
        <div className="mt-auto pt-8">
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
          <div className="account">
            <ProfileControl csrf={session.csrf} />
            <p className="truncate text-xs font-semibold">
              {session.user.email}
            </p>
            <p className="muted text-xs">My household</p>
          </div>
        </div>
      </aside>
      <nav aria-label="Quick links" className="mobile-nav lg:hidden">
        {["dashboard", "overview", "expenses", "payments"].map((key, i) => {
          const item = navigation.find((n) => n.key === key)!;
          const Icon = item.icon;
          return (
            <Link
              href={item.href}
              key={key}
              aria-current={section === key ? "page" : undefined}
            >
              <Icon size={21} />
              {["Home", "Team", "Expenses", "Payments"][i]}
            </Link>
          );
        })}
        <button
          aria-label="Open navigation"
          aria-expanded={menu}
          onClick={() => setMenu(true)}
        >
          <MoreHorizontal size={21} />
          More
        </button>
      </nav>
      <WorkspaceContext.Provider
        value={{
          ...records,
          session,
          load,
          shellError: error,

          person,
          setPerson,
          year,
          setYear,
          annual,
        }}
      >
        {children}
      </WorkspaceContext.Provider>
    </>
  );
}
