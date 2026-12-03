# 인프라 아키텍처 및 접근 제어

## 목적

WEB/APP/DB를 논리적으로 분리해 외부에서 데이터베이스에 직접 도달하는 경로를 만들지 않고, 지정한 서비스 통신만 허용하는 3-Tier 아키텍처를 실습했습니다. AWS VPC 내 통신 경로에는 VPC 기본 라우팅, Subnet Route Table, Security Group을 적용했습니다.

## 네트워크 구성

| 리소스 | CIDR / 설정 | 역할 |
|---|---|---|
| VPC | `10.20.0.0/16` | 3-Tier 분리된 가상 네트워크 |
| WEB Subnet | `10.20.1.0/24` | Public, IGW 기본 경로 |
| APP Subnet | `10.20.2.0/24` | Private, 인터넷 기본 경로 없음 |
| DB Subnet | `10.20.3.0/24` | Private, 인터넷 기본 경로 없음 |
| Public Route Table | local + `0.0.0.0/0 → IGW` | WEB 외부 통신 |
| Private Route Table | local + S3 prefix list → Gateway Endpoint | APP/DB의 S3 접근 |

### 통신 흐름

```mermaid
sequenceDiagram
  autonumber
  participant Browser as 허용된 클라이언트
  participant WEB as WEB / Nginx
  participant APP as APP / Docker Flask
  participant DB as DB / MariaDB
  Browser->>WEB: GET /api/servers (HTTP 80)
  WEB->>APP: GET /servers (TCP 5001)
  APP->>DB: SELECT servers (TCP 3306)
  DB-->>APP: 조회된 3개 레코드
  APP-->>WEB: JSON
  WEB-->>Browser: JSON 응답
```

## Security Group 허용 정책

| 적용 대상 | 인바운드 | 소스 | 이유 |
|---|---|---|---|
| WEB | TCP 80 | 관리자 및 지인 공인 IPv4 `/32` | 대시보드·API 접근 |
| WEB | TCP 22 | 관리자의 공인 IPv4 `/32` | SSH 접속 |
| APP | TCP 5001 | WEB 보안 그룹 | Docker 애플리케이션 |
| APP | TCP 19100 | WEB 보안 그룹 | 운영 메트릭·이벤트 |
| DB | TCP 3306 | APP 보안 그룹 | SQL 조회 |
| DB | TCP 19100 | WEB 보안 그룹 | 운영 메트릭 |
| APP/DB | TCP 22 | WEB 보안 그룹 | SSH ProxyJump 경유 관리 |

초기 APP :5000 Gunicorn 인바운드 규칙은 Docker 전환 후 미사용일 수 있으므로 실습 종료 전 확인·정리가 필요합니다. 실제 인바운드 규칙은 AWS 콘솔에서 최종 재점검해야 합니다.

## 관리 접근과 S3

- 관리 PC의 SSH 개인키는 로컬에서 보관하고, APP/DB는 `ProxyJump aws-web`으로 접속합니다.
- APP/DB는 공인 IP 없이 운영됩니다.
- NAT Gateway를 만들지 않고, Private Route Table에 연결된 **S3 Gateway Endpoint**를 사용합니다. 이는 S3 접근 경로를 제공할 뿐, 모든 인터넷 트래픽을 허용하지 않습니다.
- GitHub Actions는 GitHub OIDC와 지정 브랜치에 제한된 IAM Role을 통해 S3에 업로드하고, APP EC2는 인스턴스 역할의 `s3:GetObject` 권한으로 아티팩트를 다운로드합니다.
- 모니터링 에이전트는 WEB의 `127.0.0.1:19100`, APP/DB의 사설 주소 `:19100`으로만 수신합니다.

## 호스트 IP 관련 주의

현재 재구축 후 확인한 APP/DB IP는 각각 `10.20.2.199`, `10.20.3.152`였습니다. 이는 **인스턴스 변경 시 바뀔 수 있는 환경별 값**으로, 신규 구축 시 콘솔에서 다시 확인합니다. WEB 공인 IP는 고정된 값으로 기록하지 않습니다.

## 설계 한계

- 단일 WEB/APP/DB 인스턴스 구성으로 **고가용성(HA)** 을 구현한 것은 아닙니다.
- 현재 공개 엔드포인트는 HTTP/80이며, TLS·로그인 인증을 구현하지 않았습니다.
- Private APP의 S3 접근에는 Gateway Endpoint가 연결된 라우팅 테이블이 필요합니다.
- 모니터링 수집기는 별도 인증 없는 읽기 API이므로 VPC/보안 그룹으로 접근을 제한해야 합니다.
