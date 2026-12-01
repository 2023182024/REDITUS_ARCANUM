# 로컬 실행 환경

`run_game.bat`는 이 폴더의 64비트 Windows용 Python으로 `prototype/main.py`를 실행합니다. 시스템에 Python이나 `pico2d`를 설치할 필요가 없습니다. 게임의 다른 `.py` 파일도 같은 인터프리터에서 import됩니다.

| 구성 요소 | 고정 버전 | 출처 |
| --- | --- | --- |
| Python 임베더블 배포본 (Windows x64) | 3.13.15 | [python.org](https://www.python.org/ftp/python/3.13.15/python-3.13.15-embed-amd64.zip) |
| pico2d | 1.5.1 | [PyPI](https://pypi.org/project/pico2d/1.5.1/) |
| PySDL2 | 0.9.17 | [PyPI](https://pypi.org/project/PySDL2/0.9.17/) |
| PySDL2-DLL | 2.32.10 | [PyPI](https://pypi.org/project/PySDL2-dll/2.32.10/) |

Python 공식 ZIP의 SHA-256: `d1f04d990aee1253d8569e8e5104e30fa9f5fa830899f14843448872d936a2cf`

패키지는 각 배포 휠의 내용을 `windows-x64/packages`에 그대로 풀었습니다. Python의 `python313._pth`가 이 폴더와 `prototype`을 모듈 검색 경로에 추가합니다. 임베더블 Python에는 `pip`가 없으므로, 의존성을 갱신할 때는 배포 파일을 다시 구성하고 테스트해야 합니다.

라이선스는 `windows-x64/python/LICENSE.txt`와 `windows-x64/packages/*dist-info` 안에 포함되어 있습니다.
