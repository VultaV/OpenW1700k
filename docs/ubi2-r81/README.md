# W1700K r81 재현과 검사

2026년 12월 26일에 공개된 [ubi2 r39790](https://github.com/w1700k/builds/releases/tag/ubi2_2026.12.25_r39790-f226e4ad60)의 sysupgrade FIT을 입력으로 사용한다. 이 디렉터리는 완성된 이미지에 관리용 패키지를 더하는 절차를 담는다. 전체 OpenWrt를 다시 컴파일하면 다른 바이너리가 만들어질 수 있다.

## 고정 입력

- [BUILD_INPUTS.json](BUILD_INPUTS.json)에 기준 FIT, 원본 트리와 패치, 패키지 5개의 URL 또는 출처, SHA-256을 기록했다. [UniFi 패키지 소스](../../package/network/services/unifi-openwrt)는 기본 커밋과 001~005 패치를 포함한다. 최초 제작에 쓴 r5 APK를 다시 사용한다.
- [OpenWrt 색인](official-index-urls.json)과 [피드 커밋](official-feeds.buildinfo)은 추가 패키지를 검증할 때 사용한 공식 SNAPSHOT의 정보다. Fanboy의 전체 빌드 환경은 공개 FIT의 해시와 소스 커밋으로 고정했다. 두 빌드의 피드 시점이 같다고 가정하지 않는다.
- [릴리스 첨부 파일](https://github.com/VultaV/OpenW1700k/releases/tag/mlo-r81-20261226) 중 r5 APK는 아래 packages/에 넣는다. 공식 4개 APK는 BUILD_INPUTS.json의 origin에서 같은 이름으로 가져온다. 공식 SNAPSHOT 저장소에서 교체된 경우에도 정확한 해시의 보관 사본만 사용한다. 기준 파일 이름은 아래 예시에서 ubi2.itb로 줄였다.

## 실행

OpenWrt 호스트 도구의 apk 3.0.5, fwtool, squashfs-tools 4.7.5(unsquashfs4, mksquashfs4), U-Boot 2026.07(dumpimage, mkimage, fit_check_sign), dtc, Go, Python 3.11과 AArch64용 nm, readelf, objdump를 PATH에 둔다. macOS의 일반 사용자 계정에서 저장소 루트를 기준으로 실행한다.

```sh
export CROSS_COMPILE=aarch64-openwrt-linux-musl-
sh docs/ubi2-r81/repack.sh ubi2.itb packages r81.itb
python3 docs/ubi2-r81/verify.py ubi2.itb r81.itb checks
cmp checks/PACKAGES.manifest docs/ubi2-r81/PACKAGES.manifest
shasum -a 256 r81.itb
```

sha256은 [IMAGE_CHECKS.json](IMAGE_CHECKS.json)의 값과 대조한다. 결과 파일명을 바꾸면 검사 JSON의 image 값도 바뀐다. 검사는 해당 FIT의 커널 주소와 명령 배치에 맞췄다. 다른 빌드에 그대로 사용하지 않는다.

재구성 중 APK 스크립트와 네트워크를 끄고 고정된 패키지만 넣는다. 로컬 APK를 처리하는 apk 옵션에 앞서 각 파일의 SHA-256을 검사한다. 원본에 있는 kmod-nft-bridge를 유지하고 npu-jitter의 자동 실행 링크만 제외한다. 펌웨어에 실제 콘솔 주소, 무선 설정, 로그인 키 또는 채택 기록을 넣지 않는다.

[버전 비교](PACKAGE_AUDIT.json)의 r80_to_r81과 ubi2_vs_official에서 각 값은 항목명에 표시한 순서다. null은 해당 이미지에 패키지가 없음을 뜻한다. [실기 검증 범위와 릴리스 안내](../releases/mlo-r81-20261226.md)를 참고한다.
