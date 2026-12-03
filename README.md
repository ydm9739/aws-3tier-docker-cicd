# YDM CloudOps

### AWS 기반 보안형 3-Tier 인프라 · Docker CI/CD · 실시간 운영 모니터링

> **Project status:** 구축·통합 검증 완료 / 데모·포트폴리오 용도  
> **Environment:** AWS Seoul (`ap-northeast-2`) · Amazon Linux 2023 · GitHub Actions  
> **Focus:** 서버/클라우드 운영, 네트워크 접근 제어, 컨테이너 배포 자동화, 장애 관측·복구

## 프로젝트 소개

단순 웹 서버 실행을 넘어, **보안 경계가 있는 3-Tier 인프라에서 애플리케이션 배포와 운영까지 연결**하는 개인 실습 프로젝트입니다. WEB/APP/DB를 각기 다른 서브넷으로 분리하고, Nginx → Docker 기반 Flask → MariaDB 통신을 구성했습니다. GitHub에 코드를 반영하면 Docker 이미지가 자동 빌드되어 S3에 업로드되고, Private APP 인스턴스가 변경을 감지하여 새 버전을 배포합니다. 대시보드에서는 실제 인프라 메트릭과 배포·자동 복구 이벤트를 확인할 수 있습니다.

**핵심 구현:** 3-Tier 네트워크 격리 · Security Group 최소 허용 · Private EC2 SSH ProxyJump · S3 Gateway Endpoint · OIDC/IAM 인증 · Docker CI/CD · 서버/컨테이너 메트릭 · 장애 자동 재시작

## 아키텍처

```mermaid
flowchart TB
    U["허용된 사용자 / 관리자<br/>공인 IP 허용목록"]
    GH["GitHub Repository<br/>app.py · Dockerfile"]
    GHA["GitHub Actions<br/>Docker 이미지 빌드"]
    S3[("Amazon S3<br/>릴리스 아티팩트")]

    subgraph AWS["AWS · VPC 10.20.0.0/16 · Seoul"]
      IGW["Internet Gateway"]
      subgraph PUBLIC["Public Subnet · 10.20.1.0/24"]
        WEB["WEB EC2<br/>Nginx :80 / Dashboard"]
      end
      subgraph PRIVATE_APP["Private APP Subnet · 10.20.2.0/24"]
        APP["APP EC2<br/>Docker / Flask :5001"]
        DEPLOY["systemd Timer<br/>이미지 변경 감지·배포"]
        REC["Recovery Timer<br/>상태 점검·재시작"]
      end
      subgraph PRIVATE_DB["Private DB Subnet · 10.20.3.0/24"]
        DB[("DB EC2<br/>MariaDB :3306")]
      end
      VPCE["S3 Gateway Endpoint<br/>Private Route Table"]
    end

    U -->|"HTTP :80 · IP 제한"| IGW --> WEB
    WEB -->|"API 프록시 :5001"| APP
    APP -->|"SELECT :3306"| DB
    WEB -.->|"모니터링 :19100"| APP
    WEB -.->|"모니터링 :19100"| DB
    GH --> GHA -->|"OIDC / IAM PutObject"| S3
    S3 -->|"IAM GetObject"| VPCE --> DEPLOY
    DEPLOY --> APP
    REC --> APP
```

> 이 그림은 구축된 **논리 아키텍처**입니다. 현재 HTTP 접속은 허용된 공인 IP로만 제한합니다. 운영 환경 수준의 HTTPS·사용자 인증은 아직 별도로 구축하지 않았습니다.

## 기술 스택과 역할

| 영역 | 기술 | 역할 |
|---|---|---|
| 클라우드·네트워크 | AWS EC2, VPC, Subnet, Route Table, IGW, Security Group | Public/Private 분리 및 허용 포트 제어 |
| Private 리소스 접근 | SSH ProxyJump, S3 Gateway Endpoint | 사설 APP/DB 관리와 NAT Gateway 없는 S3 연결 |
| WEB | Nginx | 정적 대시보드 제공, `/api/` 및 `/ops/` 리버스 프록시 |
| APP | Amazon Linux 2023, Docker, Flask, Gunicorn, PyMySQL | REST API·DB 조회·컨테이너 기반 실행 |
| DB | MariaDB | 실습 데이터와 APP 전용 조회 계정 |
| CI/CD | GitHub Actions, OIDC, IAM, S3, systemd Timer | 빌드, 아티팩트 보관, 변경 감지·자동 배포 |
| 관측·복구 | Python 표준 라이브러리, `docker stats`, systemd journal, Timer | 실제 자원 정보, 배포/복구 이벤트, 장애 자동 재시작 |

## 운영 화면에서 확인할 수 있는 내용

| 구분 | 수집·표시 범위 | 데이터 특성 |
|---|---|---|
| 호스트 | WEB·APP·DB의 CPU/메모리/디스크·서비스 상태 | 실제 측정값 |
| Docker | APP 컨테이너 Up 여부, CPU·메모리·네트워크 I/O | 실제 컨테이너 통계 |
| API/DB | `/api/health`, `/api/servers`, 응답시간 | 실제 요청 결과 |
| 배포/복구 이벤트 | `[SUCCESS]`, `[FAIL]`, `[ROLLBACK]`, `[ALERT]`, `[RECOVERY]` | systemd journal 기반 필터링 |
| DB의 `servers.status` | 예: `running` | **직접 입력한 실습 데이터. 실제 가용성 아님** |

