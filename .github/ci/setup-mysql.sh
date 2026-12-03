#!/usr/bin/env bash
set -euo pipefail

docker exec -i -e MYSQL_PWD=root "$1" mysql -uroot <<'SQL'
CREATE USER 'ensembl_ci'@'%' IDENTIFIED BY 'ensembl_ci';
GRANT ALL PRIVILEGES ON *.* TO 'ensembl_ci'@'%';
SET GLOBAL local_infile = 1;
CREATE DATABASE test;
CREATE DATABASE ensembl_test;
SQL
