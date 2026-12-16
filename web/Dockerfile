# syntax=docker/dockerfile:1
# --- build stage ------------------------------------------------------------
FROM node:22-alpine AS build
WORKDIR /app
# .npmrc pins the Microsoft protected npm feed (mandatory package policy).
COPY package.json package-lock.json .npmrc ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

# --- runtime stage ----------------------------------------------------------
FROM nginx:1.27-alpine
# Upstream of the control tower API; the official nginx entrypoint renders
# /etc/nginx/templates/*.template into /etc/nginx/conf.d/ with envsubst.
ENV API_UPSTREAM=http://r2p-api
COPY nginx/default.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
