# 서버 관측·장애 복구

## 수집 범위

호스트별 Python 표준 라이브러리 기반 수집기를 systemd 서비스로 실행합니다. WEB에서는 `127.0.0.1:19100`, APP/DB에서는 각 사설 IP의 `:19100`으로 수신합니다.

| 항목 | 수집 방법 | 참고 |
|---|---|---|
| CPU | `/proc/stat`의 짧은 시간 간격 차분 | 호스트 CPU 사용률 |
| 메모리 | `/proc/meminfo` | `MemAvailable` 기반 |
| 디스크 | 루트 파일시스템 사용량 | 전체 EBS 과금/IOPS와 다름 |
| 네트워크 | `/proc/net/dev` | 부팅 후 누적 송수신 바이트 |
| 시스템 서비스 | `systemctl is-active` | WEB nginx, APP docker, DB mariadb |
| Docker | `docker inspect`, `docker stats --no-stream` | APP 컨테이너 자원 사용량 |
| 이벤트 | systemd journal | 배포 성공·실패·롤백·복구 이벤트 추출 |

## Nginx 엔드포인트

WEB 서버에서 아래 경로를 프록시합니다.

```text
/api/health          APP Flask의 생존 정보
/api/servers         APP → DB 조회 결과
/ops/web/metrics     WEB 수집기의 리소스 측정값
/ops/app/metrics     APP 수집기의 리소스·Docker 측정값
/ops/db/metrics      DB 수집기의 리소스 측정값
/ops/app/events      APP 배포 및 장애 복구 이벤트
```

이 경로는 비밀정보를 쓰지 않는 읽기 전용 API 중심으로 구성했습니다. 그러나 호스트 리소스·장애 이력은 운영 정보이므로 공개하지 않고 WEB의 HTTP 허용 IP를 제한합니다.

## 자동 장애 복구

`cloudops-recovery.timer`가 약 1분 주기로 APP 서비스 상태를 검사하도록 설정했습니다.

1. APP `/health` 요청 실패 확인
2. `portfolio-auto-deploy.service` 실행 중이면 복구 시도 생략
3. 10분 이내 반복 재시작 시도 방지 (쿨다운)
4. `docker restart portfolio-app-container`
5. 상태 재확인 후 `[SUCCESS]` 또는 `[FAIL]` 기록

```mermaid
stateDiagram-v2
  [*] --> Healthy
  Healthy --> Healthy: API 응답 정상
  Healthy --> Failed: API 응답 실패
  Failed --> Cooldown: 최근 10분 이내 복구 시도
  Failed --> Restart: 배포 중이 아니고 쿨다운 종료
  Restart --> Healthy: 헬스 체크 성공
  Restart --> Manual: 복구 실패
  Cooldown --> [*]
  Manual --> [*]
```

**실제 검증:** `portfolio-app-container`를 중지했을 때 `[ALERT]`, `[RECOVERY]`, `[SUCCESS]` 기록과 컨테이너 재기동을 확인했습니다. 이벤트 API에서도 `source: recovery` 및 `source: deployment` 항목을 확인했습니다.

## 장애 분석 명령

```bash
# APP
systemctl list-timers --all cloudops-recovery.timer
sudo journalctl -t cloudops-recovery -n 50 --no-pager
sudo journalctl -u cloudops-recovery.service -n 50 --no-pager -l
sudo docker ps -a

# WEB
curl -fsS http://127.0.0.1/api/health
curl -fsS http://127.0.0.1/ops/app/metrics
curl -fsS http://127.0.0.1/ops/app/events
```

## 한계

HTTP 200은 JSON 내용의 정확성까지 보증하지 않습니다. 화면에서 실제 CPU/메모리 수치와 컨테이너·이벤트 값의 일치 여부를 추가 확인했습니다. 별도의 Slack/SNS/이메일 알림은 **구현하지 않았습니다**. 본 프로젝트의 자동 복구는 단일 Docker 컨테이너 재시작이며, EC2·DB 전체 장애의 자동 복구는 아닙니다.
