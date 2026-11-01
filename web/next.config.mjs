/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  // Прод-образ без node_modules целиком: Next собирает минимальный сервер.
  output: "standalone",
};

export default nextConfig;
