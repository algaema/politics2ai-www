# Build the static site, then serve it from unprivileged nginx on 8080.
# Renovate keeps the digests current.
FROM node:26-slim@sha256:a74d637856659a6f5bb7e8e815a0c9c0be1901711ae0d0279c1e8a53e8d0c27e AS build
WORKDIR /src
ENV CI=1 EXPO_NO_TELEMETRY=1
COPY package.json package-lock.json ./
COPY app/package.json app/package-lock.json app/
RUN npm ci --no-audit --no-fund && npm --prefix app ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM nginx:stable-alpine-slim@sha256:2192246648c6f5e77d39051cc572201eca0eb006a4bad0347eeab4768415b682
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
