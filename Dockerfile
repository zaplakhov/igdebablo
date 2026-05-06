# Dockerfile для Next.js Frontend
FROM node:20-alpine AS base

# Сборка приложения
FROM base AS builder
WORKDIR /app

# Сначала зависимости, чтобы Docker кэшировал npm ci отдельно от исходников
COPY package.json package-lock.json* ./
RUN npm ci --no-audit --no-fund

COPY . .
RUN mkdir -p public

# Переменные окружения для сборки
ENV NEXT_TELEMETRY_DISABLED=1

# Сборка Next.js приложения
RUN npm run build

# Production образ
FROM base AS runner
WORKDIR /app

ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1

# Создание непривилегированного пользователя
RUN addgroup --system --gid 1001 nodejs
RUN adduser --system --uid 1001 nextjs

# Копирование standalone-сборки Next.js без полного node_modules
COPY --from=builder --chown=nextjs:nodejs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/.next/static ./.next/static
COPY --from=builder --chown=nextjs:nodejs /app/public ./public

USER nextjs

EXPOSE 3000

ENV PORT=3000
ENV HOSTNAME="0.0.0.0"

# Запуск standalone server.js
CMD ["node", "server.js"]
