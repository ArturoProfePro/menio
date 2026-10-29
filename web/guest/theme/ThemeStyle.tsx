import { themeToCss, type Theme } from "../../packages/ui/tokens";
import { BASE_CSS } from "./base.css";

/**
 * Серверный <style> в <head>: CSS-переменные и базовые правила приходят в
 * первом HTML-ответе, поэтому клиентскому JS нечего применять и FOUC не
 * возникает.
 */
export function ThemeStyle({ theme }: { theme: Theme }) {
  return <style>{`${themeToCss(theme)}\n${BASE_CSS}`}</style>;
}
