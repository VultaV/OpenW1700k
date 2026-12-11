# r77 · W1700K MLO·절전 수정

r76을 기준으로 W1700K의 MT7996 드라이버에 적용 가능한 upstream 수정 6건을 백포트했습니다.

- MLO 단말의 절전 상태 비트맵이 일반 단말의 절전 상태를 덮지 않도록 했습니다. 드라이버 리셋 후 남은 절전 상태를 지우고 송신 큐를 다시 열 수 있게 했습니다. [절전 비트맵](https://github.com/openwrt/mt76/commit/4bbb6457ff86f1aa7ae76368dc148b9fc9176811) · [리셋 후 절전 상태](https://github.com/openwrt/mt76/commit/e3cc87292ff97a0352be3748fe9624f790812c51)
- TWT 협상 이벤트와 실제 절전 상태를 구분하고, 협상 실패와 단말 제거·재시작 때 추적 상태를 정리합니다. [TWT 절전 수정](https://github.com/openwrt/mt76/commit/742a17ccb29e7fd0d0ef950ca5264ef78dd4d1aa)
- MLO의 각 링크가 해당 대역의 HE 설정을 쓰도록 했고, EMLSR 모드를 바꾸기 전에 단말의 EML 전환 지연을 펌웨어에 전달합니다. [링크별 HE 설정](https://github.com/openwrt/mt76/commit/6a3697d79d0ded30719454744aeede1c9018f9e5) · [링크별 HE 기능](https://github.com/openwrt/mt76/commit/29b1b9e6d3592616e279401e29141f99df96286b) · [EML 타이밍](https://github.com/openwrt/mt76/commit/ff5cbe8529afc151392427a2e0a055adca795ab4)

대상은 Gemtek W1700K UBI2입니다. 커널 ABI는 `6.18.64-w1700k-mlo-r75`이고 mt76 패키지는 r47입니다. Tailscale 1.104.7, UniFi 0.3.0 포트, r76 NPU 펌웨어와 5GHz NPU 우회 패치, 기존 EMLSR 설정 기본값을 유지합니다.

TTLM 송신 재개 수정은 별도의 PEER_MLD·ATTLM/TTLM 지원이 필요해 보류했습니다. 6GHz 송신 큐 정체의 재발 여부와 MLO 처리량은 장비 설치 후 검증이 남아 있습니다.


## 빌드 검증

- 전체 빌드, FIT·UBI2 구조 및 모듈 75개의 ABI 검사를 통과했습니다. r76과 비교해 커널·DTB 및 74개 모듈의 해시가 동일했고, `mt7996e.ko`만 달라졌습니다.
- 절전 이벤트 48개 조합, 링크별 HE 조회 13개 조합, 리셋·TWT 정리와 MCU 명령 순서를 호스트에서 확인했습니다.
- Tailscale·UniFi 실행 파일 해시와 부팅·설정 보존 구성을 확인했습니다. NPU·무선 펌웨어 해시도 r76과 일치합니다. 이미지 SHA-256은 첨부 `SHA256SUMS`에 있습니다.
