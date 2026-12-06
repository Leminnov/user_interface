#!/bin/sh
# Entry point of the WebUI container of the OIDC lab: the sockets folder and groups as the roles
# make them (tasks/webui_sockets.yml, webui_apache.yml), the packs as an unprivileged user, Apache.
set -e
groupadd -r bluebanquise-webui-proxy 2>/dev/null || true
useradd -r -M -s /usr/sbin/nologin -G bluebanquise-webui-proxy bluebanquise-lab 2>/dev/null || true
usermod -aG bluebanquise-webui-proxy www-data
install -d -m 3770 -o root -g bluebanquise-webui-proxy /run/bluebanquise-webui
install -d -o bluebanquise-lab -g bluebanquise-lab /var/lib/bluebanquise-lab
# The federator's logged-out page, where its Apache file looks for it
mkdir -p /usr/lib/bluebanquise
ln -sfn /src/collections/management/roles/bluebanquise_federator/files /usr/lib/bluebanquise/bluebanquise-federator
cp /lab/conf/*.conf /etc/apache2/conf-enabled/
cd /src
setpriv --reuid bluebanquise-lab --regid bluebanquise-lab --init-groups \
    python3 resources/workflow/webui_demo.py --sockets /run/bluebanquise-webui --auth "${LAB_AUTH:-oidc}" \
    --data /var/lib/bluebanquise-lab/data ${LAB_PEER:+--peer "$LAB_PEER"} > /var/log/bluebanquise-lab.log 2>&1 &
for pack in cluster supervision operation slurm; do
    for second in $(seq 1 30); do
        [ -S /run/bluebanquise-webui/$pack.sock ] && break
        sleep 1
    done
done
apache2ctl configtest
exec apache2ctl -D FOREGROUND
