FROM node:22-alpine AS build

WORKDIR /app

# Install exact dependencies from the lockfile.
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

# Build the Vue application.
COPY frontend/ ./

ARG VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}

RUN npm run build

# Serve the static build.
FROM nginx:alpine

COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]