#!/bin/bash
SQL_FILE="hmxy_db_2026-02-22_113609.sql"
DB_NAME="hmxy_db"

echo "创建数据库 $DB_NAME ..."
mysql -u gpt -p -e "CREATE DATABASE IF NOT EXISTS $DB_NAME CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"

echo "导入 $SQL_FILE 到 $DB_NAME ..."
mysql -u gpt -p "$DB_NAME" < "$SQL_FILE"

echo "完成。"