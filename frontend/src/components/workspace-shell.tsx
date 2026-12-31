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
  Leaf,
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
  toggleMenu: () => void;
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
      <WorkspaceContext.Provider
        value={{
          ...records,
          session,
          load,
          shellError: error,
          toggleMenu: () => setMenu((v) => !v),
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
