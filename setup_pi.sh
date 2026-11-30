#!/usr/bin/env bash
# 캠퍼스 네비게이터 — 라즈베리파이 설치 스크립트
# 사용법: 홈 폴더에 navi.tgz 와 이 파일을 둔 뒤
#   sed -i 's/\r$//' setup_pi.sh && bash setup_pi.sh
set -e
APP="$HOME/navi"

echo "[1/6] 패키지 설치 (nginx, python venv) — 몇 분 걸림"
sudo apt-get update -y
sudo apt-get install -y nginx python3-venv curl unclutter

echo "[2/6] 코드 풀기 → $APP"
mkdir -p "$APP"
tar -xzf "$HOME/navi.tgz" -C "$APP"
if [ ! -f "$APP/project/.env" ]; then
  echo "  ! project/.env 없음 → 강의 분반·강의실 조회만 안 됨 (나머지는 동작)"
fi

echo "[3/6] 파이썬 환경 + 라이브러리"
python3 -m venv "$APP/.venv"
"$APP/.venv/bin/pip" install -q -r "$APP/requirements.txt" gunicorn

echo "[4/6] 백엔드를 서비스로 등록 (부팅하면 자동 실행)"
sudo tee /etc/systemd/system/navi-backend.service >/dev/null <<EOF
[Unit]
Description=Campus Navigator backend (Flask)
After=network.target

[Service]
User=$USER
WorkingDirectory=$APP
ExecStart=$APP/.venv/bin/gunicorn -w 1 --threads 4 -b 127.0.0.1:8000 "project.backend:create_app()"
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now navi-backend
sudo systemctl restart navi-backend

echo "[5/6] nginx 설정 (화면 파일 제공 + /v1 요청을 백엔드로 전달)"
sudo rm -rf /var/www/navi
sudo cp -r "$APP/frontend/dist" /var/www/navi
sudo tee /etc/nginx/sites-available/navi >/dev/null <<'EOF'
server {
    listen 80 default_server;
    root /var/www/navi;
    index index.html;

    location /v1/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_read_timeout 60s;
    }
    location /docs {
        proxy_pass http://127.0.0.1:8000;
    }
    location / {
        try_files $uri $uri/ /index.html;
    }
}
EOF
sudo rm -f /etc/nginx/sites-enabled/default
sudo ln -sf /etc/nginx/sites-available/navi /etc/nginx/sites-enabled/navi
sudo nginx -t
sudo systemctl restart nginx

echo "[6/6] 키오스크 자동실행 주소를 이 파이(localhost)로 변경"
[ -f "$HOME/kiosk.sh" ] && cp "$HOME/kiosk.sh" "$HOME/kiosk.sh.bak"
BROWSER=$(command -v chromium-browser || command -v chromium || echo chromium-browser)
cat > "$HOME/kiosk.sh" <<EOF
#!/bin/bash
xset s off
xset s noblank
xset -dpms
unclutter -idle 0 &
# 백엔드가 뜰 때까지 기다린 뒤 화면을 연다
for i in \$(seq 1 60); do
  curl -sf http://localhost/v1/health >/dev/null && break
  sleep 1
done
echo "kiosk launch at \$(cut -d' ' -f1 /proc/uptime)s" >> \$HOME/kiosk_boot.log
# --disable-pinch: 터치로 화면 전체가 확대되는 것 방지 (지도 확대는 그대로 됨)
# --overscroll-history-navigation=0: 옆으로 쓸어서 뒤로가기 방지
$BROWSER --kiosk --noerrdialogs --disable-infobars --incognito --disable-pinch --overscroll-history-navigation=0 http://localhost/
EOF
chmod +x "$HOME/kiosk.sh"
# 데스크톱 로그인 시 kiosk.sh 자동 실행 (SD카드를 새로 구웠을 때도 다시 만들어짐)
mkdir -p "$HOME/.config/autostart"
cat > "$HOME/.config/autostart/kiosk.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Campus Kiosk
Exec=$HOME/kiosk.sh
X-GNOME-Autostart-enabled=true
EOF

echo
echo "===== 확인 ====="
sleep 3
echo -n "백엔드 상태: "; systemctl is-active navi-backend
echo -n "nginx 경유 health: "; curl -s http://localhost/v1/health || echo "실패"
echo
free -h
echo
echo "완료. 노트북 브라우저에서  http://kiosk.local/  열기"
echo "백엔드 로그 보기: journalctl -u navi-backend -n 50"
