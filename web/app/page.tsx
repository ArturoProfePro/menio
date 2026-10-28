export default function Home() {
  const version = process.env.MENIO_VERSION ?? "0.1.0";

  return (
    <main>
      <h1>menio</h1>
      <p>Каркас гостевого приложения и кабинета. Задачи — в plan/backlog.yaml.</p>
      <p>версия {version}</p>
    </main>
  );
}
