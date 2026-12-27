#!/bin/bash
# 一键启动完整 Web 应用：MySQL(如未运行) + Flask 后端(5000) + 前端 dev(3000)
set -e
BACKEND_DIR="$(cd "$(dirname "$0")" && pwd)"
FRONTEND_DIR="/workspace/music-comment-frontend"

# 数据库密码从 backend/.env 读取（参考 .env.example；.env 不入库）
DB_PASSWORD="$(grep -E '^DB_PASSWORD=' "$BACKEND_DIR/.env" 2>/dev/null | cut -d= -f2-)"
if [ -z "$DB_PASSWORD" ]; then
  echo "❌ 未配置 DB_PASSWORD：请复制 backend/.env.example 为 backend/.env 并填写"
  exit 1
fi

service mysql status >/dev/null 2>&1 || service mysql start

if ! mysql -uroot -e "USE music_comment_db" 2>/dev/null; then
  echo "[1/3] 初始化数据库 ..."
  mysql -uroot -e "CREATE USER IF NOT EXISTS 'music'@'localhost' IDENTIFIED BY '$DB_PASSWORD'; \
                   CREATE USER IF NOT EXISTS 'music'@'127.0.0.1' IDENTIFIED BY '$DB_PASSWORD'; \
                   GRANT ALL PRIVILEGES ON music_comment_db.* TO 'music'@'localhost'; \
                   GRANT ALL PRIVILEGES ON music_comment_db.* TO 'music'@'127.0.0.1'; FLUSH PRIVILEGES;"
  mysql -uroot < "$BACKEND_DIR/schema.sql"
  python3.11 "$BACKEND_DIR/seed.py"
fi

if ! curl -s -o /dev/null http://localhost:5000/api/overview; then
  echo "[2/3] 启动 Flask 后端 :5000 ..."
  nohup python3.11 "$BACKEND_DIR/app.py" > /tmp/flask.log 2>&1 &
fi

if ! curl -s -o /dev/null http://localhost:3000/; then
  echo "[3/3] 启动前端 dev server :3000 ..."
  cd "$FRONTEND_DIR" && nohup npm run dev -- --port 3000 --host 0.0.0.0 --strictPort \
    > /tmp/vite-dev.log 2>&1 &
fi

sleep 2
echo "✅ 应用已就绪："
echo "   前端    http://localhost:3000"
echo "   后端    http://localhost:5000/api/overview"
