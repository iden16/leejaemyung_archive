## 현재 작업 폴더 (2026-12-01)

- `leejaemyung_archive_deploy/`: GitHub main과 동기화하는 운영 소스. Pages는 `site/`만 게시합니다.
- `../leejaemyung_video_preview/`: 영상 제작 원화. 마스터와 완성본의 중복 사본은 제거했습니다. `scripts/render_film.py`로 중간 파일을 재생성합니다. 글꼴은 `site/fonts/ArchiveText-*.woff2`를 사용합니다.
- `.archive/archive.sqlite`, `.archive/objects/`: 현재 수집 DB·원본 사진. 수집 시 백업 폴더는 다시 생성됩니다.
- 이전 프로젝트·과거 백업·복구 시험 사본은 작업 폴더에서 제거했습니다. 영구 삭제 명령은 환경 정책으로 차단되어 휴지통에 남아 있습니다.
- 공개 사이트에서 참조하지 않는 기존 `Data/`, `image/` 자료는 제거했습니다. 필요한 사진과 영상은 `site/`에 있습니다.

### 2026-12-01 운영 확인

- 실제 사이트의 상단·하단 내부 메뉴 10개 주소와 7종 기록 상세 페이지가 HTTP 200으로 열림. 메뉴 탐색 중 JavaScript 오류·실패 응답 없음.
- 검색·초기화·5개 분야 필터·더 보기·기록일 이동·행사 선택·생애 내부 링크·사진 로딩 확인.
- 격리된 임시 DB에서 실제 수집 실행: 청와대 5개 분야 목록 정상, 정책브리핑·경기도 정책/목록 정상. 게시물 3건 확인, 1건 승인·2건 제외. 운영 DB와 공개 JSON은 변경하지 않음.
- **정기 자동수집 설정 완료**: 공개 저장소의 표준 Ubuntu 실행기와 비공개 상태 저장소를 연결했습니다. 최초 실제 실행에서 수집·비공개 저장·공개 커밋·Pages 배포가 모두 성공했고, 30건 검사 후 공개 자료가 148건에서 152건으로 늘었습니다.

아래 작업 기록 중 미배포·글꼴·영상 길이에 관한 과거 설명은 당시 상태입니다. 현재 Pages 게시 방식은 GitHub Actions이며 영상은 61초, 웹폰트는 Archive Text 부분 집합 2종입니다.

# 이재명 아카이브

공익 목적의 비공식·비상업적 기록관. 운영 도메인은 https://leejaemyung.co.kr/ 입니다. GitHub Pages에 공개합니다. GitHub Actions에서 6시간마다 수집·검증 후 홈페이지를 갱신합니다.

## 실행

메인 첫 화면은 선택한 연필 그림체의 56초 생애 영상입니다. `biography.html`은 시기별 생애, `explore.html?view=timeline`은 날짜·출처 연보이며 당대표 첫 당선과 연임을 포함합니다. 김대중도서관의 생애/연보 분리 구조를 참고했고 문장·사진은 복제하지 않았습니다.

영상 제작은 기존 설치된 `imageio_ffmpeg`·`fontTools`와 사이트의 Pretendard 글꼴로 `py -3 scripts/render_film.py`를 실행합니다. 두 장면씩 그린 원화 4개와 개별 원화 `lawyer.png`·`oath.png`는 상위 `leejaemyung_video_preview/`에 있으며, 완성 MP4와 poster.jpg를 `site/film-preview/`에 복사합니다. 이 폴더의 영상과 포스터는 Git에 포함할 준비를 했습니다(아직 커밋하지 않음). 수집 실행에는 영상 제작 도구가 필요하지 않습니다. 음성·음악 없는 창작 삽화 영상이며 실제 기록 영상으로 분류하지 않습니다.

Python 3.12 이상. 서비스 소스는 `site/`의 정적 HTML/CSS/JS이며, 사용하지 않는 React/Vite 코드와 npm 빌드 설정은 제거했습니다.

```powershell
py -3 -m pip install -r requirements.txt
py -3 -X utf8 scripts/archive.py --limit 60
py -3 -m http.server 8769 --bind 127.0.0.1 --directory site
```

http://127.0.0.1:8769/ 에서 확인합니다. 기존 `scripts/collect.py` 실행도 새 누적 수집 명령으로 연결됩니다.

## 수집·보존 범위

