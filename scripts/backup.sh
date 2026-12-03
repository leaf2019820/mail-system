#!/usr/bin/env bash
# MySQL 备份脚本
# 用法：./scripts/backup.sh
# 定时备份（每天凌晨 3 点）：crontab -e 添加
#   0 3 * * * /opt/mail-system/scripts/backup.sh >> /var/log/mail-backup.log 2>&1
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_DIR"

# 读取 .env（MYSQL_ROOT_PASSWORD 等）
if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

BACKUP_DIR="${BACKUP_DIR:-./backups}"
RETENTION_DAYS="${RETENTION_DAYS:-7}"
DATE="$(date +%Y%m%d_%H%M%S)"
FILE="$BACKUP_DIR/mail_system_${DATE}.sql.gz"

mkdir -p "$BACKUP_DIR"

echo "[backup] $(date '+%F %T') 开始备份 -> $FILE"
docker compose exec -T mysql mysqldump \
  -uroot -p"${MYSQL_ROOT_PASSWORD}" \
  --single-transaction --quick --no-tablespaces \
  mail_system | gzip > "$FILE"

echo "[backup] 完成，大小：$(du -h "$FILE" | cut -f1)"

# 清理过期备份
find "$BACKUP_DIR" -name "mail_system_*.sql.gz" -mtime +"$RETENTION_DAYS" -delete
echo "[backup] 已清理 ${RETENTION_DAYS} 天前的备份"
