# 튜토리얼 슬라임 — 대기 이미지

- 캔버스32×32, 몸체 약28×20, 2×2 픽셀 단위, 6색, 투명 PNG.
- 왼쪽을 보는 초록 슬라임. 그림 좌상단 기준 발 위치(16,30).
- 대기 이미지와 이동용 제자리 점프 루프가 있으며, 몬스터 행동·충돌·맵 배치는 아직 연결하지 않았습니다.
- 내장 이미지 생성 도구로 원본을 제작한 뒤 광택 가장자리를 제거하고 게임 규격과 고정 팔레트로 정리했습니다.

## Generation prompt

Create ONE production-ready small SLIME MONSTER sprite for a640x360 native resolution medieval dungeon SIDE-SCROLLING2D pixel game. Input images are STYLE/PIXEL DENSITY references only; do not depict a chair or knight. Single idle green slime, simple low flattened dome of jelly, broad rounded base resting FLAT on ground, slight asymmetric squash, facing subtly LEFT toward player, two very simple dark eyes with a watchful neutral expression. Approachable tutorial enemy, not mascot/cartoon illustration. Intended NATIVE SPRITE CANVAS32x32logicalpixels, visible body approximately28wide x20high, bottom contact atrow29, margin2px sides. STRICTLY coarse pixel art: build at16x16 logical working grid then enlarge exactly2x nearest-neighbor to32x32, every pixel cluster is2x2; no isolated1px sparkles or thin outlines. LIMITED SIX FLAT COLORS TOTAL: dark muted forest-green outline, dark green shade, moss-green main body, olive-green secondary lit area, small pale sage highlight, near-black eyes. Restrained dark muted colors matching dungeon scene and attached sprites. Jelly volume from ONE broad blocky shaded underside and ONE SMALL2x4pixel light patch atupperleft; NOT a glossy multihighlight rendered slime. Stepped crisp square silhouette, low detail, no gradient/antialias/blur/dithering/noise. No limbs, weapons, crown, accessories, teeth, text, ground, cast shadow, environment or UI. Fully TRANSPARENT background outside silhouette; one centered isolated sprite only.

## 이동 애니메이션

- `move.png`: 32×32 프레임8개를 가로로 이은256×32 투명 시트.
- `move.json`: 8fps·1초 루프, 프레임 사각형과 발 위치.
- `move.gif`: 원본32px 투명 GIF. `move-preview.gif`: 확인용8배 확대 GIF.
- `move_frames/`: 개별 투명 PNG. 원본6색·2×2픽셀 단위를 유지합니다.
- 제자리 눌림 → 도약 → 작은 점프 → 착지 → 회복입니다. 실제 좌우 이동은 게임이 별도로 처리합니다.
- PixelLab animate_image의 움직임 초안을 검토한 뒤, 분리된 바닥 그림자와 모양 변화를 없애기 위해 승인된 idle 이미지 기반의 발 고정 키포즈로 다듬었습니다. 첫·끝 자세는 원본 idle과 같습니다.
- 애니메이션 생성 요청: squash low and wide, stretch on takeoff, small airborne hop, fall and soft landing, recover to the exact first pose; horizontal center fixed, baseline30, no particles/background.

## 근접 전투의 3단계 내려찍기

- `attack-stages.png`: PixelLab 작업 `c8f4c48a-9189-4dae-a0ba-945019398075`에서 0기준 12번(준비), 0번(타격), 8번(복귀)을 그대로 추출한 96×32 투명 시트. 기존 공격 원본들은 유지합니다.
- 준비 0.24초: 확대와 함께 낮은 자세에서 도약하며, 플레이어 머리 높이의 타격 지점보다 32px 위까지 올라갑니다.
- 타격: 0.12초 동안 대각선 아래로 낙하한 뒤 피해를 적용하고 하이라이트를 0.40초 유지합니다. 공격 시작부터 타격까지 0.36초입니다. 기존 타격 정지 시간은 별도로 적용됩니다. 기울기는 약 15도이며, 준비·타격·복귀 내내 슬라임 자체 크기는 기본 크기를 유지하고 화면 확대만 적용합니다.
- 복귀 0.38초: 회복 자세에서 준비 자세로 연결하며 원래 위치로 돌아오고 화면 확대를 해제합니다.
- 이 좌표는 전투 표시용입니다. 필드 위치나 진영 칸을 바꾸지 않으며, 선택 범위와 조명도 표시 위치를 따릅니다.
- 슬라임 공격 중에는 슬라임을 먼저, 용병을 나중에 그려 머리 부근에서 겹쳐도 용병이 가려지지 않게 합니다.
- 타격 지점은 플레이어보다 오른쪽 18px, 바닥보다 위 66px의 발 기준점입니다. 슬라임이 머리 부근에 겹쳐 내려찍고 복귀할 때 바닥으로 돌아옵니다.
- 슬라임 명중 시 화면 흔들림은 0.28초, 최대 6px(치명타 8px), 타격 정지는 0.18초(치명타 0.22초)입니다. 방어는 흔들림 3px·정지 0.13초이며, 회피에는 효과가 없습니다. 머리 부근에 큰 도트형 타격 광선과 밝은 중심 표시를 사용합니다.