| 분야 | 자동 수집 | 실제 보존 |
|---|---|---|
| 연설문 | 공식 게시판 최신 페이지 + 과거 페이지 순환 | 허용된 전문 텍스트, 제목·날짜·출처 |
| SNS 글 | 공식 게시판 최신 페이지 + 과거 페이지 순환 | 허용된 전문 텍스트. 이미지에만 있는 글은 OCR하지 않음 |
| 대통령 사진 | 대통령 전용 게시판 | 개별 허용조건·제3자 제한을 확인한 공식 경로의 원본 사진 파일과 목록 정보 |
| 영상 | 공식 영상 게시판, 본문 내 관련 인물 확인 | 목록·공식 영상 표지 및 공식 YouTube 플레이어 연결. 영상 파일 다운로드 제외 |
| 순방 기록 | 공식 순방 목록 및 관련 게시물 | 순방 이름과 관련 기록 연결. 배우자 전용 자료 제외 |

기존 브리핑·정책브리핑 수집도 유지합니다. 연설·SNS 전문은 개별 공공누리 제4유형 및 검토한 정책이 확인된 경우에만 저장합니다. 문장을 요약·각색하지 않습니다. 제1유형 정책브리핑의 기존 어록 기능은 원래 발언 문단과 함께 유지합니다. 공익 목적은 이용허락을 대신하지 않습니다.

## 날짜·사건·생애 연표와 추가 출처

- `explore.html?view=day`: 게시일별 기록. 이전·다음은 자료가 있는 날로 이동. 실제 행사일로 추정하지 않음.
- `explore.html?view=event`: 공식 순방 식별자 또는 같은 게시일·일치하는 행사 제목으로만 묶음. 비교용 표기 정규화 후 원래 제목은 그대로 표시. 2건 미만은 사건 묶음으로 표시하지 않음.
- `explore.html?view=timeline`: 공식 약력에서 확인한 출생·주요 공직 이력과 자동 생성 연도별 기록. 빈 시기는 명시. 전체 생애 수집 완료 아님.
- `scripts/archive_index.py`가 공개 가능 자료만으로 탐색 인덱스를 매번 재생성. 보류 자료는 날짜·사건·연표에서도 빠짐. 백업 복원 후에도 재생성 가능.
- 신규 출처 `경기도뉴스포털`: 공개 검색의 최신 페이지·전체 과거 페이지·2010~2021년 과거 페이지를 저장된 위치부터 순환. 제목 검색 후 인물·본문·개별 KOGL-1 표시·공식 이용조건 링크·별도 제한·작성자를 재검사. 조건 충족 본문만 저장, 미디어·첨부는 제외. 시군 전용 인증 API를 사용하지 않음.
- 권리 근거·정책 해시·원문 해시는 기존 버전 보존에 포함. 정책 본문 변경/누락 시 공개 보류. 법률 검토나 모든 제3자 권리 확인을 완전히 대체하지는 못함.
- 출처별 로컬 수집: `py -3 -X utf8 scripts/archive.py --source gyeonggi --limit 30`. 기본 실행은 모든 등록 출처를 수집. 예약 실행은 여전히 비활성.
- 성남시·국회는 이번 자동 수집 대상이 아님. 성남시 직접 연결은 TLS 핸드셰이크 실패, 보안 검증을 우회하지 않음. 언론사 전문 무단 복제 없음.

## 장기 보존 구조

- `.archive/archive.sqlite`: 누적 자료, 원문 변경 버전, 이용조건 근거, SHA-256, 수집 대기열, 과거 탐색 위치. Git 및 공개 배포에서 제외.
- 원문 404/410 또는 통신 장애: 기존 보존본 유지. 이용조건 미확인/별도 제한: 공개 보류, 비공개 보존 이력 유지.
- 출처 정책 해시 변경: 그 출처 공개 보류. 자동으로 새 정책을 승인하지 않음.
- 공식 목록의 대통령 식별이 달라지면 해당 전용 목록 신규 탐색 중지. 기존 보존본은 유지.
- 자료를 24시간 만료로 삭제하지 않음. 200건 보존 상한도 제거. 실행당 수집량은 부하 제어용이며 나머지는 대기열에 남음.
- 최신 목록과 과거 목록을 함께 탐색하고 이어서 실행. 전체 재임기간의 수집 완료를 의미하지 않음.
- `site/data/archive.json`: 공개 가능 자료만 내보낸 읽기용 파일. DB·비공개 보류본·백업은 `site/`에 넣지 않음.

## 백업·복원

수집 완료 후 SQLite Backup API로 일관된 복사본을 만들고 파일 체크섬, DB 무결성, 개별 버전 해시를 검사합니다. 백업을 자동 삭제하지 않습니다. 기본 위치는 프로젝트 상위의 `leejaemyung_archive_backups/`입니다.

```powershell
# 수집 없이 보존 자료로 화면 재생성 + 새 백업
py -3 -X utf8 scripts/archive.py --export-only
# 두 번째 백업 위치까지 복사 (실제 경로는 운영 환경에 맞게 지정)
py -3 -X utf8 scripts/archive.py --backup-dir ../archive-backups --mirror-dir ../archive-mirror
# 백업 검증 / 반드시 새 경로로 복원
py -3 scripts/archive.py --verify-backup ../archive-backups/archive-TIMESTAMP.sqlite
py -3 scripts/archive.py --restore ../archive-backups/archive-TIMESTAMP.sqlite --target .archive/restored/archive.sqlite
```