> 네트워크 RX/TX는 호스트 부팅 이후 **누적 바이트**이며 초당 네트워크 처리량이 아닙니다. 대시보드의 CI/CD 이력은 APP 배포 journal을 보여주며 GitHub Actions 작업 상태를 직접 조회하지 않습니다.

## 주요 검증 결과

| 실습 | 관찰한 결과 |
|---|---|
| WEB → APP → DB | `/api/health`와 `/api/servers` 정상 조회, DB 3개 행 확인 |
| Nginx → Docker 전환 | Docker 애플리케이션 응답 확인 후 기존 Gunicorn 중지 |
| APP 재부팅 | Docker `unless-stopped` 자동 재기동과 API 정상 조회 확인 |
| CI/CD 전체 흐름 | GitHub에서 `/health`의 `release=v2` 커밋 후 대시보드/API에서 v2 확인 |
| 3계층 모니터링 | `/ops/web/metrics`, `/ops/app/metrics`, `/ops/db/metrics`, `/ops/app/events` 모두 HTTP 200 및 데이터 표시 확인 |
| 장애 복구 | APP 컨테이너 중지 → `[ALERT]` → `[RECOVERY]` → `[SUCCESS]` 로그 확인 |
| 외부 접속 | 허용된 지인의 공인 IP를 HTTP 규칙에 추가한 후 대시보드 접속 확인 |

**검증의 한계:** 새 버전 배포 성공과 장애 재시작은 실제 확인했습니다. 배포 실패를 강제로 유발하는 **자동 롤백 실패 경로 시험**은 별도로 완료했다고 주장하지 않습니다. 장기 가용성·부하 테스트 수치도 측정하지 않았습니다.

## 프로젝트에서 해결한 문제

- **EC2 SSH Timeout:** Public Subnet의 Internet Gateway 기본 경로가 빠져 외부 접근 불가 → `0.0.0.0/0 → IGW` 경로 및 서브넷 연결 확인 후 해결
- **EC2 실수 종료:** `Stop` 대신 `Terminate` 실행으로 초기 인스턴스 소실 → 환경 재구축, Termination Protection 적용
- **OIDC 인증 거부:** `sts:AssumeRoleWithWebIdentity` 실패 → 잘못된 GitHub 저장소 소유자 및 `sub` 조건 수정 후 S3 자동 업로드 성공
- **복구 서비스 203/EXEC:** 스크립트 실행 형식 오류 → systemd에서 Bash를 명시해 해결, 이후 컨테이너 중지·자동 복구 검증

상세한 관찰 증상·점검 순서·해결 근거는 [트러블슈팅 문서](docs/troubleshooting.md)에 정리했습니다.

## 문서

| 문서 | 내용 |
|---|---|
| [인프라 설계](docs/architecture.md) | 네트워크, 통신, 보안 경계 |
| [CI/CD 및 배포](docs/ci-cd.md) | GitHub OIDC → S3 → Private APP 배포 |
| [모니터링 및 자동 복구](docs/observability.md) | 메트릭 수집·이벤트·장애 감지 |
| [운영 Runbook](docs/operations.md) | 기동, 점검, 중지, 장애 조치 |
| [트러블슈팅](docs/troubleshooting.md) | 실제 겪은 장애와 해결 과정 |
| [보안 및 한계](docs/security.md) | 공개 범위·비밀정보·향후 보완점 |
| [증빙 자료 가이드](screenshots/README.md) | 실제 AWS/GitHub 화면 캡처 추가 방법 |

## 저장소 구조

```text
aws-3tier-docker-cicd/
├── app.py                       # 기존 Flask 애플리케이션
├── Dockerfile                   # 기존 Docker 빌드 설정
├── requirements.txt             # 기존 Python 의존성
├── .github/workflows/           # 기존 GitHub Actions 설정 (유지)
├── README.md                    # 이 문서
├── .gitignore
├── docs/
│   ├── architecture.md
│   ├── ci-cd.md
│   ├── observability.md
│   ├── operations.md
│   ├── troubleshooting.md
│   └── security.md
└── screenshots/
    └── README.md
```

배포/복구 스크립트 및 수집기 서비스 설정 일부는 현재 **EC2 인스턴스에 배포되어 있습니다**. 이 패키지는 GitHub용 문서이며 해당 서버의 실제 파일을 내려받아 저장소에 추가한 것은 아닙니다.

## 보안과 사용 범위

현재는 **IP 허용목록 기반 실습 환경**입니다. 공개 인터넷에 누구나 접근하는 상용 서비스와 동일한 보안 수준은 아닙니다. 관리자 인증/HTTPS, 배포 원자성 및 운영용 비밀 관리, 변경 이력 저장, 백업/복구 검증 등은 후속 개선이 필요합니다. `.env`, `docker.env`, SSH 개인키, AWS 액세스 키, 내부 배포 아티팩트는 저장소에 포함하지 않습니다.

© 2026 YDM · 개인 인프라 실습 및 포트폴리오
