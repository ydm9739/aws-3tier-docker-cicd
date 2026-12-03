# 보안 설계 · 공개 범위 · 남은 과제

## 구현된 통제

- WEB만 Public Subnet·퍼블릭 IPv4를 사용하고 APP/DB는 Private Subnet 사용
- Security Group 참조로 WEB→APP :5001, APP→DB :3306, WEB→APP/DB :19100 허용
- SSH :22는 관리자 IP 및 WEB 경유 Private EC2 접근으로 제한
- DB `portfolio_app` 계정은 APP 호스트 출발만 허용하고 `portfolio_db`에 SELECT 권한만 부여
- GitHub Actions는 IAM OIDC를 통해 임시 자격 증명 사용, 저장소·브랜치 조건과 S3 업로드 범위 제한
- APP EC2 역할은 필요한 릴리스 S3 객체 다운로드 권한만 부여
- `.env`, `docker.env`, SSH 개인키는 GitHub에 업로드하지 않음
- Docker 앱/DB 장애와 운영 정보는 허용된 WEB 공인 IP에서만 접근

## 현재 보안 한계 — 반드시 구분

| 항목 | 현재 상태 | 개선 방향 |
|---|---|---|
| 웹 전송 | HTTP/80, IP 허용목록 | HTTPS/TLS 적용 |
| 사용자 인증 | 대시보드 별도 로그인 없음 | 인증·권한 부여 도입 |
| 모니터링 수집기 | VPC 내부 읽기 API, 별도 토큰 없음 | 인증 프록시, TLS, 비root 권한 검토 |
| CI/CD 아티팩트 | ETag 변경 감지 | SHA-256/서명 검증·버전 관리 |
| 자동 배포 | 5분 폴링, 단일 앱 교체 | 무중단 교체, 실패 주입 롤백 테스트 |
| AWS 운영 | EC2 3대 단일 구성 | 백업·복구, HA, 감사 로그 개선 |
| 알림 | 대시보드·journal 이벤트만 | 외부 알림 연동은 **사용자 선택으로 범위 제외** |

현재의 공인 IP `/32` 통제는 개인을 인증하는 방식이 아닙니다. 동일 NAT의 다른 이용자는 같은 공인 IP를 사용할 수 있고, HTTP는 암호화되지 않습니다. 대시보드에 민감한 개인·기업 데이터는 넣지 마세요.

## GitHub 공개 전 점검

- [ ] `.pem`, `.key`, `id_rsa`, AWS Access Key / Secret Key가 없다.
- [ ] `.env`, `docker.env`, SQL 백업·아티팩트 파일이 없다.
- [ ] CloudTrail/IAM/AWS Console 스크린샷에서 계정 ID, 메일, 공인 IP, 토큰을 가렸다.
- [ ] `/ops/` API 및 대시보드는 허용된 공인 IP로 제한돼 있다.
- [ ] WEB SG의 `0.0.0.0/0`·`::/0` 불필요한 허용 규칙이 없다.
- [ ] APP 구형 5000 포트 등 미사용 SG 규칙이 남지 않았는지 확인했다.
- [ ] README에 적은 테스트 성과를 실제 로그/스크린샷으로 설명할 수 있다.
