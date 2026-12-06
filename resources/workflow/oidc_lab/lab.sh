#!/bin/sh
# OIDC lab of the BlueBanquise WebUI (README.md here): Dex in front of an LDAP server, and Apache
# with mod_auth_openidc in front of the four packs, in one podman pod.
#   lab.sh up      render the Apache files, build the WebUI image, start the pod
#   lab.sh down    remove the pod
#   lab.sh logs    logs of the three containers
# LAB_IDLE=<seconds>: session idle time (default 3600). LAB_PEER=<WebUI URL>: an other cluster in
# the cluster list (nothing is read from it in oidc mode). LAB_PYTHON: the Python of the local
# Ansible tasks (default /usr/bin/python3). Needs podman and ansible-playbook.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../../.." && pwd)
POD=bluebanquise-oidc-lab
IMAGE=localhost/bluebanquise-oidc-lab-webui
case "$1" in
    up)
        ansible-playbook -i localhost, -c local "$HERE/render.yml" -e "lab_out=$HERE/build" -e "lab_idle=${LAB_IDLE:-3600}" \
            -e "ansible_python_interpreter=${LAB_PYTHON:-/usr/bin/python3}"
        podman build -q -t "$IMAGE" "$HERE"
        podman pod create --name "$POD" -p 127.0.0.1:8280:80 -p 127.0.0.1:5556:5556
        podman run -d --pod "$POD" --name "$POD-ldap" -v "$HERE/glauth.cfg:/app/config/config.cfg:ro" docker.io/glauth/glauth:v2.4.0
        podman run -d --pod "$POD" --name "$POD-dex" -v "$HERE/dex.yaml:/etc/dex/config.yaml:ro" ghcr.io/dexidp/dex:v2.46.0 dex serve /etc/dex/config.yaml
        podman run -d --pod "$POD" --name "$POD-webui" -v "$REPO:/src:ro" -v "$HERE/build/conf:/lab/conf:ro" -e "LAB_AUTH=${LAB_AUTH:-oidc}" \
            -e "LAB_PEER=${LAB_PEER:-}" "$IMAGE"
        echo "WebUI: http://localhost:8280/webui/ (users of glauth.cfg, password <user>-pw)"
        ;;
    down)
        podman pod rm -f "$POD"
        ;;
    logs)
        for container in ldap dex webui; do
            echo "=== $container"
            podman logs --tail 40 "$POD-$container"
        done
        podman exec "$POD-webui" tail -20 /var/log/bluebanquise-lab.log
        ;;
    *)
        echo "Usage: $0 up|down|logs"
        exit 1
        ;;
esac
