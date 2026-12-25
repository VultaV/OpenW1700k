# W1700K r81 빌드 검증 기록

2026년 12월 26일 KST · macOS 로컬 오프라인 검증 통과 · 실기 미설치

## 출발점과 변경 범위

- [공개 ubi2 r39790](https://github.com/w1700k/builds/releases/tag/ubi2_2026.12.25_r39790-f226e4ad60) 22,721,343바이트, SHA-256 `3836edfbf91b17eed4cee3ed36d0e5ee471f3713d6096a504dc73ca3d6285e63`을 GitHub 자산 정보와 대조했다. 기준 소스는 [f226e4ad60](https://github.com/OpenWRT-fanboy/OpenW1700k/tree/f226e4ad604af4ffa3c106951503641d130242b0)이다.
- 원본의 패키지 205개를 유지하고 관리용 패키지 5개를 더해 210개다. 원본 파일 중 APK 데이터베이스와 설치 목록 3개만 변경했고 npu-jitter의 시작·종료 링크 2개를 제외했다. 기존 설정 파일과 FlowSense 자체는 유지했다. 진단용 외부 ping이 자동 실행되지 않아 FlowSense의 지터 및 해당 데몬에서 수집하는 CPU 수치가 비어 있을 수 있다.
- 공식 OpenWrt APK 색인 6개를 신뢰하는 SNAPSHOT 공개키로 검증했다. hostapd-utils, kmod-tun, kmod-veth, tailscale의 APK 식별 해시가 서명된 색인과 일치한다. 자체 UniFi r5는 검증해 보관한 APK 해시로 고정했다. 원본 소스에 패치 001~005를 fuzz 0으로 적용했고 Go의 internal/openwrt, internal/device, internal/models 테스트가 통과했다. 실행 파일은 기존 r5와 동일하다.
- 기존 UniFi 상태와 Tailscale 상태의 sysupgrade 보존 경로, init 스크립트 구문, 비어 있는 상태 디렉터리 및 실행 권한을 검사했다. 신규 기본값은 E7 UAPA697, enabled=0, apply=0, 빈 inform URL이다. 기존 설정을 보존하면 기존 enabled와 apply 값이 우선한다.

## 바이너리 검사

| 항목 | 결과 |
|---|---|
| 출력 | 33,940,320바이트, 두 번의 재구성 결과가 바이트 단위로 동일 |
| SHA-256 | `7bfa6af6c9932a536edf396d97364a3b8557376d2b6dde7794e26d1e9d72593a` |
| FIT | W1700K 검사기와 U-Boot 검사 통과. 커널·DTB·루트 파일 시스템의 SHA-1 및 CRC32 대조. 내부 무결성 검사이며 제조사 서명은 확인하지 않음 |
| 대상 | gemtek,w1700k-ubi, airoha/an7581, compat 2.0, AArch64 |
| 커널과 모듈 | Linux 6.18.68, ABI `6.18.68~bc96247fef796cc345375189d8e186c5-r1`, vermagic 일치. 원본 72개와 추가 tun·veth를 합쳐 74개. 커널 내보내기 8,639개와 모듈 간 의존성을 확인했고 3,505개 참조 중 누락 0개 |
| 원본 보존 | 커널·DTB, 기존 모듈 72개, 펌웨어 항목 12개가 ubi2와 동일. CPU boost 기본값 0 |
| 송신 처리 | 원본 mt76, mt7996e 해시 일치. 송신 시각은 skb+72에서 접근. r80의 비정렬 STLR·LDAR 경로 없음 |
| NPU와 RX | 5·6GHz 동시 연결 시 5GHz 우회 파라미터 기본값 1과 흐름 정리 참조 확인. 커널의 PRODUCT_ID 하위 16비트 비교 분기에서 E2 값 2가 수동 보정 대상임을 확인 |
| 플래시와 메모리 | r78과 새 DTB의 NAND 파티션·UBI·factory·EEPROM 및 MAC 셀 배치가 같다. UBI 전체 439 MiB. 커널 압축 해제 범위와 FIT 로드 범위가 겹치지 않으며, 0x81800000에서 읽는 FIT은 0x84000000 예약 영역 시작보다 8,002,720바이트 앞에서 끝난다 |

## 남은 확인

장비 측 sysupgrade -T, 실제 가용 공간, 부팅, 유선·무선 재접속, UniFi 채택 유지, Tailscale 연결과 장기 안정성은 검사하지 않았다. r80에서 재현한 결함은 이 이미지에 없지만 당시 실기 최초 장애 명령은 확인하지 못했다. 설치 전 기존 유선 복구 경로와 설정 백업 및 장비별 레이아웃 확인이 필요하다. 부트로더 또는 파티션을 변경하는 절차는 포함하지 않는다.
