# syntax=docker/dockerfile:1
FROM python:3.12-alpine

RUN apk add --no-cache \
    bash \
    tree \
    git \
    ca-certificates \
    git \
    git-fast-import \
    openssh \
    tini \
    zlib-dev \
    curl \
    wget \
    tar \
    zstd \
    unzip \
    zip \
    gcompat

WORKDIR /app

ENV VIRTUAL_ENV=/opt/venv
RUN python3 -m venv $VIRTUAL_ENV
ENV PATH="$VIRTUAL_ENV/bin:$PATH"

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

COPY --chmod=755 bin/ /usr/local/bin/
COPY . .

ENTRYPOINT ["/sbin/tini", "--"]
CMD ["/usr/local/bin/mkdocs-autoblog"]