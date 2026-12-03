# Docker CI/CD 설계 및 검증

## 목표

개발자가 `main` 브랜치에 코드를 반영하면 **자동 빌드 → S3 아티팩트 저장 → Private APP 자동 감지 → 새 컨테이너 배포 → 헬스 체크**까지 실행하도록 구성했습니다.

```mermaid
flowchart LR
    A["main 브랜치 Push"] --> B["GitHub Actions<br/>docker build"]
    B --> C["docker save + gzip"]
    C --> D["IAM OIDC 임시 인증"]
    D --> E[("Private S3 Bucket<br/>releases/portfolio-app.tar.gz")]
    E --> F["APP EC2 IAM Role<br/>S3 GetObject"]
    F --> G["systemd Timer<br/>5분 주기 변경 확인"]
    G --> H["Candidate :5002<br/>health + DB 조회"]
    H --> I{"검증 성공?"}
    I -->|Yes| J["현재 컨테이너 교체<br/>APP :5001"]
    I -->|No| K["기존 서비스 유지"]
    J --> L{"배포 후 상태 정상?"}
    L -->|Yes| M["ETag 상태 기록"]
    L -->|No| N["이전 컨테이너 복구 시도"]
```

## 구축 방식

| 단계 | 구현 |
|---|---|
| GitHub Actions | `main` push 및 수동 실행으로 Docker 이미지 빌드 |
| 인증 | `sts:AssumeRoleWithWebIdentity` / OIDC, 액세스 키 없음 |
| 저장 | S3 private 버킷의 `releases/portfolio-app.tar.gz` |
| Private 연결 | APP EC2 IAM Role + S3 Gateway Endpoint |
| 배포 감지 | `portfolio-auto-deploy.timer`, 약 5분 간격 |
| 사전 검사 | 후보 컨테이너의 `/health`, `/servers` 조회 |
| 운영 전환 | Nginx → APP 내부 `:5001` 포트의 새 컨테이너 |
| 복구 설계 | 이전 컨테이너를 `portfolio-app-rollback`으로 유지해 실패 시 재시작 시도 |

**검증된 결과:** GitHub Actions 빌드 성공, OIDC 인증 후 S3 업로드 성공, APP 측 다운로드 성공, `release=v2` 코드 변경 후 API에 새 버전 표시됨.

## 인증 정책 요약

GitHub Actions Role: 저장소와 `main` 브랜치 조건을 가진 OIDC 신뢰 정책 + 특정 버킷 `releases/*`에 `s3:PutObject`.

APP EC2 Role: 해당 릴리스 객체 하나에 `s3:GetObject`.

실제 계정번호, IAM Role ARN, S3 버킷 이름은 공개 문서에서 일반화했습니다. 콘솔의 현재 정책이 설계와 동일한지는 배포 시 별도 확인이 필요합니다.

## 주요 운영 명령어

APP 서버에서:

```bash
systemctl list-timers --all portfolio-auto-deploy.timer
sudo journalctl -u portfolio-auto-deploy.service -n 50 --no-pager
sudo docker ps -a --format 'table {{.Names}}\t{{.Status}}'
```

S3 파일 버전 조회 시 ETag는 **변경 감지 목적**으로만 사용했습니다. ETag가 콘텐츠 SHA-256과 동일하다는 뜻은 아닙니다.

## 알려진 제약

- 현재는 **5분 주기 폴링**으로 자동 배포되며 GitHub가 APP에 즉시 푸시하는 형태가 아닙니다.
- 새 버전 전환 시 APP `:5001`에 짧은 중단이 있을 수 있습니다(무중단 배포 아님).
- 기존 컨테이너를 복구하도록 작성했지만 **실패를 인위적으로 발생시켜 롤백 성공을 검증한 실험 기록은 아직 없습니다.**
- ETag만으로 서명/해시 무결성을 검증하지 않습니다. 추후 SHA-256 검증·아티팩트 버전 관리가 필요합니다.
- 배포 스크립트는 EC2 내에 생성했으며, 이 문서 패키지 자체에 운영 중 스크립트 원문을 포함하지 않았습니다.
