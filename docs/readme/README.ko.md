# TouchDesigner Web UI

[영어 및 기타 언어](../../README.md)

TouchDesigner에서 키오스크, 설치 작품, 인터랙티브 화면용 HTML 인터페이스를 만드세요. HTML, CSS, JSON으로 페이지를 작성하면 부트스트랩 확장이 네트워크를 구성합니다. Web Render TOP이 페이지를 표시하고 로컬 WebSocket이 버튼 이벤트와 파라미터 변경 사항을 전달합니다.

## 빠른 시작

1. 저장소를 복제하거나 다운로드하고 폴더 구조를 유지합니다.
2. TouchDesigner에서 [TouchDesigner-Web-UI.toe](../../TouchDesigner-Web-UI.toe)을 열고 부트스트랩 COMP를 찾습니다. 기존 프로젝트에 추가하려면 [설정 가이드](../../SETUP_GUIDE.md)를 참고하세요.
3. **Settings → Project Path**에 `core/`, `pages/`, `td_python/`을 포함한 저장소 폴더를 지정합니다. 경로 구분자로 `/`를 사용합니다.
4. **Build**를 누르고 `transitions_out`에서 출력 영상을 확인합니다. 버튼을 시험하려면 인터페이스가 들어 있는 Container COMP의 **Viewer Active**를 켜고 뷰어 안을 클릭하세요.

[운영 가이드(영어)](../OPERATING_GUIDE.md) · [대시보드 튜토리얼(영어)](../DASHBOARD_GUIDE.md) · [TD WebUI Designer](../VISUAL_BUILDER_GUIDE.md)

예제는 `start_page`, `page_one`, `end_page` 순서로 진행합니다. 연동하려면 Web Render TOP과 Web Server DAT를 지원하는 TouchDesigner가 필요합니다. 기본 설정에는 API 키가 필요하지 않습니다.

## 프로젝트 맞춤 설정

레이아웃은 `pages/<name>/index.html`과 CSS, 텍스트·위치·번역은 `content.json`, 테마와 공통 설정은 `core/master.json`에서 변경합니다. HTML의 `data-td-id` 값을 `content.json`의 키와 일치시키세요. 재사용 가능한 컴포넌트는 `core/components/`에, 확장은 `td_python/`에 있습니다.

페이지를 추가하려면 `index.html`과 `content.json`을 담은 폴더를 만들고 **Rebuild**를 누릅니다. **Rebuild**가 생성된 오퍼레이터를 교체하므로 프로젝트를 저장하고 사용자 작업은 생성된 오퍼레이터 밖에 보관하세요. 탐색, 효과, 번역, 분석은 [개발자 가이드](../../DEVELOPER_GUIDE.md)를 참고하세요.

## 브라우저에서 미리 보기

Python 3이 설치되어 있다면 저장소 루트에서 다음 명령을 실행하세요.

```sh
python -m http.server 8000 --bind 127.0.0.1
```

`http://127.0.0.1:8000/pages/start_page/`에서 HTML과 JSON을 미리 볼 수 있습니다. 페이지 이동, 전환, 파라미터 동기화, CSV 분석은 TouchDesigner에서 테스트하세요. WebSocket은 같은 컴퓨터에서 사용하도록 구성되어 있습니다.

## 피드백과 라이선스

[GitHub에 이슈를 등록](https://github.com/arpanjot-coding/touchdesigner-web-ui/issues)할 때 TouchDesigner 빌드, 운영체제, 재현 단계를 알려 주세요.

함께 제공되는 [Inter](../../assets/fonts/Inter-OFL.txt)와 [Orbitron](../../assets/fonts/Orbitron-OFL.txt) 글꼴은 SIL Open Font License 1.1에 따라 배포됩니다. 프로젝트 코드에는 현재 전체에 적용되는 라이선스가 없습니다.
