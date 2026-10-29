import type { HeroBlock } from "../schema/blocks";

export function Hero({ title, subtitle }: HeroBlock) {
  return (
    <section data-block="hero">
      <h1>{title}</h1>
      {subtitle ? <p>{subtitle}</p> : null}
    </section>
  );
}
