# ==============================================================================
# Stage 1: Builder - Build Vite React application with Node 20
# ==============================================================================
FROM node:20-alpine AS builder

WORKDIR /app

# Install dependencies with frozen lockfile
COPY package*.json ./
RUN npm ci

# Copy source and build static bundle
COPY . .
RUN npm run build

# ==============================================================================
# Stage 2: Runner - Serve static assets via lightweight unprivileged Nginx
# ==============================================================================
FROM nginxinc/nginx-unprivileged:alpine AS runner

# Copy compiled assets from builder stage
COPY --from=builder --chown=nginx:nginx /app/dist /usr/share/nginx/html

# Copy custom Nginx configuration
COPY --chown=nginx:nginx nginx.conf /etc/nginx/conf.d/default.conf

# Enforce non-root execution (user nginx UID 101)
USER 101

EXPOSE 8080

# Healthcheck
HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
    CMD wget -q --spider http://localhost:8080/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
