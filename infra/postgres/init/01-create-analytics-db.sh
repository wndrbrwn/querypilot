#!/bin/sh
# 최초 1회(데이터 볼륨이 비어 있을 때만) 실행됩니다.
# 앱 DB(POSTGRES_DB)는 이미지가 만들고, 분석용 DB는 여기서 추가로 만듭니다.
set -e

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<EOSQL
CREATE DATABASE "${POSTGRES_ANALYTICS_DB}";
EOSQL
