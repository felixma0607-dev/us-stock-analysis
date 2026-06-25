import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import type { UniverseItem } from "../types";

export default function SearchBar({
  universe,
  placeholder = "搜尋代碼或公司名...",
}: {
  universe: UniverseItem[];
  placeholder?: string;
}) {
  const [q, setQ] = useState("");
  const [results, setResults] = useState<UniverseItem[]>([]);
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    if (q.length < 1) {
      setResults([]);
      return;
    }
    const lower = q.toLowerCase();
    const matched = universe
      .filter(
        (u) =>
          u.ticker.toLowerCase().includes(lower) ||
          u.name.toLowerCase().includes(lower)
      )
      .slice(0, 8);
    setResults(matched);
    setOpen(true);
  }, [q, universe]);

  const select = (ticker: string) => {
    setQ("");
    setOpen(false);
    navigate(`/stock/${ticker}`);
  };

  return (
    <div className="relative w-full max-w-xl mx-auto">
      <input
        type="text"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        onFocus={() => q && setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 200)}
        placeholder={placeholder}
        className="w-full px-5 py-3.5 bg-elevated border border-white/10 rounded-xl text-white placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-accent-blue/50"
      />
      {open && results.length > 0 && (
        <ul className="absolute z-50 w-full mt-2 bg-card border border-white/10 rounded-xl overflow-hidden shadow-2xl">
          {results.map((r) => (
            <li key={r.ticker}>
              <button
                type="button"
                onMouseDown={() => select(r.ticker)}
                className="w-full px-4 py-3 text-left hover:bg-elevated flex justify-between items-center"
              >
                <span>
                  <strong className="text-accent-blue">{r.ticker}</strong>
                  <span className="text-muted ml-2 text-sm">{r.name}</span>
                </span>
                {r.sector && (
                  <span className="text-xs text-muted">{r.sector}</span>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}