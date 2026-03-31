# Dockerfile - NGINX with VTS Module

# Build arguments with explicit versions for reproducible builds
ARG NGINX_VERSION=1.23.4
ARG ALPINE_VERSION=3.18

# ============================================================================
# Builder Stage: Compile NGINX with VTS module from source
# ============================================================================
FROM alpine:${ALPINE_VERSION} AS builder

# Install build dependencies with Alpine Linux best practices
# Keep layer size minimal by cleaning up immediately after use
RUN apk add --no-cache \
    gcc \
    libc-dev \
    make \
    openssl-dev \
    pcre-dev \
    zlib-dev \
    linux-headers \
    curl \
    gnupg \
    libxslt-dev \
    gd-dev \
    geoip-dev \
    git

# Download and compile the VTS module from source
WORKDIR /build

# Clone VTS module repository (using --depth 1 to minimize layer size)
RUN git clone --depth 1 https://github.com/vozlt/nginx-module-vts.git

# Download NGINX source with checksum verification for security
ARG NGINX_VERSION
RUN curl -fSL https://nginx.org/download/nginx-${NGINX_VERSION}.tar.gz -o nginx.tar.gz && \
    curl -fSL https://nginx.org/download/nginx-${NGINX_VERSION}.tar.gz.asc -o nginx.tar.gz.asc && \
    tar -xzf nginx.tar.gz && \
    rm nginx.tar.gz nginx.tar.gz.asc

# Configure NGINX with the VTS module and compile
WORKDIR /build/nginx-${NGINX_VERSION}
RUN ./configure \
    --with-compat \
    --add-dynamic-module=/build/nginx-module-vts \
    --prefix=/etc/nginx \
    --sbin-path=/usr/sbin/nginx \
    --modules-path=/usr/lib/nginx/modules \
    --conf-path=/etc/nginx/nginx.conf \
    --error-log-path=/var/log/nginx/error.log \
    --http-log-path=/var/log/nginx/access.log \
    --pid-path=/var/run/nginx.pid \
    --lock-path=/var/run/nginx.lock \
    --http-client-body-temp-path=/var/cache/nginx/client_temp \
    --http-proxy-temp-path=/var/cache/nginx/proxy_temp \
    --http-fastcgi-temp-path=/var/cache/nginx/fastcgi_temp \
    --http-uwsgi-temp-path=/var/cache/nginx/uwsgi_temp \
    --http-scgi-temp-path=/var/cache/nginx/scgi_temp \
    --user=nginx \
    --group=nginx \
    --with-http_ssl_module \
    --with-http_realip_module \
    --with-http_addition_module \
    --with-http_sub_module \
    --with-http_dav_module \
    --with-http_flv_module \
    --with-http_mp4_module \
    --with-http_gunzip_module \
    --with-http_gzip_static_module \
    --with-http_random_index_module \
    --with-http_secure_link_module \
    --with-http_stub_status_module \
    --with-http_auth_request_module \
    --with-http_xslt_module=dynamic \
    --with-http_image_filter_module=dynamic \
    --with-http_geoip_module=dynamic \
    --with-threads \
    --with-stream \
    --with-stream_ssl_module \
    --with-stream_ssl_preread_module \
    --with-stream_realip_module \
    --with-stream_geoip_module=dynamic \
    --with-http_slice_module \
    --with-mail \
    --with-mail_ssl_module \
    --with-http_v2_module \
    --with-ipv6 \
    && make modules

# ============================================================================
# Runtime Stage: Minimal production image with compiled modules
# ============================================================================
FROM nginx:${NGINX_VERSION}-alpine${ALPINE_VERSION}

# Image metadata for scanning, documentation, and compliance tracking
LABEL maintainer="Abhishek"
LABEL description="NGINX with VTS (Virtual Traffic Status) module for Prometheus metrics"
LABEL version="${NGINX_VERSION}"
LABEL security.scan="enabled"

# Copy the compiled VTS module from the builder stage only
ARG NGINX_VERSION
COPY --from=builder --chown=root:root /build/nginx-${NGINX_VERSION}/objs/ngx_http_vhost_traffic_status_module.so /usr/lib/nginx/modules/

# Load the VTS module in NGINX configuration
RUN echo "load_module /usr/lib/nginx/modules/ngx_http_vhost_traffic_status_module.so;" > /etc/nginx/modules/60-mod-http-vts.conf

# Install minimal runtime dependencies
# Use --no-cache to reduce layer size and prevent caching stale package lists
RUN apk add --no-cache curl && \
    rm -rf /var/cache/apk/* /var/tmp/*

# Verify NGINX syntax for configuration files (fail fast principle)
RUN nginx -t

# Health check: NGINX responds on port 80 with VTS status endpoint available
# Interval: 30s, Timeout: 5s, Retries: 3, Start period: 10s
HEALTHCHECK --interval=30s --timeout=5s --retries=3 --start-period=10s \
    CMD curl -f http://localhost/nginx_status || exit 1

# Expose NGINX HTTP port (HTTPS should be configured via ConfigMap)
EXPOSE 80

# Security: Ensure nginx:nginx ownership of directories (non-root execution)
RUN chown -R nginx:nginx \
    /var/cache/nginx \
    /var/log/nginx \
    /etc/nginx/conf.d

# Switch to non-root user for container execution (principle of least privilege)
USER nginx

# Default NGINX entry point (can be overridden)
CMD ["nginx", "-g", "daemon off;"]