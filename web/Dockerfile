# Гостевые приложения и кабинет.
# Один образ на сборку, два тонких рантайма: guest и admin.
FROM node:22-alpine AS deps

WORKDIR /app
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund

FROM node:22-alpine AS build

WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1

COPY --from=deps /app/node_modules ./node_modules
COPY web/ ./

ARG NEXT_PUBLIC_MENIO_API_URL=https://menio.kz
ENV NEXT_PUBLIC_MENIO_API_URL=$NEXT_PUBLIC_MENIO_API_URL

RUN npx next build guest && npx next build admin

# --- гость ---
FROM node:22-alpine AS guest

WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0

COPY --from=build /app/guest/.next/standalone ./
COPY --from=build /app/guest/.next/static ./guest/.next/static
COPY --from=build /app/guest/public ./guest/public

USER node
EXPOSE 3000
CMD ["node", "guest/server.js"]

# --- кабинет ---
FROM node:22-alpine AS admin

WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0

COPY --from=build /app/admin/.next/standalone ./
COPY --from=build /app/admin/.next/static ./admin/.next/static

USER node
EXPOSE 3000
CMD ["node", "admin/server.js"]
