# Build the static site, then serve it from unprivileged nginx on 8080.
# Renovate keeps the digests current.
FROM node:26-slim@sha256:0266f6c9d930c7e62881a56f737231ea23fc02b0e96703da0784a09032f71389 AS build
WORKDIR /src
ENV CI=1 EXPO_NO_TELEMETRY=1
COPY package.json package-lock.json ./
COPY app/package.json app/package-lock.json app/
RUN npm ci --no-audit --no-fund && npm --prefix app ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM nginx:stable-alpine-slim@sha256:e9eaa7298465eab06d618c51556fdcf3fb5061f9ff40bd28ee898fbd7ee7f900
# Alpine fixes newer than the base image. nginx itself comes from nginx.org, so leave it alone.
RUN apk upgrade --no-cache $(apk info -q | grep -v '^nginx')
COPY nginx/nginx.conf /etc/nginx/nginx.conf
COPY nginx/default.conf /etc/nginx/conf.d/default.conf
COPY nginx/security-headers.conf /etc/nginx/snippets/security-headers.conf
COPY --from=build /src/nginx/csp.generated.conf /etc/nginx/snippets/csp.generated.conf
COPY --from=build /src/app/dist /usr/share/nginx/html
USER 101:101
EXPOSE 8080
ENTRYPOINT ["nginx", "-g", "daemon off;"]
CMD []
