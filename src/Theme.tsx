import { Moon, Sun, Monitor } from "lucide-react";
import { useSyncExternalStore } from "react";

function subscribe(fn: () => void) {
  window.addEventListener("iter-theme", fn);
  return () => window.removeEventListener("iter-theme", fn);
}
export const useTheme = () =>
  useSyncExternalStore(subscribe, () => document.documentElement.dataset.theme);
const modes = ["dark", "light", "system"];
const labels = ["Тёмная", "Светлая", "Системная"];
const icons = [Moon, Sun, Monitor];
function choose(detail: string) {
  window.dispatchEvent(new CustomEvent("iter-set-theme", { detail }));
}
export function Theme({ full = false }: { full?: boolean }) {
  const mode = useSyncExternalStore(
    subscribe,
    () => document.documentElement.dataset.mode || "dark",
  );
  const index = modes.indexOf(mode);
  const next = (index + 1) % 3;
  const Icon = icons[next];
  if (full)
    return (
      <div>
        <h3>Оформление</h3>
        <div className="theme-choices switch">
          {modes.map((item, i) => (
            <button
              key={item}
              aria-pressed={mode === item}
              onClick={() => choose(item)}
            >
              {labels[i]}
            </button>
          ))}
        </div>
      </div>
    );
  const label = labels[index] + " тема · переключить на «" + labels[next] + "»";
  return (
    <button
      className="theme"
      title={label}
      aria-label={label}
      onClick={() => choose(modes[next])}
    >
      <Icon size={22} />
    </button>
  );
}
