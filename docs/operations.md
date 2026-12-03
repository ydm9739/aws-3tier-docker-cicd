# 운영 Runbook

## 실습 시작 전 체크

1. AWS 콘솔 서울 리전에서 WEB/APP/DB 인스턴스가 의도한 상태인지 확인.
2. WEB 공인 IPv4가 변경됐으면 PC의 `~/.ssh/config`에서 `aws-web` HostName 수정.
3. WEB HTTP/SSH 인바운드 허용 IP를 현재 본인 공인 IP와 일치시키기.
4. WEB은 IGW 경로, APP/DB는 사설 라우팅 + S3 Gateway Endpoint 경로 확인.
5. AWS 비용·크레딧 잔액 확인.

## 핵심 점검 명령

### WEB (`ssh aws-web`)

```bash
hostname
systemctl is-active nginx cloudops-agent.service
sudo nginx -t
curl -fsS http://127.0.0.1/api/health
curl -fsS http://127.0.0.1/api/servers
for p in /ops/web/metrics /ops/app/metrics /ops/db/metrics /ops/app/events; do
  curl -s -o /dev/null -w '%{http_code}  %{url_effective}\n' "http://127.0.0.1$p"
done
```

### APP (`ssh aws-app`)

```bash
hostname
systemctl is-active docker cloudops-agent.service
sudo docker ps -a
systemctl list-timers --all portfolio-auto-deploy.timer cloudops-recovery.timer
sudo journalctl -u portfolio-auto-deploy.service -n 30 --no-pager
sudo journalctl -t cloudops-recovery -n 30 --no-pager
curl -fsS http://10.20.2.199:5001/health
```

> 주의: 컨테이너는 APP 사설 IP의 `:5001`에 바인드됩니다. EC2를 다시 생성해 IP가 변경됐다면 실제 주소로 바꾸세요.

### DB (`ssh aws-db`)

```bash
hostname
systemctl is-active mariadb cloudops-agent.service
sudo ss -lntp | grep 3306
sudo mariadb -e 'SELECT COUNT(*) FROM portfolio_db.servers;'
```

## 장애 발생 시 우선순위

| 증상 | 1차 확인 | 2차 확인 |
|---|---|---|
| 공개 대시보드 접속 불가 | WEB 퍼블릭 IP/HTTP 80 허용 CIDR | Nginx/IGW 경로 |
| `/api/health` 502/504 | WEB Nginx upstream | APP Docker/5001 SG |
| `/api/servers` 503 | APP Docker 로그 | DB MariaDB/3306 SG/계정 |
| `/ops/app/metrics` 오류 | APP cloudops-agent 상태 | WEB→APP 19100 SG |
| CI/CD 정지 | GitHub Actions 작업 로그 | IAM OIDC, S3 버킷 및 APP Timer |
| 자동 복구 미실행 | Timer/Service 상태 | `journalctl` 실행 오류 |

## 실습 종료 시 비용 절약

1. 수동 작업이 끝났고 외부 지인이 사용하지 않는지 확인.
2. AWS EC2의 WEB/APP/DB 3대를 **중지(Stop)**. **종료(Terminate)가 아님**.
3. 종료 방지(Termination Protection)가 활성화돼 있는지 확인.
4. EBS 및 S3 저장 비용은 인스턴스 중지 후에도 발생할 수 있음. 예상 과금·크레딧 확인.
5. EC2 중지 후 WEB 공인 IPv4는 변경될 수 있으므로 재개할 때 SSH config를 점검.

## 백업/복구 범위

VMware 실습에서 MariaDB 백업·복원을 검증했지만, **이번 AWS 프로젝트에서 동일한 DB 백업 자동화와 복원 검증까지 완료했다고 기록하지 않습니다.** AWS DB 스냅샷/백업은 별도 구축이 필요한 향후 과제입니다.
