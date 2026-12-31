"""Freeze the independent PRODUCT.md review and check nearby false positives."""
import pytest

from korean_security_mcp import server as s
from test_cases import ARTICLES

REVIEW = [
    ("A", "전자지갑 앱이 지문 인식 센서를 쓰기 전 어떤 접근권한 안내가 필요한가요?"),
    ("A", "모바일 번역기에서 음성 입력을 쓰려면 녹음 장치 이용 목적을 고지해야 할까요?"),
    ("G", "반려동물 산책 서비스가 보호자 스마트워치에서 현재 위치를 수집할 때 필요한 동의는?"),
    ("G", "공유자전거 업체가 대여자별 출발지와 도착지의 지리 좌표를 받아도 될까요?"),
    ("P", "개인정보 취급 직원에게 보안 교육을 실시하는 등 안전조치를 취할 근거가 궁금합니다."),
    ("P", "신청인 서류 파일을 담은 이동식 디스크의 도난을 막으려면 어떤 보호 대책을 세워야 하나요?"),
    ("PR", "고객센터 관리자가 회원 전화번호를 열람한 로그를 분기마다 검사해도 되나요?"),
    ("PR", "병원 전산실에서 환자 차트 조회기록을 별도 매체에 백업해야 하나요?"),
    ("X", "모바일 앱 약관에서 만 14세 미만 회원의 법정대리인 동의는 어떻게 확인하나요?"),
    ("X", "정보보호 최고책임자를 지정해야 하는 기업의 매출 기준은 무엇인가요?"),
]
BOUNDARIES = [
    ("X", "회의 녹음 장치를 구매할 때 배터리 수명을 어떻게 확인하나요?"),
    ("X", "모바일 편집 앱에서 녹음 파일의 잡음을 없애려면 어떻게 하나요?"),
    ("X", "공개 행사 포스터를 담은 이동식 디스크의 도난 방지 대책이 궁금합니다."),
    ("X", "녹음 파일을 저장한 USB의 폴더 위치를 바꾸려면 어떻게 하나요?"),
    ("A", "지도 앱이 GPS 접근권한을 요청하는 팝업에는 어떤 안내가 필요한가요?"),
    ("G", "회원이 개인위치정보 수집에 동의하기를 거부할 수 있나요?"),
    ("AG", "앱 GPS 권한 안내와 개인위치정보 수집 동의를 모두 확인하고 싶어요."),
    ("X", "휴대폰 GPS 수신 감도가 약한데 개선하려면 어떻게 하나요?"),
]


@pytest.mark.parametrize(
    "code,question",
    REVIEW + BOUNDARIES,
    ids=[f"{i:02d}-{code}" for i, (code, _) in enumerate(REVIEW + BOUNDARIES, 1)],
)
def test_product_intent(code, question):
    expected = set() if code == "X" else {ARTICLES[key] for key in code}
    rows = s.find_legal_basis(question)
    assert {(r["title"], r["article"]) for r in rows} == expected, question
    assert len(rows) == len(expected)
