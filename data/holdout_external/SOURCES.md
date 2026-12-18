# AUTOSAR Classic Platform 외부 검증 자료

R21-11과 R23-11의 공식 원본을 사용했다. R23-11의 CP_RS 주소는 404여서 동일 릴리즈의 CP_SRS 파일을 사용했다. 다운로드 환경에서 AUTOSAR의 TLS 인증서 체인 검증에 실패해 이 호스트의 인증서 검증을 생략했다. 아래 해시는 수신한 파일의 SHA-256이다.

| 출처 | 문서명 | 릴리즈 | 파일 및 원본 URL | bytes | SHA-256 | 1차 카드 수 | 2차 카드 수 |
|---|---|---|---|---:|---|---:|---:|
| AUTOSAR | Requirements on Ethernet Support in AUTOSAR | R21-11 | [AUTOSAR_SRS_Ethernet.pdf](https://www.autosar.org/fileadmin/standards/R21-11/CP/AUTOSAR_SRS_Ethernet.pdf) | 365775 | ae3b295ded5b06df79c168103497c457628b2a9c801bfe14d2b0cef9591861ed | 145 | 145 |
| AUTOSAR | Requirements on Mode Management | R21-11 | [AUTOSAR_SRS_ModeManagement.pdf](https://www.autosar.org/fileadmin/standards/R21-11/CP/AUTOSAR_SRS_ModeManagement.pdf) | 842199 | 5043d5fd98c4c800d53ea38fc6c1599008b581315e9646e28847b150cb481c67 | 79 | 138 |
| AUTOSAR | Requirements on Watchdog Driver | R21-11 | [AUTOSAR_SRS_WatchdogDriver.pdf](https://www.autosar.org/fileadmin/standards/R21-11/CP/AUTOSAR_SRS_WatchdogDriver.pdf) | 100621 | 272bf9f80588996725d73319958340c6cc2646a6d48035bbd30a378c7cf2fa99 | 10 | 10 |
| AUTOSAR | Requirements on Ethernet Support in AUTOSAR | R23-11 | [AUTOSAR_CP_SRS_Ethernet.pdf](https://www.autosar.org/fileadmin/standards/R23-11/CP/AUTOSAR_CP_SRS_Ethernet.pdf) | 427218 | 265d0e6ee9a539fd292948a69f4d0d37e14a9dc544c0bd17c70c1f161e91b91f | 166 | 166 |
| AUTOSAR | Requirements on Mode Management | R23-11 | [AUTOSAR_CP_SRS_ModeManagement.pdf](https://www.autosar.org/fileadmin/standards/R23-11/CP/AUTOSAR_CP_SRS_ModeManagement.pdf) | 860882 | a202f09c9df4e260ba8c614468096ed8f691bc3add5057a456feda69423fa059 | 138 | 138 |
| AUTOSAR | Requirements on Watchdog Driver | R23-11 | [AUTOSAR_CP_SRS_WatchdogDriver.pdf](https://www.autosar.org/fileadmin/standards/R23-11/CP/AUTOSAR_CP_SRS_WatchdogDriver.pdf) | 109392 | 05196e7a4a249f350a938394a844b8da1ba6533d00919e88feb863226cdcd56c | 10 | 10 |

## 파싱 이력

두 실행 모두 pypdf 7.2.0을 사용했다. 1차에는 제목의 대괄호를 모두 차단해 R21-11 Mode Management의 숫자 문헌 인용이 있는 59건을 누락했다. 2차에는 제목에서 숫자 인용만 허용하고 다른 요구사항 ID는 계속 차단했다. PDF 6권의 SHA-256은 동일하다.

| 단계 | v1 | v2 | 해시 일치 | 변경 후보 | 추가 | 삭제 |
|---|---:|---:|---:|---:|---:|---:|
| 1차 | 234 | 314 | 228 | 5 | 81 | 1 |
| 2차 | 293 | 314 | 228 | 64 | 22 | 1 |

두 JSON은 2차 파싱 결과이며 Track 1 전용이다. 두 판에서 제목 없는 SRS_ModeMgm_09255는 계속 제외된다. 구판 SRS_ModeMgm_09270은 15쪽과 59쪽에 중복되어 첫 정의만 남는다. Track 2는 v2_overlay의 평가용 한국어 가상 OEM 요구서 12건을 별도로 읽는다.