`.sha256` 파일과 같은 폴더의 `objects/` 전체를 `.sqlite`와 함께 보관해야 합니다. 원본 사진은 내용 해시로 중복 없이 한 번만 백업하고 모든 버전에서 참조합니다. 복원·미러 명령은 필요한 사진도 함께 복사·검증합니다. 공개 JSON에서 보류된 사진의 생성된 공개 복사본은 제거하되 비공개 보존본은 삭제하지 않습니다. 기존 DB를 덮어쓰는 복원은 거부합니다. 같은 디스크의 두 폴더는 재해 복구용 이중화가 아닙니다. 운영 시 두 번째 위치를 별도 장치/원격 저장소로 연결해야 합니다. 새로 설치한 PC는 Python과 고정 의존성 설치 후 백업을 복원해 오프라인에서도 전문을 내보낼 수 있습니다.

## GitHub 무료 자동수집 운영

첫 실제 실행: https://github.com/iden16/leejaemyung_archive/actions/runs/46507457636 (수집·배포 성공).

- 공개 소스: `iden16/leejaemyung_archive`. `archive-cloud.yml`에서 표준 `ubuntu-latest` 실행기를 사용합니다. 공개 저장소일 때만 실행하므로 비공개 실행기 사용량을 청구하지 않습니다.
- 비공개 상태: `iden16/leejaemyung_archive_state`의 `main`. DB와 원본 objects만 보관하며 이 저장소의 Actions는 비활성화했습니다.
- 인증: 상태 저장소에만 연결된 쓰기 가능한 SSH Deploy key를 공개 저장소의 `ARCHIVE_STATE_SSH_KEY` secret에 암호화해 등록합니다. 개인 계정 전체 권한 토큰은 실행기에 저장하지 않습니다. 공개 결과 커밋·Pages 배포에는 실행마다 발급되는 `GITHUB_TOKEN`을 사용합니다.
- 변수: `ARCHIVE_STATE_REPOSITORY=iden16/leejaemyung_archive_state`, `CLOUD_ARCHIVE_ENABLED=true`, `CLOUD_DEPLOY_ENABLED=true`. 과거 자체 실행기 방식인 `ARCHIVE_ENABLED`는 false이고 `archive.yml`도 비활성화했습니다.
- 예약: UTC `17 */6 * * *`, 한국 시각 03:17·09:17·15:17·21:17. GitHub 사정으로 실제 시작은 지연될 수 있습니다. 매 실행 30개 항목을 확인하고 대기열을 이어갑니다.
- 순서: 공개 접근 차단 확인 → SSH로 상태 체크아웃 → DB·원본 해시 검증 → 수집·백업 검증 → 비공개 저장 → 공개 JSON·사진을 main에 커밋 → Pages 배포. 익명 API가 404일 때만 비공개 후보로 인정하고, 실제 SSH 체크아웃도 성공해야 실행합니다. 공개됨·통신 오류·권한 실패 시 중단합니다.
- 일반 소스 배포와 자동수집은 같은 동시 실행 그룹으로 직렬 처리합니다. 공개 데이터도 main에 남으므로 다음 소스 배포가 과거 자료로 덮어쓰지 않습니다.
- 임시 Pages artifact는 1일 보관 상한을 두고 배포 직후 제거합니다. 중복 다운로드용 산출물은 만들지 않습니다. 유료 실행기·Git LFS·외부 유료 DB는 사용하지 않습니다.
- 중지: `CLOUD_ARCHIVE_ENABLED=false`. 공개 갱신만 중지하려면 `CLOUD_DEPLOY_ENABLED=false`. 수집 키 폐기: 상태 저장소 Deploy keys에서 해당 키를 제거하고 공개 저장소 secret도 삭제합니다.
- 원본 복구: 비공개 저장소의 `archive.sqlite`와 `objects/`를 함께 내려받아 `verify_database`로 확인합니다. 로컬 `.archive/`는 별도 사본이므로 장기간 뒤 수집을 재개하기 전 최신 상태와 맞춥니다.

GitHub 무료 정책·저장소 한도와 외부 출처 구조가 바뀌면 운영 조정이 필요합니다. 사이트가 무료라고 해서 모든 자료에 영구 이용권이 생기지는 않습니다. 저작권 확인 실패 시 기존 공개 보류 규칙을 유지합니다.

## 검증

