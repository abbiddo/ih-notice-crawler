import requests
from unittest.mock import patch
from crawler import parse_list, parse_detail, fetch_details


# 상세 페이지 파싱 오류 테스트
def test_parse_detail():
    html_list = [
        "<html><body>본문 영역 없음</body></html>",
        '<div class="board_view"><div class="con"><div class="detail"></div></div></div>'
    ]

    for html in html_list:
        try:
            parse_detail(html)
        except ValueError as error:
            print("테스트 통과:", error)
        else:
            raise AssertionError("예상한 예외가 발생하지 않았습니다.")


# 목록 데이터 누락 테스트
def test_parse_list():
    html = """
    <div class="board_list">
        <ul class="generalList">
            <li><p class="title"><a href="?msg_seq=1">정상 공고</a></p></li>
            <li><p class="title"><a href="?msg_seq=2"></a></p></li>
            <li><p class="title"><a>URL 누락</a></p></li>
            <li><p class="title"><a href="?bcd=notice">ID 누락</a></p></li>
        </ul>
    </div>
    """

    posts = parse_list(html)

    assert len(posts) == 1
    assert posts[0]["post_id"] == "1"

    print("목록 데이터 누락 테스트 통과")


# 일부 게시글 수집 실패 테스트
def test_fetch_details():
    posts = [
        {"post_id": str(i), "url": f"https://example.com/{i}"}
        for i in range(1, 5)
    ]

    valid_html = """
    <div class="board_view">
        <div class="con">
            <div class="detail">정상 본문</div>
        </div>
    </div>
    """

    results = [
        requests.Timeout("응답 시간 초과"),
        requests.HTTPError("HTTP 404"),
        "<html>본문 영역 없음</html>",
        valid_html
    ]

    with patch("crawler.fetch_html", side_effect=results), \
         patch("crawler.time.sleep"):

        completed_posts, failed_count = fetch_details(posts)

    assert len(completed_posts) == 1
    assert failed_count == 3
    assert completed_posts[0]["post_id"] == "4"
    assert completed_posts[0]["content"] == "정상 본문"

    print("일부 게시글 수집 실패 테스트 통과")



test_parse_detail()
test_parse_list()
test_fetch_details()

print("\n전체 테스트 통과")