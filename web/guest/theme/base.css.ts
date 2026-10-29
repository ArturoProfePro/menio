/**
 * Минимальные правила, которые потребляют токены темы.
 *
 * Всё приходит в первом HTML: цвета, шрифты, радиус и плотность. Клиентский JS
 * не участвует, поэтому нет ни FOUC, ни мигания темы.
 */
export const BASE_CSS = `
:root[data-density="compact"] { --space: 0.5rem; }
:root[data-density="comfortable"] { --space: 0.75rem; }
:root[data-density="spacious"] { --space: 1rem; }

*, *::before, *::after { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body {
  background: var(--color-bg);
  color: var(--color-text);
  font-family: var(--font-inter), var(--font-body), system-ui, sans-serif;
  line-height: 1.5;
}
main {
  max-width: 720px;
  margin: 0 auto;
  padding: calc(var(--space, 0.75rem) * 3);
}
header { margin-bottom: calc(var(--space, 0.75rem) * 2); }
h1, h2, h3 {
  font-family: var(--font-cormorant), var(--font-display), Georgia, serif;
  margin: 0 0 calc(var(--space, 0.75rem) * 0.5);
  line-height: 1.2;
}
h1 { color: var(--color-accent); font-size: 2.25rem; }
h2 { font-size: 1.35rem; }
p { margin: 0 0 calc(var(--space, 0.75rem) * 0.5); }
ul {
  list-style: none;
  padding: 0;
  margin: 0;
  display: grid;
  gap: var(--space, 0.75rem);
}
li {
  background: var(--color-surface);
  border-left: 3px solid var(--color-accent);
  border-radius: var(--radius-card);
  padding: calc(var(--space, 0.75rem) * 1.5);
}
a { color: var(--color-accent); }
`;
