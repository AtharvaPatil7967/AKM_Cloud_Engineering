FROM mcr.microsoft.com/devcontainers/base@sha256:d94c97dd9cacf183d0a6fd12a8e87b526e9e928307674ae9c94139139c0c6eae

# Supply the server binary for GitHub's managed SSH tunnel.
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends openssh-server \
    && install -d -m 0755 /run/sshd \
    && printf '%s\n' 'PasswordAuthentication no' 'KbdInteractiveAuthentication no' \
        'PermitRootLogin no' 'GatewayPorts no' > /etc/ssh/sshd_config.d/00-akm-key-only.conf \
    && /usr/sbin/sshd -t \
    && /usr/sbin/sshd -T | grep -Fx 'passwordauthentication no' \
    && /usr/sbin/sshd -T | grep -Fx 'kbdinteractiveauthentication no' \
    && /usr/sbin/sshd -T | grep -Fx 'permitrootlogin no' \
    && /usr/sbin/sshd -T | grep -Fx 'gatewayports no' \
    && rm -f /etc/ssh/ssh_host_*_key /etc/ssh/ssh_host_*_key.pub \
    && rm -rf /var/lib/apt/lists/*
