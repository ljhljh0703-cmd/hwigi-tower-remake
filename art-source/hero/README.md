# 회귀탑 플레이어 · Fantasy Warrior

LuizMelo가 제작한 2D 검사 스프라이트다. 작가는 [공식 배포 페이지](https://luizmelo.itch.io/fantasy-warrior)와 원본 ZIP 안의 License.txt에서 무료·상업 이용이 가능한 CC0로 제공한다. 이 패키지의 Fantasy-Warrior.zip은 다운로드한 원본 파일이다.

## 게임에서 바뀐 부분

작가 시트의 셀은 162×162다. 게임용 그림은 104×60이다. 대부분 원본 (45, 44)에서 잘랐고, 어깨 뒤로 높이 든 칼은 왼쪽의 날끝까지 담도록 (26, 44)에서 잘랐다. 발 피벗은 (36, 57)이다. 대기는 Idle 시트의 10프레임 전체를 순서대로 115ms씩 재생하고, 모션 감소 설정에서는 첫 프레임을 표시한다.

편집 파일에는 24개 키가 있다. 보통 속도의 일반 검격은 아래 두 전신 그림을 사용한다. 첫 그림을 유지하다 낮은 타점으로 전환하고 그 그림에 여운을 준다. 각 그림에서 손·팔·검날은 원작자가 함께 그린 위치를 그대로 유지한다. 원본 프레임 번호와 좌표는 모두 0부터 센다.

| 자세 | Attack3 전신 셀 | 원본 영역 왼쪽 위 | 장갑 옆 강철 픽셀 | 칼끝 |
| --- | ---: | --- | --- | --- |
| `attack-prepare` 머리 위로 들기 | 3 | (26, 44) | (27, 11) | (1, 2) |
| `attack` 낮은 타점·여운 | 7 | (45, 44) | (57, 43) | (81, 50) |

낮은 셀에 떨어져 있는 청록색 효과 픽셀은 게임 렌더러의 참격과 분리해 제외한다. 검 끝의 살짝 휜 부분은 원작의 대기·달리기와 낮은 타점에도 있는 무기의 모양이다. 두 컷의 바닥 마지막 불투명 행은 y=56이다. 이전 편집 키 `step`, `attack-descend`, `attack-follow`는 아틀라스에 보존되어 있다. 일반 내려베기의 실제 호출과 타이밍은 `src/arena.ts`에 있다.

골렘 패리·반격의 소형 검사 행은 전용 합성 타점에 맞춘 Attack2·Run 접근 셀을 쓴다. 게임의 슬라임 방어·피격 접점과 검격의 칼끝은 src/hero-geometry.json에, 다른 높이의 입사 공격 접점은 src/hero-contact-rows.json에 있다.

## 편집과 다시 내보내기

hero.aseprite 안에 24개의 이름 있는 키가 있다. 원작자는 평면 PNG 시트로 배포했다. 여기서 제공하는 8개의 편집 레이어는 그 시트를 용도별로 분리한 것이다. vendor_frames.py의 POSES에 원본 시트 이름, 0부터 세는 프레임 번호, 회전각이 있다. 변경 전후를 같은 셀에서 확인할 수 있다.

게임 루트에서 다음 명령을 실행한다. Python 3, Pillow, NumPy가 필요하다. `verify_art.py`는 실제 게임의 높은 자세와 낮은 자세 전체를 원본 ZIP과 픽셀 단위로 대조한다. 팔이나 손의 방향만 틀어진 경우도 검출하며, 각 그림이 자르기 영역 안에 통째로 들어가는지 확인한다.

```sh
# 배포 원본을 기준으로 새 폴더에 출력
python art-source/hero/build_actor.py build/warrior-preview
# 편집한 Aseprite를 게임에 적용
python art-source/hero/build_actor.py --edited art-source/hero/hero.aseprite --install
python scripts/verify_art.py
npm run build
```

Aseprite의 레이어 이름·순서와 키 태그를 유지한다. 검을 옮기면 hero.json에서 해당 프레임의 grip, guard, tip을 함께 이동한다. 검이 보이지 않는 쓰러짐 키의 tip은 null이다. 편집본을 설치하면 개별 PNG, 아틀라스, 방어 파츠, 전투 접점과 골렘 전용 행이 갱신된다. 다시 볼 장면은 슬라임과의 방어·직격, 낮은 적의 공격, 상층 여러 적의 대기, 골렘 반격이다.
