import { Link } from "react-router-dom";

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen bg-primary text-[#e8eaed]">
      <header className="border-b border-white/10 bg-card/80 backdrop-blur sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-4 py-4 flex items-center justify-between">
          <Link to="/" className="text-xl font-bold tracking-tight">
            <span className="text-accent-blue">US</span> Stock Screener
          </Link>
          <nav className="flex gap-6 text-sm">
            <Link to="/" className="text-muted hover:text-white transition">搜尋</Link>
            <Link to="/screener/buy_now" className="text-accent-green hover:opacity-80 transition">可買入</Link>
            <Link to="/screener/watch" className="text-accent-amber hover:opacity-80 transition">即將買入</Link>
            <Link to="/screener/all" className="text-muted hover:text-white transition">全部</Link>
          </nav>
        </div>
      </header>
      <main className="max-w-6xl mx-auto px-4 py-8">{children}</main>
      <footer className="border-t border-white/10 py-6 text-center text-xs text-muted">
        資料僅供研究參考，不構成投資建議
      </footer>
    </div>
  );
}