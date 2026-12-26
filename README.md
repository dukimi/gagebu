# 나만의 용돈 기입장 (budget_app)

Python 표준 라이브러리만으로 만드는 콘솔 기반 용돈 기입장입니다. 거래를 추가·조회·검색·수정·삭제하고, 월별 요약과 예산 초과 경고를 보여 주며, CSV로 가져오고 내보냅니다.

이 문서는 사용 설명서이자 과제 요구사항 문서(PRD)입니다. 구현은 [8. 구현 로드맵](#8-구현-로드맵)의 STEP 순서로 진행합니다. 모든 STEP을 완료했으며, 사용법은 [2장](#2-실행-방법과-주요-명령)에 있습니다.

## 목차

1. [개요](#1-개요)
2. [실행 방법과 주요 명령](#2-실행-방법과-주요-명령)
3. [확정한 설계 결정](#3-확정한-설계-결정)
4. [데이터 설계](#4-데이터-설계)
5. [기능 명세](#5-기능-명세)
6. [공통 규칙](#6-공통-규칙)
7. [프로그램 구조](#7-프로그램-구조)
8. [구현 로드맵](#8-구현-로드맵)
9. [최종 인수 시나리오](#9-최종-인수-시나리오)
10. [과제 요구사항 추적표](#10-과제-요구사항-추적표)

---

## 1. 개요

| 항목 | 내용 |
| --- | --- |
| 형태 | 터미널에서 실행하는 1인용 가계부 |
| 환경 | Python 3.10 이상, Windows / macOS / Linux |
| 라이브러리 | 표준 라이브러리만 사용 (`pip install` 없음) |
| 저장 | JSONL 파일, 기본 폴더 `./data` |
| 범위 | 필수 기능 전체 + 보너스 4개(백업, 반복 내역, 테이블 정렬, 저장 원자성) |

### 학습 목표

#### 1. 파일 기반 영구 저장과 CRUD·검색·요약·입출력(완료)

| 구분 | 의미 | 명령어 |
| :---: | --- | --- |
| **C**reate | 추가 | `add` |
| **R**ead | 조회 | `list`, `search` |
| **U**pdate | 수정 | `update` |
| **D**elete | 삭제 | `delete` |

검색은 `search`, 요약은 `summary`, 입출력은 `import` / `export`로 구현했습니다.

---

#### 2. 모델 / 저장소 / 서비스 / CLI 계층의 책임

| 계층 | 책임 |
| --- | --- |
| **CLI** (Command Line Interface) | 명령과 값을 입력받고 결과를 출력 |
| **모델** | 데이터의 모양과 값의 규칙을 정의 |
| **서비스** | 업무 규칙 처리 |
| **저장소** | 파일 읽기와 저장 |

**거래 추가(`add`) 흐름**

```mermaid
flowchart LR
    A["CLI<br/>값 입력"] --> B["모델<br/>검증 후 한 묶음으로"]
    B --> C["서비스<br/>카테고리 확인, ID 할당"]
    C --> D["저장소<br/>JSONL 저장"]
```

---

#### 3. `yield` 제너레이터 스트리밍

거래를 한꺼번에 꺼내지 않고 **한 건씩 꺼내어 처리**합니다.

- `yield`는 값 하나를 건넨 뒤 잠시 멈추고, 다음 요청이 오면 이어서 실행합니다.
- `list`는 최신 건만 남기고 나머지는 버리므로, 거래가 늘어도 메모리가 거의 늘지 않습니다.
- `search`는 정렬을 위해 조건에 맞는 거래를 메모리에 모읍니다.

> **메모리를 아끼기 위한 방식**이고, 이걸 사용한다고 해서 작업 속도가 빨라지는 것은 아닙니다.

---

#### 4. 데코레이터로 로그·예외·시간 측정 분리

**명령마다 같은 코드를 반복하지 않기 위해** 사용합니다. 덧씌우는 함수를 만든 후, 원하는 함수 위에 `@이름`을 붙입니다.

```python
@log_execution   # 실행 결과 기록
@measure_time    # 실행 시간 측정
def run_command(args):
    ...          # 해야 할 일만 작성
```

| 데코레이터 | 역할 |
| --- | --- |
| `@handle_errors` | 오류를 `[오류]` / `[힌트]`로 안내 |
| `@log_execution` | 명령의 성공·실패 기록 |
| `@measure_time` | 실행 시간 기록 |

---

#### 5. 타입 힌트로 입출력 약속 명확히 하기

**❌ 타입 힌트가 없을 때**

```python
def parse_amount(text):                # 무엇을 넣고, 무엇이 나올까?
```

**✅ 타입 힌트가 있을 때**

```python
def parse_amount(text: str) -> int:    # 글자를 넣으면 숫자가 나온다
```

코드를 읽기 쉽고, 고칠 때 실수를 찾기 쉽습니다.

> 타입 힌트는 안내서 역할입니다. 타입이 틀려도 Python이 실행을 막지는 않으므로, 입력값은 `validators.py`에서 따로 검사하게 제작했습니다.

---

## 2. 실행 방법과 주요 명령

### 실행

```bash
git clone <저장소 주소>
cd <저장소 폴더>
python -m budget_app -help
```

설치 과정은 없습니다. `python`이 없다고 나오면 `python3`(macOS/Linux) 또는 `py`(Windows)를 사용합니다. 첫 실행 때 `./data` 폴더와 기본 카테고리가 자동으로 만들어집니다.

### 기본 형식

```text
python -m budget_app [-datadir 폴더] <command> [options]
```

### 명령어 설명서

모든 명령은 `python -m budget_app` 뒤에 씁니다. `[ ]`는 생략할 수 있는 항목입니다.

**공통 옵션**

| 옵션 | 설명 |
| --- | --- |
| `-help` | 사용법 출력. 모든 명령에 붙일 수 있습니다 (예: `search -help`) |
| `-datadir 폴더` | 저장 폴더 변경 (기본 `./data`) |

**거래**

| 명령 | 옵션 | 설명 |
| --- | --- | --- |
| `add` | 없음 (대화형) | 날짜, 타입, 카테고리, 금액, 메모, 태그를 차례로 입력 |
| `list` | `[-limit N]` | 최신순 목록. 기본 10건 |
| `search` | `[-from 날짜] [-to 날짜] [-category 이름] [-type income\|expense] [-q 키워드] [-tag 태그] [-limit N]` | 조건 검색. 조건(`-limit` 제외)은 하나 이상 필요하며 모두 만족해야 합니다 |
| `update` | `-id ID [-date] [-type] [-category] [-amount] [-memo] [-tags]` | 지정한 항목만 수정. `-memo=`, `-tags=`는 비우기 |
| `delete` | `-id ID` | 거래 삭제 |

**예산과 요약**

| 명령 | 옵션 | 설명 |
| --- | --- | --- |
| `budget set` | `-month YYYY-MM -amount 금액` | 월 예산 저장. 같은 달은 덮어씁니다 |
| `budget list` | 없음 | 저장된 예산 목록 |
| `summary` | `-month YYYY-MM [-top N]` | 수입, 지출, 잔액, 예산 사용률, 지출 상위 N개(기본 5) |

**카테고리**

| 명령 | 옵션 | 설명 |
| --- | --- | --- |
| `category list` | 없음 | 카테고리 목록 |
| `category add` | `[-name 이름]` | 추가. 이름을 생략하면 입력받습니다 |
| `category remove` | `[-name 이름]` | 삭제. 거래나 반복 내역이 사용 중이면 거부합니다 |

**파일과 반복 내역**

| 명령 | 옵션 | 설명 |
| --- | --- | --- |
| `import` | `-from 파일.csv` | CSV 일괄 등록. 잘못된 행은 건너뜁니다 |
| `export` | `-out 파일.csv`와 `-month YYYY-MM` 또는 `-from 날짜 -to 날짜` | 기간의 거래를 CSV로 저장 |
| `backup` | 없음 | 저장 파일을 zip으로 백업 |
| `recurring add` | 없음 (대화형) | 매월 반복 규칙 등록 |
| `recurring list` | 없음 | 규칙 목록 |
| `recurring remove` | `-id RC-0001` | 규칙 삭제. 이미 만든 거래는 남습니다 |
| `recurring run` | `-month YYYY-MM` | 그달의 거래 생성. 다시 실행해도 중복되지 않습니다 |

> PowerShell에서 태그를 여러 개 지정할 때는 `-tags "meal,friend"`처럼 따옴표로 감싸야 합니다.

### 시연 예시

`demo-data` 폴더만 사용하므로 실제 기록(`data`)은 바뀌지 않습니다. 위에서부터 순서대로 실행합니다.

**준비**: 아래 내용을 `demo.csv`(UTF-8)로 저장합니다. 마지막 행은 일부러 넣은 잘못된 날짜입니다.

```csv
date,type,category,amount,memo,tags
2026-12-01,expense,rent,500000,12월 월세,fixed
2026-12-05,income,salary,2000000,12월 월급,fixed
2026-12-10,expense,food,12000,점심,"meal,friend"
2026-12-15,expense,transport,55000,교통카드 충전,
2026-13-01,expense,food,1000,잘못된 날짜,
```

처음부터 다시 시연할 때는 `demo-data` 폴더를 지웁니다.

> **공통 부분**
> - `python -m budget_app` : 가계부 프로그램 실행
> - `-datadir demo-data` : 실제 기록 대신 시연용 `demo-data` 폴더 사용

**① 초기화와 카테고리**: 저장 파일과 기본 카테고리가 자동 생성됩니다.

```bash
# 카테고리 목록 보기 (첫 실행이면 저장 파일도 만들어짐)
python -m budget_app category list -datadir demo-data

# "cafe" 카테고리 새로 추가
python -m budget_app category add -name cafe -datadir demo-data
```

**② 가져오기**: 정상 4건은 등록하고, 6행은 이유를 알려 주며 건너뜁니다.

```bash
# demo.csv 파일의 거래를 한 번에 등록
python -m budget_app import -from demo.csv -datadir demo-data
```

**③ 대화형 추가**: 날짜에 `2026-13-40`을 먼저 입력하면 그 항목만 다시 묻습니다. 이어서 `2026-12-20`, `expense`, `food`, `45000`, `팀 회식`, `meal`을 입력합니다.

```bash
# 질문에 하나씩 답하며 거래 1건 추가
python -m budget_app add -datadir demo-data
```

**④ 조회와 검색**: 최신순 표와 조건 검색을 보여 줍니다.

```bash
# 최신 거래 3건 보기
python -m budget_app list -limit 3 -datadir demo-data

# 태그가 meal이면서 지출인 거래 찾기
python -m budget_app search -tag meal -type expense -datadir demo-data
```

**⑤ 예산 경고**: 지출 612,000원, 사용률 102.0%, 12,000원 초과 경고가 나옵니다.

```bash
# 2026년 12월 예산을 60만 원으로 설정
python -m budget_app budget set -month 2026-12 -amount 600000 -datadir demo-data

# 2026년 12월 요약 보기 (지출이 많은 카테고리 3개까지)
python -m budget_app summary -month 2026-12 -top 3 -datadir demo-data
```

**⑥ 수정과 삭제**: 금액을 고치면 사용률이 99.5%가 되어 경고가 사라집니다.

```bash
# 5번 거래의 금액을 30,000원으로 수정
python -m budget_app update -id TX-000005 -amount 30000 -datadir demo-data

# 수정 결과가 반영된 12월 요약 다시 보기
python -m budget_app summary -month 2026-12 -datadir demo-data

# 4번 거래 삭제
python -m budget_app delete -id TX-000004 -datadir demo-data
```

**⑦ 오류 처리**: 스택트레이스 없이 원인과 힌트가 나옵니다. 없는 id와 사용 중 카테고리는 종료 코드 1, 잘못된 입력은 2입니다.

```bash
# 없는 거래 삭제 시도 -> "없는 데이터" 안내
python -m budget_app delete -id TX-999999 -datadir demo-data

# 사용 중인 food 카테고리 삭제 시도 -> 거부
python -m budget_app category remove -name food -datadir demo-data

# 존재하지 않는 13월 요약 시도 -> 입력 오류
python -m budget_app summary -month 2026-13 -datadir demo-data
```

**⑧ 내보내기와 백업**: 4건이 CSV로 저장되고, 시각이 붙은 zip이 만들어집니다.

```bash
# 12월 거래를 demo-export.csv 파일로 저장
python -m budget_app export -out demo-export.csv -month 2026-12 -datadir demo-data

# 저장 파일 전체를 zip으로 백업
python -m budget_app backup -datadir demo-data
```

**⑨ 반복 내역**: `expense`, `rent`, `100000`, `31`, `관리비`, `fixed`를 입력합니다. 2027년 2월에는 말일인 28일로 생성되고, 두 번째 실행은 건너뜁니다.

```bash
# 매월 반복할 거래 규칙 등록
python -m budget_app recurring add -datadir demo-data

# 2027년 2월분 거래 자동 생성
python -m budget_app recurring run -month 2027-02 -datadir demo-data

# 같은 명령을 다시 실행 -> 중복 생성하지 않음
python -m budget_app recurring run -month 2027-02 -datadir demo-data

# 2027년 2월 1일 이후 거래를 찾아 생성 결과 확인
python -m budget_app search -from 2027-02-01 -datadir demo-data
```

**⑩ 내부 동작 확인**: 저장 형식, 데코레이터가 남긴 로그, 테스트를 보여 줍니다. (PowerShell 기준)

```powershell
# 거래가 실제로 저장된 파일 내용 보기 (한글은 UTF-8로)
Get-Content demo-data\transactions.jsonl -Encoding utf8

# 실행 로그의 마지막 9줄 보기
Get-Content demo-data\app.log -Tail 9 -Encoding utf8

# tests 폴더의 테스트 모두 실행
python -m unittest discover -s tests
```

### 테스트

```bash
# 테스트 모두 실행 (-v: 테스트 이름과 결과를 하나씩 표시)
python -m unittest discover -s tests -v
```

---

## 3. 확정한 설계 결정

과제가 선택을 맡긴 항목과, 구현 중 흔들리기 쉬운 항목을 미리 고정합니다. 바꿀 때는 코드보다 이 표를 먼저 고칩니다.

| ID | 항목 | 결정 | 이유 |
| --- | --- | --- | --- |
| D-01 | 저장 포맷 | **JSONL** | 한 줄이 한 건이라 스트리밍과 추가 저장이 쉽고, 태그 목록을 그대로 담을 수 있다 |
| D-02 | 옵션 표기 | 모든 옵션은 `-이름`(하이픈 하나). `-help`, `-limit`, `-from`, `-to`, `-month`, `-datadir`처럼 긴 이름도 하이픈 하나 | 과제 5장 규칙("옵션 표기는 `-`로 통일")과 예시(`-help`, `-limit`, `-from`, `-to`, `-month`, `-datadir`)를 따른다 |
| D-03 | 빈 카테고리 파일 | **안 A**: 기본 카테고리 자동 생성 | 첫 실행에서 바로 `add`를 쓸 수 있다 |
| D-04 | `update` 방식 | **안 A**: 옵션 기반 | 테스트하기 쉽고 바꿀 필드만 드러난다 |
| D-05 | 사용 중 카테고리 삭제 | **삭제를 막는다** | 거래가 없는 카테고리를 가리키는 일을 막는다 |
| D-06 | 최신순 기준 | 거래 날짜 내림차순, 같은 날은 id 번호 내림차순 | 입력 순서와 거래 날짜는 다를 수 있다 |
| D-07 | 금액 | 원 단위 양의 정수 | 부동소수점 오차가 없고 CSV 스키마와 같다 |
| D-08 | 대화형 입력 오류 | 원인과 힌트를 보여 주고 **그 항목만 다시 입력** | 앞에서 입력한 값을 잃지 않는다 |
| D-09 | 옵션 입력 오류 | 원인과 힌트를 보여 주고 종료 | 스크립트에서 실패를 감지할 수 있다 |
| D-10 | id 재사용 | 삭제한 id는 다시 쓰지 않는다 | 예전 기록의 id가 다른 거래를 가리키지 않는다 |
| D-11 | 손상된 저장 파일 | 건너뛰지 않고 파일명과 줄 번호를 알리며 중단 | 조용히 건너뛰면 합계가 틀리고, 재작성 때 그 줄이 사라진다 |

---

## 4. 데이터 설계

### 4.1 저장 파일 위치와 형식

기본 폴더는 `./data`이고 `-datadir`로 바꿉니다. 이 옵션은 명령 앞과 뒤 어디에나 쓸 수 있습니다. 모든 파일은 UTF-8이며 한 줄에 JSON 객체 하나를 저장합니다.

| 파일 | 내용 | 한 줄 예시 |
| --- | --- | --- |
| `transactions.jsonl` | 거래 | `{"id":"TX-000002","type":"expense","date":"2024-01-15","amount":45000,"category":"food","memo":"점심","tags":["meal","friend"],"source":null}` |
| `categories.jsonl` | 카테고리 | `{"name":"food"}` |
| `budgets.jsonl` | 월별 예산 | `{"month":"2024-01","amount":500000}` |
| `recurring.jsonl` | 반복 내역 규칙 | `{"id":"RC-0001","type":"expense","day":31,"amount":150000,"category":"rent","memo":"월세","tags":["fixed"]}` |
| `meta.jsonl` | 마지막으로 발급한 번호 | `{"name":"transaction","last":4}` |
| `app.log` | 실행 로그 | 명령 이름, 결과, 실행 시간 |
| `backups/` | 백업 zip | `backup-20240131-093012.zip` |

`data/`에는 개인 금융 기록이 들어가므로 `.gitignore`에 추가하고 GitHub에 올리지 않습니다.

### 4.2 Transaction

| 필드 | 타입 | 필수 | 규칙 |
| --- | --- | --- | --- |
| `id` | `str` | 자동 | `TX-` + 6자리 번호, 유일 |
| `type` | `str` | Y | `income` 또는 `expense` |
| `date` | `str` | Y | 실제로 존재하는 `YYYY-MM-DD` |
| `amount` | `int` | Y | 1 이상 |
| `category` | `str` | Y | 등록된 카테고리 |
| `memo` | `str` | N | 기본값 `""`, 줄바꿈은 공백으로 바꿔 저장 |
| `tags` | `list[str]` | N | 기본값 `[]`, 앞뒤 공백·빈 값·중복 제거 |
| `source` | `str \| None` | 자동 | 반복 내역이 만든 거래만 `RC-0001:2024-02`, 나머지는 `None` |

**id 발급**: `max(meta에 기록된 번호, 파일에 있는 가장 큰 번호) + 1`. 번호를 `meta.jsonl`에 먼저 기록하고 거래를 저장합니다. 중간에 중단되면 번호가 하나 비지만 중복되지는 않습니다.

### 4.3 검증 규칙

| 대상 | 통과 | 거부 | 구현 주의점 |
| --- | --- | --- | --- |
| 날짜 | `2024-01-15` | `2024-13-40`, `2024-1-5`, `20240115` | `strptime`은 `2024-1-5`를 통과시킨다. 변환한 날짜의 `isoformat()`이 입력과 같은지 확인한다 |
| 월 | `2024-01` | `2024-1`, `2024-13` | 뒤에 `-01`을 붙여 날짜 검증을 재사용한다 |
| 금액 | `15000` | `0`, `-1`, `15,000`, `1_000`, `1.5` | `int()`는 `1_000`을 통과시킨다. `isascii()`와 `isdigit()`을 먼저 확인한다 |
| 타입 | `income`, `expense` | 그 외 | 앞뒤 공백 제거, 소문자로 변환 |
| 카테고리 | 등록된 이름 | 미등록, 빈 값, 쉼표 포함, 20자 초과 | 소문자로 통일해 `Food`와 `food`의 중복을 막는다 |
| 기간 | 시작일 ≤ 종료일 | 시작일 > 종료일 | 시작일과 종료일을 모두 포함한다 |

**기본 카테고리**: `food`, `transport`, `rent`, `salary`, `etc`. 마지막 카테고리까지 모두 삭제하면 다음 실행 때 다시 만들어집니다.

### 4.4 import/export CSV 스키마

| column | required | 설명 |
| --- | --- | --- |
| `date` | Y | YYYY-MM-DD |
| `type` | Y | income / expense |
| `category` | Y | 등록된 카테고리 |
| `amount` | Y | 양수 정수 |
| `memo` | N | 문자열 |
| `tags` | N | 쉼표(,) 구분 문자열 |

- UTF-8, 헤더 포함. 읽을 때는 Excel이 붙이는 BOM도 허용합니다.
- 태그가 여러 개면 CSV 규칙에 따라 큰따옴표로 감쌉니다. `csv` 모듈이 자동으로 처리합니다.
- `id`는 포함하지 않습니다. 가져온 거래는 새 id를 받으므로, 같은 파일을 두 번 가져오면 거래도 두 번 등록됩니다.

```csv
date,type,category,amount,memo,tags
2024-01-05,expense,rent,150000,월세,fixed
2024-01-15,expense,food,45000,점심,"meal,friend"
```

---

## 5. 기능 명세

모든 명령은 `-help`를 지원합니다. 오류 출력과 종료 코드는 [6.1](#61-오류-출력과-종료-코드)을 따릅니다.

### F-01 거래 추가 `add`

- 날짜 -> 타입 -> 카테고리 -> 금액 -> 메모 -> 태그 순서로 `input()`으로 받는다.
- 값이 잘못되면 원인과 힌트를 출력하고 같은 항목을 다시 묻는다.
- 등록되지 않은 카테고리면 등록된 목록과 `category add` 안내를 보여 주고 다시 묻는다.
- 모든 항목이 끝난 뒤 한 번에 저장한다. 중간에 Ctrl+C를 누르면 아무것도 저장하지 않는다.

```text
$ python -m budget_app add
날짜(YYYY-MM-DD): 2024-13-40
[오류] 날짜 형식이 올바르지 않습니다 (YYYY-MM-DD).
[힌트] 예: 2024-01-15
날짜(YYYY-MM-DD): 2024-01-15
타입(income/expense): expense
카테고리: food
금액(양수): 45000
메모(선택): 점심
태그(쉼표로 구분, 없으면 엔터): meal,friend
[저장 완료] id=TX-000002
```

### F-02 거래 목록 `list`

- `-limit N`: 1 이상의 정수, 기본값 10.
- 최신순(D-06)으로 표를 출력한다. 거래가 없으면 `데이터 없음`을 출력하고 정상 종료한다.
- 파일 전체를 리스트로 만들지 않는다. 제너레이터에 `heapq.nlargest(N, ...)`를 적용해 최대 N건만 메모리에 둔다.

```text
$ python -m budget_app list -limit 3
ID        | 날짜       | 구분    | 카테고리  |      금액 | 메모          | 태그
----------+------------+---------+-----------+-----------+---------------+------------
TX-000004 | 2024-01-28 | expense | transport |    20,000 | 교통카드 충전 |
TX-000003 | 2024-01-25 | income  | salary    | 3,000,000 | 1월 월급      | fixed
TX-000002 | 2024-01-15 | expense | food      |    45,000 | 점심          | meal,friend
```

### F-03 거래 검색 `search`

| 옵션 | 조건 |
| --- | --- |
| `-from`, `-to` | 기간. 하나만 써도 된다 |
| `-category` | 카테고리 일치. 등록되지 않은 이름이면 오류 |
| `-type` | `income` / `expense` |
| `-q` | 메모에 키워드 포함, 대소문자 무시 |
| `-tag` | 태그 하나와 정확히 일치 |
| `-limit` | 출력 건수 제한. 생략하면 전부 출력 |

- 여러 조건은 AND로 결합하고 최신순으로 출력한다. 조건이 하나도 없으면 오류로 처리하고 `list`를 안내한다.
- 파일은 한 줄씩 읽어 걸러 낸다. 정렬을 위해 메모리에 남는 것은 **조건에 맞는 거래뿐**이다.
- 결과가 없으면 `데이터 없음`을 출력하고 정상 종료한다.

### F-04 월별 요약 `summary`

- `-month YYYY-MM` 필수, `-top N`은 1 이상이며 기본값 5.
- 총수입, 총지출, 잔액(총수입 − 총지출), 카테고리별 지출 TOP N을 출력한다. 금액이 같으면 카테고리 이름순이다.
- 예산이 있으면 사용률(소수점 첫째 자리)을 출력하고, **지출 > 예산**이면 경고와 초과 금액을 출력한다. 100%는 초과가 아니다.
- 거래가 없는 달은 `2024-03: 데이터 없음`을 출력한다. 예산이 있으면 예산 금액도 함께 출력한다.
- 파일을 한 번만 읽으며 합계를 누적한다.

```text
$ python -m budget_app summary -month 2024-01 -top 3
총 수입: 3,000,000원
총 지출: 215,000원
잔액: 2,785,000원
예산: 200,000원 (사용률 107.5%)
[경고] 예산을 15,000원 초과했습니다.
지출 TOP 3
1) rent 150,000원
2) food 45,000원
3) transport 20,000원
```

### F-05 예산 `budget`

- `budget set -month YYYY-MM -amount 금액`: 저장한다. 같은 달이 이미 있으면 새 금액으로 바꾼다.
- `budget list`: 저장된 예산을 최근 달부터 출력한다.

### F-06 카테고리 `category`

- `add`: 이름을 묻거나 `-name`으로 받는다. 이미 있으면 오류.
- `list`: 이름순으로 출력한다.
- `remove`: 이름을 묻거나 `-name`으로 받는다. 거래나 반복 내역이 사용 중이면 사용 건수를 알리고 **삭제를 막는다**. 없는 이름이면 오류.

```text
$ python -m budget_app category remove -name food
[오류] 사용 중인 카테고리는 삭제할 수 없습니다: food (거래 1건, 반복 내역 0건)
[힌트] 거래는 update 로 바꾸고, 반복 내역은 recurring remove 로 지우세요.
```

### F-07 거래 수정 `update` (옵션 기반으로 고정)

```text
update -id ID [-date ...] [-type ...] [-category ...] [-amount ...] [-memo ...] [-tags ...]
```

- 전달한 필드만 바꾼다. 바꿀 필드가 하나도 없으면 오류.
- `-tags`는 태그 전체를 교체한다.
- 메모나 태그를 비우려면 `-memo=`, `-tags=`처럼 쓴다. 일부 PowerShell 버전은 `-memo ""`의 빈 문자열을 전달하지 않는다.
- 코드에서 "옵션 없음(`None`)"과 "빈 문자열(`""`)"을 구분한다.
- 없는 id면 `없는 데이터`로 안내하고 파일을 건드리지 않는다.

### F-08 거래 삭제 `delete`

- `-id` 필수. 성공하면 삭제한 id를 출력한다.
- 없는 id면 `없는 데이터`로 안내하고 파일을 건드리지 않는다.

```text
$ python -m budget_app delete -id TX-999999
[오류] 없는 데이터입니다: TX-999999
[힌트] list 또는 search 로 id를 확인하세요.
```

### F-09 가져오기 `import`

- `-from 파일.csv` 필수. 필수 컬럼이 없거나 파일을 읽을 수 없으면 전체를 실패로 처리하고 아무것도 저장하지 않는다.
- 행마다 검증한다. 잘못된 행은 건너뛰고 줄 번호와 이유를 출력한다.
- 올바른 행은 임시 파일을 거쳐 **한 번에** 반영한다. 중간에 중단되면 하나도 반영되지 않는다.
- 하나라도 등록하면 종료 코드 0, 모든 행이 거부되면 1이다. 데이터 행이 없는 파일은 0건으로 정상 종료한다.

```text
$ python -m budget_app import -from import.csv
[건너뜀] 6행: 날짜 형식이 올바르지 않습니다 (YYYY-MM-DD).
[완료] imported=4, skipped=1
```

### F-10 내보내기 `export`

- `-out 파일.csv` 필수. 기간 조건으로 `-month` 또는 `-from`+`-to`(둘 다)를 반드시 받는다. 둘 다 주면 모두 만족하는 거래만 내보낸다.
- 저장된 순서대로 한 건씩 스트리밍하며 쓴다.
- 같은 이름의 파일이 있으면 덮어쓴다. 임시 파일에 먼저 쓰므로 실패해도 기존 파일은 남는다.
- `-out`이 4.1의 저장 파일을 가리키면 거부한다.

```text
$ python -m budget_app export -out export.csv -month 2024-01
[완료] export.csv (4 records)
```

### F-11 백업 `backup` (보너스 1)

- `<data-dir>/backups/backup-YYYYMMDD-HHMMSS.zip`에 저장 파일(`*.jsonl`) 전체를 묶는다.
- 같은 이름이 있으면 덮어쓰지 않고 `-1`, `-2`를 붙인다.
- 만든 뒤 zip을 다시 열어 손상 여부를 확인하고 경로를 출력한다.
- 복구는 아래처럼 압축을 풀어 덮어쓴다. 현재 데이터를 덮어쓰므로 먼저 `backup`을 실행한다.

```bash
python -m zipfile -e data/backups/backup-20240131-093012.zip data
```

### F-12 반복 내역 `recurring` (보너스 2)

- `recurring add`: 타입 -> 카테고리 -> 금액 -> 매월 며칠(1~31) -> 메모 -> 태그를 대화형으로 받는다.
- `recurring list`: 등록된 규칙을 표로 출력한다.
- `recurring remove -id RC-0001`: 규칙만 삭제한다. 이미 만들어진 거래는 남는다.
- `recurring run -month YYYY-MM`: 모든 규칙으로 그달의 거래를 한 번에 만든다.
  - 그달에 없는 날짜는 말일로 맞춘다. 31일 규칙의 2024년 2월 거래는 `2024-02-29`이다.
  - 거래의 `source`가 `규칙id:월`과 같으면 이미 만든 것으로 보고 건너뛴다. 여러 번 실행해도 중복되지 않는다.
  - 만들어진 거래를 직접 삭제한 뒤 다시 실행하면 새로 만들어진다.

```text
$ python -m budget_app recurring run -month 2024-02
[완료] 2024-02 생성=1, 건너뜀=0
$ python -m budget_app recurring run -month 2024-02
[완료] 2024-02 생성=0, 건너뜀=1
```

### F-13 테이블 정렬 출력 (보너스 3)

- `list`, `search`, `budget list`, `recurring list`가 같은 포맷터를 쓴다.
- 한글은 터미널에서 두 칸을 차지하므로 `len()`이 아니라 `unicodedata.east_asian_width()`로 폭을 계산한다.
- 글자는 왼쪽, 금액은 오른쪽 정렬하고 천 단위 쉼표를 넣는다.
- 폭 30칸을 넘는 메모는 `...`로 줄인다. 저장된 값은 바꾸지 않는다.

---

## 6. 공통 규칙

### 6.1 오류 출력과 종료 코드

모든 오류는 스택트레이스 없이 아래 형식으로 **stderr**에 출력합니다.

```text
[오류] 원인
[힌트] 해결 방법
```

| 코드 | 상황 |
| --- | --- |
| `0` | 정상 종료. 조회 결과가 없는 경우도 포함 |
| `1` | 실행 오류: 없는 id, 사용 중 카테고리, 파일 읽기·쓰기 실패, 손상된 파일, 입력 도중 끊김(EOF), 예상하지 못한 오류 |
| `2` | 입력 오류: 잘못된 명령·옵션, 옵션 값 검증 실패 |
| `130` | 사용자가 Ctrl+C로 취소 |

- `argparse`의 기본 오류 문구는 영어이므로 `error()`를 재정의해 같은 형식으로 맞춘다.
- 예상하지 못한 오류의 스택트레이스는 화면이 아니라 `app.log`에만 남긴다.

### 6.2 데코레이터

| 데코레이터 | 역할 | 적용 위치 |
| --- | --- | --- |
| `@handle_errors` | 예외를 오류 메시지와 종료 코드로 변환 | 프로그램 진입 함수 |
| `@log_execution` | 명령 이름과 성공·실패를 `app.log`에 기록 | 명령 실행 함수 |
| `@measure_time` | 실행 시간을 `app.log`에 기록 | 명령 실행 함수 |

- `functools.wraps`로 원래 함수의 이름과 설명을 유지한다.
- 로그에 금액과 메모는 남기지 않는다.

### 6.3 스트리밍

- 거래 파일은 `iter_all() -> Iterator[Transaction]` 제너레이터로만 읽는다.
- `read()`, `readlines()`, `list(iter_all())`로 거래 전체를 메모리에 올리지 않는다.
- 필터도 제너레이터로 만들어 `읽기 -> 필터 -> 정렬/집계 -> 출력`으로 연결한다.
- **합격 기준**: `list -limit 10`의 최대 메모리가 1천 건일 때와 10만 건일 때 비슷하다(`tracemalloc`으로 측정).

### 6.4 저장 원자성 (보너스 4)

| 작업 | 방식 |
| --- | --- |
| `add` | 파일 끝에 한 줄 추가 후 `flush` + `os.fsync`. 마지막 줄에 줄바꿈이 없으면 먼저 넣는다 |
| `update`, `delete`, `import`, `recurring run` | 같은 폴더의 임시 파일에 전체를 쓰고 `flush` + `os.fsync` 후 `os.replace` |
| 카테고리, 예산, 반복 규칙, 번호 변경 | 위와 같은 임시 파일 교체 |

- `os.rename`은 Windows에서 대상 파일이 있으면 실패하므로 `os.replace`를 쓴다.
- 임시 파일은 반드시 같은 폴더에 만든다. 다른 드라이브로는 원자적 교체가 되지 않는다.
- Windows에서는 열려 있는 파일을 교체할 수 없다. 원본을 읽는 제너레이터가 끝나 파일이 닫힌 뒤 교체한다.
- 실패하면 임시 파일을 지우고 원본은 그대로 둔다.

### 6.5 초기화

`-help`를 제외한 모든 명령은 시작할 때 폴더와 저장 파일을 확인하고, 없으면 만든 뒤 한 번 안내합니다.

```text
[안내] 저장 파일을 초기화했습니다: ./data
```

---

## 7. 프로그램 구조

```text
.
├── README.md
├── .gitignore
├── budget_app/
│   ├── __init__.py
│   ├── __main__.py       # python -m budget_app 진입점
│   ├── cli.py            # 명령·옵션 정의, 명령별 실행 함수
│   ├── prompts.py        # input() 대화형 입력과 재입력
│   ├── services.py       # 업무 규칙: CategoryService, BudgetService, RecurringService
│   ├── repositories.py   # JSONL 읽기·쓰기, 원자적 교체, 백업
│   ├── csv_io.py         # CSV 읽기·쓰기
│   ├── models.py         # dataclass
│   ├── validators.py     # 입력 검증
│   ├── formatter.py      # 표와 금액 출력
│   ├── decorators.py     # 예외·로그·시간 측정
│   └── errors.py         # 사용자 정의 예외
└── tests/
```

### 계층별 책임

| 계층 | 모듈 | 하는 일 | 하지 않는 일 |
| --- | --- | --- | --- |
| CLI | `cli`, `prompts`, `formatter` | 입력을 받고 결과를 출력 | 파일을 직접 열기 |
| 서비스 | `services` | 검색·요약·중복 방지 등 규칙 처리 | `print()`, `input()` |
| 저장소 | `repositories`, `csv_io` | 파일과 객체 사이 변환, 안전한 저장 | 업무 규칙 판단 |
| 모델 | `models`, `validators`, `errors` | 데이터 구조와 값의 규칙 | 다른 계층 가져오기 |

의존 방향은 `CLI -> 서비스 -> 저장소 -> 모델` 한 방향입니다.

### 핵심 계약

모든 함수의 인자와 반환값에 타입 힌트를 씁니다. 아래 이름과 형태를 기준으로 구현합니다.

```python
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from typing import Literal

TransactionType = Literal["income", "expense"]


@dataclass(frozen=True)
class Transaction:
    id: str
    type: TransactionType
    date: str
    amount: int
    category: str
    memo: str = ""
    tags: list[str] = field(default_factory=list)
    source: str | None = None


@dataclass(frozen=True)
class SearchFilter:
    date_from: str | None = None
    date_to: str | None = None
    category: str | None = None
    type: TransactionType | None = None
    keyword: str | None = None
    tag: str | None = None


class TransactionRepository:
    def iter_all(self) -> Iterator[Transaction]: ...
    def append(self, transaction: Transaction) -> None: ...
    def replace_all(self, transactions: Iterable[Transaction]) -> None: ...


class BudgetService:
    def add(self, draft: "TransactionDraft") -> Transaction: ...
    def latest(self, limit: int) -> list[Transaction]: ...
    def search(self, condition: SearchFilter, limit: int | None = None) -> list[Transaction]: ...
    def summarize(self, month: str, top: int) -> "MonthlySummary": ...
```

나머지 클래스는 `TransactionDraft`(id가 없는 입력값), `MonthlySummary`, `Budget`, `RecurringRule`, `CategoryStore`, `BudgetStore`, `RecurringStore`, `IdSequence`, `RecurringService`입니다.

`from`은 Python 예약어라 `args.from`으로 읽을 수 없습니다. `argparse`에서 `dest="date_from"`, `dest="csv_path"`처럼 이름을 따로 지정합니다.

---

## 8. 구현 로드맵

### 진행 규칙

- 앞 STEP의 완료 조건을 모두 통과한 뒤 다음으로 넘어간다.
- 한 STEP은 해당 범위만 구현한다. 뒤 STEP의 기능을 미리 만들지 않는다.
- 명세를 바꿔야 하면 이 문서를 먼저 고치고 코드를 맞춘다.
- STEP마다 테스트를 추가하고 한 번 이상 커밋한다. 끝나면 표의 상태를 `완료`로 바꾼다.
- 종료 코드는 명령 직후 `echo $?`(bash/zsh) 또는 `echo $LASTEXITCODE`(PowerShell)로 확인한다.

| STEP | 내용 | 관련 명세 | 상태 |
| --- | --- | --- | --- |
| 0 | 프로젝트 뼈대 | 7 | 완료 |
| 1 | 모델과 입력 검증 | 4.2, 4.3 | 완료 |
| 2 | JSONL 저장소 | 4.1, 6.3, 6.4, 6.5 | 완료 |
| 3 | CLI 골격과 데코레이터 | 6.1, 6.2 | 완료 |
| 4 | 카테고리 | F-06 | 완료 |
| 5 | 추가·목록·표 출력 | F-01, F-02, F-13 | 완료 |
| 6 | 검색 | F-03 | 완료 |
| 7 | 수정·삭제 | F-07, F-08 | 완료 |
| 8 | 예산·월별 요약 | F-04, F-05 | 완료 |
| 9 | 가져오기·내보내기 | F-09, F-10 | 완료 |
| 10 | 백업 | F-11 | 완료 |
| 11 | 반복 내역 | F-12 | 완료 |
| 12 | 최종 점검 | 9 | 완료 |

### STEP 0. 프로젝트 뼈대

- **만들 것**: 7장의 폴더와 빈 모듈, `__main__.py`, `.gitignore`(`data/`, `demo-data/`, `__pycache__/`, `*.csv`)
- **완료 조건**
  - [ ] `python -m budget_app`이 오류 없이 실행된다
  - [ ] `git status`에 `data/`가 나타나지 않는다
- **커밋 예시**: `chore: 프로젝트 구조 생성`

### STEP 1. 모델과 입력 검증

- **만들 것**: `errors.py`, `models.py`, `validators.py`, `tests/test_validators.py`
- **완료 조건**
  - [ ] 4.3 표의 통과·거부 예시가 모두 테스트로 있고 통과한다
  - [ ] 예외가 원인, 힌트, 종료 코드를 가진다
  - [ ] `Transaction`을 dict로 바꿨다가 되돌려도 값이 같다
- **커밋 예시**: `feat: 거래 모델과 입력 검증 추가`

### STEP 2. JSONL 저장소

- **만들 것**: `repositories.py`, `tests/test_repositories.py`(임시 폴더 사용)
- **완료 조건**
  - [ ] 빈 폴더에서 저장 파일과 기본 카테고리가 만들어진다
  - [ ] 저장소 객체를 새로 만들어도 저장한 거래가 그대로 읽힌다
  - [ ] `iter_all()`이 제너레이터를 반환한다
  - [ ] 쓰는 도중 예외를 일으켜도 원본이 그대로이고 임시 파일이 남지 않는다
  - [ ] 마지막 거래를 삭제하고 추가해도 id가 재사용되지 않는다
  - [ ] 손상된 줄이 있으면 파일명과 줄 번호가 오류에 나온다
- **커밋 예시**: `feat: JSONL 저장소와 원자적 저장 구현`

### STEP 3. CLI 골격과 데코레이터

- **만들 것**: `cli.py`의 파서(`allow_abbrev=False`로 옵션 축약 금지, `-help`는 `add_argument("-help", action="help")`로 직접 정의), `decorators.py`, `tests/test_cli.py`
- **완료 조건**
  - [ ] `-help`가 사용법을 출력하고 종료 코드가 0이다
  - [ ] 없는 명령이 `[오류]`/`[힌트]`로 출력되고 종료 코드가 2이다
  - [ ] `-datadir`이 명령 앞과 뒤에서 모두 동작한다(하위 파서의 기본값은 `argparse.SUPPRESS`)
  - [ ] 예상하지 못한 예외의 스택트레이스가 화면에는 없고 `app.log`에는 있다
- **커밋 예시**: `feat: CLI 골격과 공통 데코레이터 추가`

### STEP 4. 카테고리

- **만들 것**: `category add/list/remove`, `prompts.py`의 입력 함수
- **완료 조건**
  - [ ] 추가한 카테고리가 재실행 후에도 `list`에 나온다
  - [ ] `Food`를 추가하면 기존 `food`와 중복으로 처리된다
  - [ ] 거래가 사용 중인 카테고리는 삭제되지 않고 종료 코드가 1이다(`add`가 아직 없으므로 테스트에서 저장소로 거래를 넣는다)
- **커밋 예시**: `feat: 카테고리 관리 명령 추가`

### STEP 5. 추가·목록·표 출력

- **만들 것**: `add`, `list`, `formatter.py`
- **완료 조건**
  - [ ] F-01 예시처럼 잘못된 항목만 다시 묻는다
  - [ ] 입력 중 Ctrl+C를 누르면 저장되지 않고 종료 코드가 130이다
  - [ ] 과거 날짜를 나중에 추가해도 날짜 기준 최신순으로 나온다
  - [ ] 한글 메모가 있어도 표의 세로줄이 맞는다
  - [ ] 10만 건에서 6.3의 메모리 기준을 만족한다
- **커밋 예시**: `feat: 거래 추가와 목록 조회 구현`

### STEP 6. 검색

- **만들 것**: `search`, 필터 제너레이터
- **완료 조건**
  - [ ] 조건마다 하나씩, 조건을 결합한 경우 하나 이상의 테스트가 있다
  - [ ] 시작일과 종료일 당일 거래가 포함된다
  - [ ] 시작일이 종료일보다 늦으면 종료 코드가 2이다
- **커밋 예시**: `feat: 조건 검색 구현`

### STEP 7. 수정·삭제

- **만들 것**: `update`, `delete`
- **완료 조건**
  - [ ] 전달한 필드만 바뀌고 나머지 필드와 다른 거래는 그대로다
  - [ ] `-memo=`로 메모가 비워진다
  - [ ] 없는 id면 종료 코드가 1이고 파일 내용이 바뀌지 않는다
  - [ ] Windows에서 실행한다면 파일 교체가 권한 오류 없이 끝난다
- **커밋 예시**: `feat: 거래 수정과 삭제 구현`

### STEP 8. 예산·월별 요약

- **만들 것**: `budget set/list`, `summary`
- **완료 조건**
  - [ ] F-04 예시와 같은 합계, 사용률, 경고가 나온다
  - [ ] 지출이 예산과 같으면 100.0%이고 경고가 없다
  - [ ] 거래가 없는 달은 `데이터 없음`이 나온다
  - [ ] 같은 달 예산을 다시 저장하면 값이 바뀌고 줄이 늘지 않는다
- **커밋 예시**: `feat: 예산과 월별 요약 구현`

### STEP 9. 가져오기·내보내기

- **만들 것**: `csv_io.py`, `import`, `export`
- **완료 조건**
  - [ ] 내보낸 파일을 빈 데이터 폴더에 가져오면 id를 제외한 내용이 같다
  - [ ] 쉼표가 든 메모와 여러 태그가 깨지지 않는다
  - [ ] 잘못된 행의 줄 번호와 이유가 출력된다
  - [ ] 기간 조건 없는 `export`가 종료 코드 2로 끝난다
- **커밋 예시**: `feat: CSV 가져오기와 내보내기 구현`

### STEP 10. 백업 (보너스)

- **만들 것**: `backup`
- **완료 조건**
  - [ ] 파일명에 날짜와 시각이 있고 저장 파일이 모두 들어 있다
  - [ ] 같은 초에 두 번 실행해도 두 파일이 모두 남는다
  - [ ] 데이터를 지운 뒤 F-11의 방법으로 복구된다
- **커밋 예시**: `feat: 데이터 백업 구현`

### STEP 11. 반복 내역 (보너스)

- **만들 것**: `recurring add/list/remove/run`, 카테고리 삭제 검사에 반복 내역 추가
- **완료 조건**
  - [ ] 31일 규칙이 2024년 2월에 `2024-02-29`로 만들어진다
  - [ ] 같은 달에 두 번 실행해도 거래가 늘지 않는다
  - [ ] 반복 내역만 사용하는 카테고리도 삭제되지 않는다
- **커밋 예시**: `feat: 반복 내역 구현`

### STEP 12. 최종 점검

- **할 일**: 9장 시나리오 실행, 10장 추적표 확인, README와 실제 동작 비교
- **완료 조건**
  - [ ] 전체 테스트가 통과한다
  - [ ] 9장의 결과가 모두 일치한다
  - [ ] 모든 명령의 `-help`가 동작한다
  - [ ] 표준 라이브러리가 아닌 import가 없다
- **커밋 예시**: `docs: 최종 점검 결과 반영`

---

## 9. 최종 인수 시나리오

아래 내용을 `import.csv`(UTF-8)로 저장합니다. 마지막 행은 일부러 넣은 잘못된 날짜입니다.

```csv
date,type,category,amount,memo,tags
2024-01-05,expense,rent,150000,월세,fixed
2024-01-15,expense,food,45000,점심,"meal,friend"
2024-01-25,income,salary,3000000,1월 월급,fixed
2024-01-28,expense,transport,20000,교통카드 충전,
2024-02-30,expense,food,10000,잘못된 날짜,
```

빈 폴더에서 시작하도록 모든 명령에 `-datadir demo-data`를 붙여 순서대로 실행합니다.

| # | 명령 | 기대 결과 | 코드 |
| --- | --- | --- | --- |
| 1 | `category list` | 초기화 안내와 기본 카테고리 5개 | 0 |
| 2 | `import -from import.csv` | `imported=4, skipped=1`, 6행 오류 안내 | 0 |
| 3 | `list -limit 3` | TX-000004, TX-000003, TX-000002 순서 | 0 |
| 4 | `search -tag fixed -type expense` | TX-000001 한 건 | 0 |
| 5 | `budget set -month 2024-01 -amount 200000` | 저장 완료 | 0 |
| 6 | `summary -month 2024-01 -top 3` | 지출 215,000원, 107.5%, 15,000원 초과 경고 | 0 |
| 7 | `update -id TX-000002 -amount 15000` | 수정 완료 | 0 |
| 8 | `summary -month 2024-01` | 지출 185,000원, 92.5%, 경고 없음 | 0 |
| 9 | `backup` | 타임스탬프가 있는 zip 생성 | 0 |
| 10 | `delete -id TX-000004` | 삭제 완료 | 0 |
| 11 | `delete -id TX-000004` | 없는 데이터 안내 | 1 |
| 12 | `category remove -name food` | 사용 중이라 삭제 거부 | 1 |
| 13 | `recurring add` (expense, rent, 150000, 31일) | `RC-0001` 저장 | 0 |
| 14 | `recurring run -month 2024-02` | `2024-02-29` 거래 `TX-000005` 생성(4번 재사용 안 함) | 0 |
| 15 | `recurring run -month 2024-02` | 생성=0, 건너뜀=1 | 0 |
| 16 | `export -out export.csv -month 2024-01` | 3 records | 0 |
| 17 | `export -out export.csv` | 기간 조건 필요 안내 | 2 |
| 18 | `summary -month 2024-03` | 데이터 없음 | 0 |

---

## 10. 과제 요구사항 추적표

| 과제 요구사항 | 이 문서 | STEP |
| --- | --- | --- |
| `python -m budget_app` 실행, 모든 명령 `-help` | 2, 5 | 3, 12 |
| 기본 입력은 대화형, 일부 명령은 옵션 허용 | 2, F-01 | 4, 5 |
| 옵션 표기 통일 | D-02 | 3 |
| Transaction 필수 필드, dataclass, 클래스 2개 이상 | 4.2, 7 | 1, 2 |
| 날짜·금액·타입·카테고리 검증 | 4.3 | 1 |
| JSONL/CSV 중 하나, 3개 이상 파일로 영구 저장 | D-01, 4.1 | 2 |
| 저장 폴더 변경 옵션 | 4.1 | 3 |
| 초기 실행 처리, 빈 카테고리 동작 | D-03, 6.5 | 2 |
| `add` 후 id 출력, 미등록 카테고리 안내 | F-01 | 5 |
| `list` 최신순, `-limit`, 스트리밍 | F-02, 6.3 | 5 |
| `search` 조건 5종, 최신순, 스트리밍 | F-03, 6.3 | 6 |
| `summary` 합계·잔액·TOP N·데이터 없음 | F-04 | 8 |
| 예산 저장·조회, 사용률, 초과 경고 | F-04, F-05 | 8 |
| 카테고리 추가·목록·삭제, 사용 중 처리 | D-05, F-06 | 4, 11 |
| `update` 방식 고정, 없는 id 처리 | D-04, F-07 | 7 |
| `delete`, 없는 id 처리 | F-08 | 7 |
| 수정·삭제 저장 안정성 | 6.4 | 2, 7 |
| `import`/`export`, 기간 조건 필수, CSV 스키마 | 4.4, F-09, F-10 | 9 |
| 데코레이터 1개 이상 실제 적용 | 6.2 | 3 |
| 스택트레이스 금지, 원인+힌트, 종료 코드 | 6.1 | 3 |
| 타입 힌트 | 7 | 전체 |
| 3개 이상 모듈로 분리 | 7 | 0 |
| Python 3.10 이상, 표준 라이브러리만 사용 | 1 | 12 |
| README 필수 항목(실행, 저장 위치·형식, 명령 예시, CSV 스키마) | 2, 4.1, 4.4 | 12 |
| 보너스 1: 백업 | F-11 | 10 |
| 보너스 2: 반복 내역 | F-12 | 11 |
| 보너스 3: 테이블 정렬 | F-13 | 5 |
| 보너스 4: 저장 원자성 강화 | 6.4 | 2, 7 |
