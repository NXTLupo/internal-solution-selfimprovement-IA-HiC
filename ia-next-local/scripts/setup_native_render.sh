#!/usr/bin/env bash
# Install IA Next Local's Docker-free render and reader services in the Ubuntu WSL distribution, as root:
#   wsl -d Ubuntu -u root -- bash /mnt/d/<this checkout>/scripts/setup_native_render.sh
# Safe to run again: it replaces the installed code with this checkout's and restarts both services.
#
#   render  127.0.0.1:9501  model-written pages, prototype screenshots, the diagram engine and the editable PowerPoint
#                           exporter (render/app.py, render/diagrams.py, render/engine/), with the design system and the
#                           Hallmark theme faces built as TrueType so a themed deck embeds its own faces (5 Dec 2026).
#                           It runs in an empty network namespace and cannot see the Windows drives.
#   reader  127.0.0.1:9511  the deep reader's browser for public pages a plain fetch cannot read (reader/app.py). It
#                           reaches the internet, refuses every private address itself, and cannot see the Windows drives.
set -euo pipefail

source_root="$(cd "$(dirname "$0")/.." && pwd)"
runtime=/opt/ia-next-native/render
reader=/opt/ia-next-native/reader

python3 -m venv --help >/dev/null 2>&1 || apt-get -o DPkg::Lock::Timeout=180 install -y python3-venv
install -d -m 0755 "$runtime" "$reader"
rm -rf "$runtime/engine" "$runtime/design-system" "$runtime/hic" "$runtime/theme-fonts"
install -m 0644 "$source_root/render/app.py" "$source_root/render/diagrams.py" "$source_root/render/theme_fonts.py" "$runtime/"
cp -r "$source_root/render/engine" "$source_root/render/design-system" "$runtime/"
install -m 0644 "$source_root/reader/app.py" "$reader/app.py"
find "$runtime" -name __pycache__ -prune -exec rm -rf {} +
# Native launches also use Chromium's inner sandbox (the container keeps --no-sandbox inside its own isolation).
sed -i 's/launch(args=\["--no-sandbox", /launch(chromium_sandbox=True, args=[/g' \
    "$runtime/app.py" "$runtime/engine/gold_pptx_export.py" "$runtime/engine/nxt_diagram_render.py"

[[ -x "$runtime/venv/bin/python" ]] || python3 -m venv "$runtime/venv"
"$runtime/venv/bin/pip" install --disable-pip-version-check -q 'fastapi==0.115.12' 'uvicorn==0.34.2' 'playwright==1.65.2' \
    'python-pptx==1.0.2' 'lxml>=5.0.0' 'fonttools==4.55.3' 'brotli==1.1.0'
export PLAYWRIGHT_BROWSERS_PATH="$runtime/browsers"
"$runtime/venv/bin/python" -m playwright install --with-deps --only-shell chromium
"$runtime/venv/bin/python" "$runtime/theme_fonts.py" build "$source_root/ia_next/fonts" "$runtime/theme-fonts"
chmod -R a+rX "$runtime" "$reader"

# The render side is one loopback TCP socket. The worker receives its listening FD from systemd,
# so it can respond while all of its new connections stay inside an empty network namespace.
cat >/etc/systemd/system/ia-next-native-render.socket <<'UNIT'
[Unit]
Description=IA Next Native renderer socket

[Socket]
ListenStream=127.0.0.1:9501

[Install]
WantedBy=sockets.target
UNIT

cat >/etc/systemd/system/ia-next-native-render.service <<'UNIT'
[Unit]
Description=IA Next Native isolated renderer
Requires=ia-next-native-render.socket

[Service]
Type=simple
DynamicUser=yes
WorkingDirectory=/opt/ia-next-native/render
Environment=PLAYWRIGHT_BROWSERS_PATH=/opt/ia-next-native/render/browsers
Environment=PYTHONDONTWRITEBYTECODE=1
Environment=HOME=/tmp
ExecStart=/opt/ia-next-native/render/venv/bin/python -m uvicorn app:app --fd 3
PrivateNetwork=yes
PrivateTmp=yes
PrivateDevices=yes
NoNewPrivileges=yes
ProtectHome=yes
ProtectSystem=strict
InaccessiblePaths=/mnt -/run/WSL -/run/dbus -/run/user
UMask=0077
UNIT

cat >/etc/systemd/system/ia-next-native-reader.service <<'UNIT'
[Unit]
Description=IA Next Native reader (public pages only)
After=network-online.target

[Service]
Type=simple
DynamicUser=yes
WorkingDirectory=/opt/ia-next-native/reader
Environment=PLAYWRIGHT_BROWSERS_PATH=/opt/ia-next-native/render/browsers
Environment=PYTHONDONTWRITEBYTECODE=1
Environment=HOME=/tmp
ExecStart=/opt/ia-next-native/render/venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 9511
Restart=on-failure
PrivateTmp=yes
PrivateDevices=yes
NoNewPrivileges=yes
ProtectHome=yes
ProtectSystem=strict
InaccessiblePaths=/mnt -/run/WSL -/run/dbus -/run/user
UMask=0077

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable --now ia-next-native-render.socket ia-next-native-reader.service
systemctl restart ia-next-native-render.service ia-next-native-reader.service
