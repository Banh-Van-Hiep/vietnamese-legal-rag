# syntax=docker/dockerfile:1
# React Frontend + Nginx (VLRA-84). Build context: team3_fullstack (needs frontend/ and deploy/nginx.conf).

FROM node:22-alpine AS build
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
# Same-origin API: the browser calls /api/... on the web port and Nginx forwards it to Java.
ARG VITE_API_URL=""
ARG VITE_MOCK_MODE=false
ARG VITE_CORPUS_SNAPSHOT=""
ENV VITE_API_URL=$VITE_API_URL VITE_MOCK_MODE=$VITE_MOCK_MODE VITE_CORPUS_SNAPSHOT=$VITE_CORPUS_SNAPSHOT \
    VITE_DEBUG_LATENCY=false
RUN npm run build

FROM nginx:1.27-alpine
COPY deploy/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=10s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1
