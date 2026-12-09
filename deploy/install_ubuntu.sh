#!/usr/bin/env bash
set -e

APP_DIR="/opt/aixing"
REPO_URL="https://github.com/kikaruck/-ck.git"
PORT="${PORT:-8088}"
APP_USER="${APP_USER:-admin}"
APP_PASS="${APP_PASS:-aixing2026}"

echo "=== 1. 拉取/更新代码到 ${APP_DIR} ==="
if [ -d "${APP_DIR}/.git" ]; then
  git -C "${APP_DIR}" pull --ff-only origin main
else
  git clone "${REPO_URL}" "${APP_DIR}"
fi

echo "=== 2. 配置云端自动同步仓库 (kikaruck/-ck) ==="
mkdir -p "${APP_DIR}/data"
cat > "${APP_DIR}/data/cloud.json" <<'EOF'
{"repo": "kikaruck/-ck", "branch": "main"}
EOF

echo "=== 3. 创建 systemd 常驻服务 (端口 ${PORT}，不影响原网站) ==="
cat > /etc/systemd/system/aixing.service <<EOF
[Unit]
Description=Aixing Mini-Game Operations Assistant
After=network.target

[Service]
Type=simple
WorkingDirectory=${APP_DIR}
Environment="HOST=0.0.0.0"
Environment="PORT=${PORT}"
Environment="APP_USER=${APP_USER}"
Environment="APP_PASS=${APP_PASS}"
ExecStart=/usr/bin/python3 ${APP_DIR}/server.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable aixing
systemctl restart aixing
sleep 2
systemctl status aixing --no-pager | head -n 12

echo ""
echo "=========================================="
echo "部署完成！访问地址：http://$(curl -s ifconfig.me || echo '你的公网IP'):${PORT}/"
echo "登录账号：${APP_USER}"
echo "登录密码：${APP_PASS}"
echo "（请确认阿里云安全组已放行 TCP ${PORT} 端口）"
echo "=========================================="
