FROM node:22.14.0-alpine AS build
WORKDIR /app

COPY package*.json ./
RUN npm ci --ignore-scripts

COPY . .

ARG VITE_API_URL=/api
ENV VITE_API_URL=$VITE_API_URL
ARG VITE_BASE=/
ENV VITE_BASE=$VITE_BASE

RUN npm run build
#------------------------------

FROM nginxinc/nginx-unprivileged:1.27-alpine

USER root
RUN apk update \
    && apk upgrade --no-cache \
    && rm -rf /usr/share/nginx/html/*

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
RUN chown -R 101:101 /usr/share/nginx/html /etc/nginx/conf.d

USER 101

EXPOSE 8080 8443