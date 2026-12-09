# 한국 동전 사진 판독 앱

Streamlit과 OpenCV를 사용해 한국 동전(10·50·100·500원)을 세고, 두 그림의 다른 곳을 찾는 게임을 제공합니다. 딥러닝이나 외부 이미지 분석 서비스는 사용하지 않습니다.

## 로컬에서 실행하기 (Windows)

Python 3.13이 설치되어 있고 프로젝트 폴더에 `.venv`가 없다면 먼저 가상환경을 만듭니다.

```powershell
py -3.13 -m venv .venv
```

그다음 프로젝트 폴더에서 다음 명령을 실행합니다. 패키지 설치와 앱 실행에는 프로젝트의 `.venv` Python만 사용합니다.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

브라우저에서 `http://localhost:8501`을 엽니다. 로컬과 Community Cloud 모두에서 파일 업로드와 카메라 입력을 사용할 수 있습니다. 업로드·촬영한 사진은 처리를 위해 앱 서버로 전송되고, 앱 코드는 사진을 저장하거나 로그에 기록하지 않으며 외부 이미지 분석 서비스로 보내지 않습니다. Community Cloud 운영자의 자체 데이터 처리·보존 정책은 앱이 통제할 수 없으며, 앱 화면에서도 이 점을 안내합니다.

## 테스트 실행하기

프로젝트 `.venv`에서 테스트 의존성을 설치하고 전체 테스트를 실행합니다.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
```

## GitHub에 올리기

1. GitHub에서 저장소를 만들고, 공개 범위는 목적에 맞게 선택합니다.
2. 프로젝트 루트에서 Git을 초기화하고 파일을 검토한 뒤 커밋·푸시합니다. `.gitignore`는 `.venv`, 비밀정보 파일, 동전 정답 CSV에 등록되지 않은 PNG를 제외합니다.
3. 사진이나 자격 증명을 저장소에 추가하지 마세요. 예제 동전 이미지는 `sample_images/coins/answers.csv`에 등록된 여섯 장만 포함합니다.

이 프로젝트에는 배포에 필요한 Python 패키지가 [requirements.txt](./requirements.txt)에 선언되어 있습니다. Community Cloud는 저장소의 파일을 복사해 앱을 실행하므로 `app.py`, 이 파일, 그리고 앱에서 참조하는 정답표·예제 이미지가 저장소에 포함되어야 합니다.

## Streamlit Community Cloud에 배포하기

1. GitHub에 코드를 푸시한 뒤 [Streamlit Community Cloud](https://share.streamlit.io/)에 로그인하고 GitHub 저장소 접근을 허용합니다.
2. **Create app**에서 저장소와 브랜치를 선택하고 메인 파일 경로를 `app.py`로 지정한 뒤 배포합니다.
3. 이 앱은 자격 증명을 사용하지 않으므로 Secrets 입력란은 비워 둡니다. 비밀정보가 필요해지는 기능을 추가하는 경우 `.streamlit/secrets.toml`은 커밋하지 말고 Cloud의 앱 설정에 저장합니다.
4. 배포된 페이지에서 동전 예제, 파일 업로드, 카메라 입력, 틀린 그림 찾기를 확인합니다. 파일 업로드나 카메라 촬영을 선택하면 사진이 Community Cloud 호스팅 환경으로 전송되어 처리됩니다. 사진은 앱 코드에서 저장·로그하지 않고 외부 이미지 분석 서비스에도 보내지 않지만, 호스팅 운영자의 자체 정책은 앱이 통제할 수 없습니다.

Community Cloud의 저장소 구성, 의존성, Secrets 안내는 [공식 배포 가이드](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app), [의존성 문서](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies), [Secrets 문서](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)를 참고하세요.

## 정답 데이터

- 동전 개수·합계: `sample_images/coins/answers.csv`
- 틀린 그림 찾기: `sample_images/diff/answers.csv`
