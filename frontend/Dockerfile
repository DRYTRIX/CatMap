# ---- Build stage ----
FROM node:26-alpine AS build
WORKDIR /app

COPY package.json package-lock.json* ./
RUN npm install

COPY . .
# Vite bakes VITE_* at build time; runtime env-config.js is the source of truth in Docker.
ARG VITE_API_BASE=""
ARG VITE_GA_MEASUREMENT_ID=""
ARG VITE_SENTRY_DSN=""
ARG VITE_GOOGLE_CLIENT_ID=""
ENV VITE_API_BASE=$VITE_API_BASE
ENV VITE_GA_MEASUREMENT_ID=$VITE_GA_MEASUREMENT_ID
ENV VITE_SENTRY_DSN=$VITE_SENTRY_DSN
ENV VITE_GOOGLE_CLIENT_ID=$VITE_GOOGLE_CLIENT_ID
RUN npm run build

# ---- Serve stage ----
FROM nginx:alpine
COPY nginx.conf /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html

# Render provides $PORT; default to 80 locally. nginx templating substitutes these.
ENV PORT=80 \
    BACKEND_URL=http://localhost:8000 \
    BACKEND_HOST=localhost \
    VITE_GA_MEASUREMENT_ID="" \
    VITE_SENTRY_DSN="" \
    UMAMI_WEBSITE_ID="" \
    UMAMI_SCRIPT_URL="https://ops.tail3f8cc5.ts.net:10000/script.js" \
    UMAMI_ORIGIN="https://ops.tail3f8cc5.ts.net:10000" \
    UMAMI_DOMAINS="catmap.drytrix.com" \
    TESTER_GROUP_URL=""
EXPOSE 80
# env-config.js carries the runtime settings to the browser; UMAMI_ORIGIN goes into the CSP.
CMD ["sh", "-c", "printf 'window.__CATMAP_ENV__={gaMeasurementId:\"%s\",sentryDsn:\"%s\",umamiWebsiteId:\"%s\",umamiScriptUrl:\"%s\",umamiDomains:\"%s\",testerGroupUrl:\"%s\"};\\n' \"${VITE_GA_MEASUREMENT_ID}\" \"${VITE_SENTRY_DSN}\" \"${UMAMI_WEBSITE_ID}\" \"${UMAMI_SCRIPT_URL}\" \"${UMAMI_DOMAINS}\" \"${TESTER_GROUP_URL}\" > /usr/share/nginx/html/env-config.js && envsubst '${PORT} ${BACKEND_URL} ${BACKEND_HOST} ${UMAMI_ORIGIN}' < /etc/nginx/templates/default.conf.template > /etc/nginx/conf.d/default.conf && nginx -g 'daemon off;'"]