```powershell
py -3 -m unittest discover -s tests -q
py -3 -m ruff check scripts/archive.py scripts/archive_store.py scripts/official.py scripts/collect.py tests/test_archive.py
py -3 -m bandit -q scripts/archive.py scripts/archive_store.py scripts/official.py scripts/collect.py
node --check site/app.js
node --check site/record.js
biome.cmd lint site/app.js site/record.js
```

추가 런타임 패키지는 도입하지 않았습니다. 웹폰트 Pretendard 1.3.9의 WOFF2 4개를 수정 없이 로컬 포함했으며 SIL OFL 1.1 전문과 저작권을 `site/fonts/OFL.txt` 및 고지에 반영했습니다. 기존 의존성은 `requirements.txt`, 라이선스 원문은 `THIRD_PARTY_NOTICES.txt`와 사이트 고지에 있습니다.

디자인 참고: 호암재단의 인물 소개·여백, 노무현아카이브의 말과 글·기록 탐색, 아산리더십아카이브의 자료 유형별 분류. 사진·문구·로고를 복제하지 않습니다. PC 네이비 색상, 비상업 운영, 연락처 `idencorp@naver.com`을 유지합니다.

## 사진·영상 화면 개정
첫 화면을 원본 사진 중심으로 재구성하고 수집·백업 수치는 하단 펼침 영역으로 옮겼습니다. 공식 사진과 영상 표지는 JPEG/PNG/WebP 원본 파일만 받으며, 허용 호스트·경로·리다이렉트·응답 크기 20MB·파일 시그니처를 제한합니다. 게시물 이용조건과 원문 해시는 자료 버전에 저장합니다. 제3자 권리 자동 판별이 모든 권리를 보증하는 것은 아닙니다.
영상은 사용자가 재생 버튼을 누른 후에만 `youtube-nocookie.com` 공식 플레이어를 로드합니다. 플레이어 표시는 영상 파일의 영구 보존이 아닙니다. 삭제·지역·연령·퍼가기 제한 시 원문/YouTube 링크를 제공합니다.

## 영상 용량과 GitHub Pages

메인 시안 영상은 960×540 H.264, 56초 약 1.07MB로 압축하고 faststart로 메타데이터를 앞에 둡니다. `scripts/render_film.py`는 고화질 중간본과 압축본을 생성합니다. 원본 삽화·중간본은 로컬 작업 폴더에 보존합니다. `site/film-preview/`의 압축 MP4와 포스터는 Git에 포함할 준비를 했고, 배포 전 파일 검사로 누락을 차단합니다. Pages 배포는 .github/workflows/pages.yml이 main 변경 시 검사 후 수행합니다. 자동 수집 워크플로와 공개 배포는 분리되어 있습니다.

성능 조정: 영상 960×540, 사용 글꼴 2종(Medium/SemiBold), 공개 JSON 공백 제거. 상세·탐색 기능은 기존 데이터를 그대로 사용하며 느린 연결의 요청 제한은 45초입니다.

## 사용자가 내려받는 백업과 한계

승인 후 예약 작업이 실행되면 공개 사이트 파일만 Actions의 `public-site-실행번호` 산출물로 30일 보관하도록 준비했습니다. 해당 실행의 Actions 화면에서 내려받아 별도 기기에 보관할 수 있습니다. 이는 공개 JSON·사진·화면의 사본이며, 수집 대기열·보류 기록·버전 이력을 포함하는 전체 DB 백업이 아닙니다. 저장소 읽기 권한이 있는 사람이 산출물을 내려받을 수 있으므로 비공개 DB·보류 자료는 넣지 않습니다.

GitHub Pages는 Python 수집기를 실행하거나 DB를 유지하는 서버가 아닙니다. 누적 자동 수집에는 위 GitHub 무료 실행기와 비공개 상태 저장소 또는 아래 자체 실행기와 영구 저장소가 필요합니다. 사용자가 공개 사본을 수동 다운로드해 보관하는 방식은 이 저장소를 대체하지 못합니다. 무료 GitHub 임시 실행기만으로 비공개 DB와 대기열을 영구 유지하도록 구현했다고 주장하지 않습니다. 전체 복원은 실행기의 SQLite 백업·체크섬·objects를 함께 받아 보관해야 합니다. 생애 삽화와 영상은 정적 사이트 파일에 포함되며 SQLite 백업 대상은 아닙니다.

배포 전 `py -3 scripts/check_pages.py`: 핵심 파일, HTML 로컬 참조, JSON의 공개 사진, 공개 폴더 내 DB와 심볼릭 링크 및 확인 보류 중인 생애 사진을 검사합니다. 2015·2018 사진은 개별 이용조건 근거가 불명확하여 공개 시안에서 제외했고, 다시 추가되면 검사가 실패합니다. 이용권·초상권의 최종 확인을 대신하지 않습니다.
