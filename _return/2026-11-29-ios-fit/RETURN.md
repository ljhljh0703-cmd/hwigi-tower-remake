# iPhone Safari 전투 화면 맞춤

`26760c0`과 수정 후보 `14ca2f8`에서 같은 2층 가면 사제 전투를 열었다. 동전은 1개, 특전은 짝수 서약, 첫 턴의 주사위는 1·4·4, 보유 아이템은 저울 1개다.

1. 모바일 전투는 `dvh`와 `visualViewport.height` 중 작은 값을 쓰고 사방의 안전 영역을 반영한다. iPhone Safari 26 이상에서 브라우저 막대가 보고된 높이 안에 그려지는 경우에 대비해 하단 84px 중 이미 줄어든 높이를 뺀 만큼 확보한다. 두 iPhone 모형에서 버튼 하단이 72px 올라갔다. 세 버튼의 높이는 모두 44px, 막대와의 간격은 8px였다. [WebKit 안전 영역 설명](https://webkit.org/blog/7929/designing-websites-for-iphone-x/) · [Safari 플로팅 막대 사례](https://bugs.webkit.org/show_bug.cgi?id=299003)
2. 체크와 특전·상태 아이콘은 각 주사위 안쪽으로 옮겼다. 해금 칩은 실제 진행 문구가 뜰 때만 자리를 차지한다.
3. 아이템 하나는 모바일 주사위 줄 왼쪽에 놓는다. 여러 개는 모든 아이템을 바로 고를 수 있도록 전체 폭 목록에 놓는다. 주사위 자리는 화면 폭이 허용할 때 한 줄로 정리했고, 하단 컨트롤 위에는 실제 해금 칩에 필요한 여백만 남겼다. 모바일 배치 중 하층 체력 패널은 발 기준선에서 40px 아래에서 8px 아래로 옮겼다.
4. 상단 특전은 테두리 없는 아이콘으로 표시한다. 이름·수치와 효과는 탭 도움말 및 접근성 이름에서 읽을 수 있다. 동전·층·턴과 설정 도구의 간격을 맞췄다.
5. 주사위를 선택한 채 대기할 때는 점선이 없다. 실제로 끌기 시작하면 놓을 수 있는 칸에만 점선을 표시한다. 공격 전용 주사위를 방어 칸 위로 끌었다 놓아도 방어 칸에 표시나 배치가 생기지 않았다.

## 화면 비교

| 화면 | 수정 전 | 수정 후 |
| --- | --- | --- |
| WebKit iPhone 13 · 390×844 | [전](before/webkit-iphone-13.png) | [후](after/webkit-iphone-13.png) |
| WebKit iPhone 15 · 393×852 | [전](before/webkit-iphone-15.png) | [후](after/webkit-iphone-15.png) |
| 390×844 | [전](before/390x844.png) | [후](after/390x844.png) |
| 320×568 | [전](before/320x568.png) | [후](after/320x568.png) |
| 1440×900 | [전](before/1440x900.png) | [후](after/1440x900.png) |

WebKit 사진의 주소 영역과 하단 도구 막대는 실기기 원본의 위치를 재현한 테스트 모형이다. WebKit이 막대에 가려진 부분을 높이에 포함하는 경우와 `visualViewport`에서 빼는 경우를 각각 검사했다. 다섯 장면에서 스크롤 없이 전투 컨트롤이 화면에 들어왔다. [수정 전 화면 좌표](layout-before.json) · [수정 후 화면 좌표](layout-after.json) · [모형 재현 코드](../../smoke/ios-fit-fixture.mjs)

## 검증

- 로컬 빌드와 단위 테스트 197개 통과. 아이템 패널과 주사위 입력 스모크 20개가 통과했다. 모바일 두 해상도에서 자동 에고와 수동 배치의 가시 골렘 정확 방어를 재생했다. 룰렛 정지 전후에 전장 그림이 동일했고 반격이 적용됐다.
- WebKit에서 각 iPhone 모형 내 해금 안내를 열고 닫았으며, 재굴림과 턴 끝내기를 눌러 2턴까지 진행했다. 보고되는 표시 높이를 실행 중 0·38·76px 줄였다가 되돌릴 때도 버튼은 막대 위 8~12px에 머물렀다. `npx playwright test --config playwright.ios.config.mjs`로 네 가지 조합의 기본 동작을 재현할 수 있다.
- Linux WebKit에서 한글 글꼴을 확인하고 iPhone 13·15 모형 스모크 4개를 통과했다. [Linux WebKit 검증](https://github.com/ljhljh0703-cmd/hwigi-tower-remake/actions/runs/46206420669/job/141170052654)
- Linux Chromium 전체 스모크 200개를 통과했다. [Linux Chromium 검증](https://github.com/ljhljh0703-cmd/hwigi-tower-remake/actions/runs/46206420669/job/141170052513)
- 1~19층 등반 봇 4,096회 출력이 기준판의 결과와 일치했다. SHA-256은 `450499c6ef7878631701b60801ca6739d03d678b62bab51f2791209d41d4be64`다.
