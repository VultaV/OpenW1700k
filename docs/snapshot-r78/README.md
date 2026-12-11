# r78 · W1700K SNAPSHOT + Tailscale·UniFi

12월 11일 공개된 W1700K UBI2용 SNAPSHOT `r39211-71e024a7c1` 이미지에 두 관리 서비스와 의존성을 추가했습니다. 커널 6.18.66, mt76 `d51a5f8f`, TTLM 송신 재개 수정, DTB 및 원본 무선·NPU 바이너리를 그대로 사용합니다. [원본 빌드](https://github.com/w1700k/builds/releases/tag/SNAPSHOT_2026.12.11_r39211-71e024a7c1)

- Tailscale 1.106.4와 W1700K용 UniFi 0.3.0 포트를 포함합니다. UniFi는 기존 MLO·국내 6GHz 포트와 동일한 실행 파일입니다. [UniFi 포트 소스](https://github.com/VultaV/OpenW1700k/tree/mlo-r77-20261211/package/network/services/unifi-openwrt)
- 의존성은 해당 SNAPSHOT ABI용 `kmod-tun`, `kmod-veth`, `kmod-nft-bridge`, `hostapd-utils`입니다. 원본 165개 패키지가 보존됐습니다.
- FIT와 UBI2 검사를 통과했습니다. 원본 커널·DTB와 커널 모듈 60개의 해시가 일치하고, 같은 입력으로 재빌드한 이미지의 SHA-256도 일치합니다.
- Tailscale과 UniFi의 부팅 시작 링크 및 상태 보존 경로를 확인했습니다. 실제 공유기에서 설치, 부팅, 기존 등록 상태 복원과 무선 동작을 검증하기 전인 시험판입니다.

대상은 `gemtek,w1700k-ubi`, 호환 버전은 UBI2 `2.0`, 커널 패키지 ABI는 `6.18.66~e5c053a239236223db63fa5665c6cded-r1`입니다.

## 이미지 다시 만들기

`BUILD_INPUTS.json`에 기록된 SNAPSHOT과 6개 APK를 준비합니다. 공식 APK는 OpenWrt 서명 인덱스의 패키지 해시와 대조했습니다. 커스텀 UniFi는 r77 W1700K 포트에서 빌드한 APK이며 실행 파일은 r77 배포 이미지와 일치합니다.

`apk`, `mksquashfs4`(4.7.5), `unsquashfs4`, `dumpimage`, `mkimage`, `dtc`, `fwtool`, `python3`가 실행 경로에 있어야 합니다.

```sh
docs/snapshot-r78/repack.sh original-sysupgrade.itb apk-inputs/ r78-sysupgrade.itb
```

기존 SNAPSHOT이 사용하던 버전과 패키지 피드를 보존했습니다. 빌드 식별자는 이미지 메타데이터의 `w1700k_addon_release`와 루트 파일시스템의 `/etc/w1700k-addon-release`에 있습니다.
