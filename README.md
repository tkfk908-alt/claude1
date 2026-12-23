# claude1

'누굴 뽑을까?' 작업용 자료 수집.

- `collect/assembly.py`: 열린국회정보 API로 22대 국회의원 명단, 본회의 처리 법안 표결 집계, 법안별 의원 표결을 받아 `data/assembly/`에 저장.
- 실행: Actions → "국회 데이터 수집" → mode `test`(5건씩 시험) 또는 `full`(전체).
- 키는 저장소 비밀값 `ASSEMBLY_KEY`에서만 읽고 기록하지 않음.
