# syntax=docker/dockerfile:1

ARG ABI_MAJOR=2

FROM scratch
ARG ABI_MAJOR=2
ADD rootfs.tar.gz /
ENV PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
    HOME="/root" \
    TERM="xterm-256color" \
    SSL_CERT_FILE="/etc/ssl/certs/ca-certificates.crt" \
    PS1="\w # "
WORKDIR /root
LABEL org.opencontainers.image.source="https://github.com/wasmos-pkgs/images" \
      org.opencontainers.image.description="WasmOS Linux/wasm64 base image (musl + musl-aarch64 + GNU Bash 5.3 + curl/OpenSSL + BusyBox + wpkg)" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.wasmos.abi="${ABI_MAJOR}"
CMD ["/bin/bash"]
