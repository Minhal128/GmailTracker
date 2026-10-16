import { useCallback, useEffect, useState } from "react";
import { MotionConfig } from "motion/react";
import { AlertList, ChainList, Distribution, ErrorBanner, RecentTable, Skeleton, ThreatHero, TopBar } from "./parts.jsx";

const POLL_MS = 15000;

export default function App() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [updated, setUpdated] = useState(null);

  const load = useCallback(async () => {
    try {
      const r = await fetch("/admin/data", { cache: "no-store" });
      if (r.status === 401) throw new Error("Admin login needed. Reload the page and sign in.");
      if (!r.ok) throw new Error(`The server replied ${r.status}.`);
      setData(await r.json());
      setError(null);
      setUpdated(new Date());
    } catch (e) {
      setError(e instanceof TypeError ? "Cannot reach the backend. Is it running?" : e.message);
    }
  }, []);

  useEffect(() => {
    load();
    const t = setInterval(load, POLL_MS);
    return () => clearInterval(t);
  }, [load]);

  return (
    <MotionConfig reducedMotion="user">
      <div className="min-h-[100dvh] bg-bg font-sans text-ink antialiased">
        <TopBar updated={updated} live={!error} onRefresh={load} />
        <main className="mx-auto max-w-[1400px] px-4 pb-24 md:px-8">
          {error && <ErrorBanner message={error} />}
          {data ? <Console data={data} /> : !error && <Skeleton />}
        </main>
      </div>
    </MotionConfig>
  );
}

function Console({ data }) {
  return (
    <>
      <section className="grid grid-cols-1 gap-10 border-b border-line pb-12 pt-10 md:pt-14 lg:grid-cols-12 lg:gap-16">
        <ThreatHero counts={data.counts} className="lg:col-span-7" />
        <Distribution counts={data.counts} className="lg:col-span-5" />
      </section>
      <section className="grid grid-cols-1 gap-12 pt-12 lg:grid-cols-12">
        <AlertList alerts={data.alerts} className="lg:col-span-8" />
        <ChainList chains={data.chains} className="lg:col-span-4" />
      </section>
      <RecentTable rows={data.recent} />
    </>
  );
}
