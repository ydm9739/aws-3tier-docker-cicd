# 트러블슈팅 사례집

단순 오류 메시지 나열이 아니라 **증상 → 확인 방법 → 원인 → 조치 → 검증** 순서로 정리했습니다.

## Case 01 — SSH Connection timed out

**증상:** 신규 WEB EC2는 `Running`, 퍼블릭 IPv4와 SSH 키/보안 그룹이 설정됐으나 회사 PC·핫스팟에서 SSH 22 연결 실패.

**진단:** SSH 보안 그룹과 공인 IP 일치 여부 점검 → WEB 서브넷에 연결된 라우팅 테이블 확인.

**원인:** WEB Public Subnet의 `0.0.0.0/0 → Internet Gateway` 경로가 빠짐.

**조치:** `ydm-public-rt`에 IGW 기본 경로 설정, WEB 서브넷 연결 확인.

**검증:** PowerShell SSH 접속 성공, Nginx 설치 후 HTTP 200 응답 확인.

**교훈:** 서버 `Running`과 Public IP만으로 외부 도달성이 보장되지는 않음. 라우팅·SG·NACL을 계층별로 확인할 것.

## Case 02 — 실수로 EC2를 Terminate

**증상:** 다음날 EC2 인스턴스 목록에서 WEB·APP·DB가 사라짐.

**진단:** 서울 리전·필터 확인 → CloudTrail `TerminateInstances` 이벤트 확인 → EBS 볼륨 및 스냅샷 확인.

**원인:** 중지(Stop) 대신 종료(Terminate)한 것으로 파악. 복구용 EBS 볼륨·스냅샷 없음.

**조치:** 기존 VPC/SG/Route Table을 재사용해 EC2 재생성 및 서비스 복구. Termination Protection 사용.

**검증:** WEB SSH/Nginx, APP SSH/Flask, DB SSH/MariaDB를 복구하고 API 응답 재확인.

**교훈:** `Stop`과 `Terminate`를 구분하고 백업·종료 방지 정책을 갖출 것.

## Case 03 — GitHub Actions OIDC AssumeRole 실패

**증상:** Docker 빌드는 성공하지만 `Configure AWS credentials` 단계에서 `Not authorized to perform sts:AssumeRoleWithWebIdentity` 발생.

**진단:** IAM 역할의 Trust Policy `sub` 확인. GitHub 저장소 소유자 이름과 조건이 실제 저장소 정보에 맞지 않음.

**원인:** 잘못된 소유자/저장소 식별 조건으로 OIDC 토큰이 IAM Role을 맡을 수 없었음.

**조치:** 실제 GitHub 계정·저장소 ID 및 `main` 참조를 반영하도록 Trust Policy를 수정. 광범위한 `AdministratorAccess` 권한은 부여하지 않음.

**검증:** GitHub Actions 인증 통과 → S3 아티팩트 업로드 성공.

**교훈:** 인증 오류는 S3 권한 오류와 분리해 원인을 확인해야 함. IAM 권한 확대보다 신뢰 조건 확인이 우선.

## Case 04 — 자동 복구 systemd 203/EXEC

**증상:** `cloudops-recovery.service`가 `status=203/EXEC`, `Exec format error`로 종료.

**진단:** `journalctl -u cloudops-recovery.service -l`에서 실행 단계 오류 확인.

**원인:** 스크립트 실행 형식 문제. 맨 앞 줄 형식 등 직접 실행에 필요한 조건을 충족하지 못한 것으로 판단.

**조치:** Service의 `ExecStart`를 `/usr/bin/bash /usr/local/sbin/cloudops-recovery.sh`로 변경.

**검증:** 서비스 및 Timer 정상 실행, Docker 중지 후 실제 `[ALERT]` → `[RECOVERY]` → `[SUCCESS]` 기록 확인.

**교훈:** `203/EXEC`만 보고 SELinux로 단정하면 안 됨. 상세 오류 문자열로 원인을 구분할 것.

## Case 05 — 설치가 사라진 것으로 보이는 상황

**증상:** `rpm -q nginx`에서 `package nginx is not installed` 출력.

**진단:** 셸 호스트명과 사설 IP로 접속 대상을 확인.

**원인:** WEB이 아닌 DB 서버에서 Nginx 설치 상태를 확인함.

**조치/검증:** 올바른 WEB 호스트에 SSH 접속하여 Nginx 정상 확인.

**교훈:** 다중 호스트 운영에서는 명령 실행 전에 `hostname`, `hostname -I`로 대상 인스턴스를 확인할 것.

## 증빙 첨부 시 주의

실제 CloudTrail/Actions 오류 캡처, 정상 응답, 브라우저 대시보드 등은 `screenshots/`에 추가할 수 있습니다. **AWS 계정 번호, 개인 공인 IP, 키/토큰, 로그인 정보, 민감한 로그**는 가려서 업로드하세요.
