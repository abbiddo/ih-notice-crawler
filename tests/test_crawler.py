import requests
from unittest.mock import patch
from crawler import parse_list, parse_detail, fetch_details, crawl_pages, parse_max_pages


# 상세 페이지 파싱 테스트
def test_parse_detail():
    html = "<html><body>본문 영역 없음</body></html>"

    try:
        parse_detail(html)

    except ValueError as error:
        print(f"상세 페이지 파싱 예외 테스트 통과: {error}")

    else:
        raise AssertionError("예상한 예외가 발생하지 않았습니다.")


# 목록 데이터 누락 테스트
def test_parse_list():
    html = """
    <div class="board_list">
        <ul class="generalList">
            <li><p class="title"><a href="/main/bbs/bbsMsgDetail.do?msg_seq=1">정상 공고</a></p></li>
            <li><p class="title"><a href="/main/bbs/bbsMsgDetail.do?msg_seq=2"></a></p></li>
            <li><p class="title"><a>URL 누락</a></p></li>
            <li><p class="title"><a href="/main/bbs/bbsMsgDetail.do">ID 누락</a></p></li>
            <li><p class="title"><a href="https://example.com/?msg_seq=3">외부 URL</a></p></li>
            <li><p class="title"><a href="/wrong?msg_seq=4">잘못된 경로</a></p></li>
            <li><p class="title"><a href="https://[invalid">잘못된 URL 형식</a></p></li>
        </ul>
    </div>
    """

    posts, failed_count = parse_list(html)

    assert len(posts) == 1
    assert failed_count == 6
    assert posts[0]["post_id"] == "1"

    print("목록 데이터 누락 테스트 통과")


# 최대 페이지 수 파싱 예외 테스트
def test_parse_max_pages():
    html = """
    <p class="paging dp_pc">
        <a href="?pgno=10" class="btn_last">마지막 페이지</a>
    </p>
    """

    # 정상적인 최대 페이지 번호
    assert parse_max_pages(html) == 10

    # 마지막 페이지 링크 누락
    assert parse_max_pages("<html></html>") is None

    # 페이지 번호 누락
    assert parse_max_pages(html.replace("pgno=10", "")) is None

    # 잘못된 페이지 번호
    assert parse_max_pages(html.replace("pgno=10", "pgno=abc")) is None

    # 유효하지 않은 페이지 번호
    assert parse_max_pages(html.replace("pgno=10", "pgno=0")) is None

    print("최대 페이지 수 파싱 테스트 통과")


# 최대 페이지 초과 수집 테스트
def test_page_limit():
    html = """
    <p class="paging dp_pc">
        <a href="?pgno=2" class="btn_last">마지막 페이지</a>
    </p>
    """

    with patch("crawler.fetch_html", return_value=html), \
         patch("crawler.crawl_page", return_value=([], 0, False)) as mock:

        crawl_pages(10)

    assert mock.call_count == 2

    print("최대 페이지 제한 테스트 통과")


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

        completed_posts, failed_count, stopped = fetch_details(posts)

    assert len(completed_posts) == 1
    assert failed_count == 3
    assert completed_posts[0]["post_id"] == "4"
    assert completed_posts[0]["content"] == "정상 본문"
    assert completed_posts[0]["attachment_count"] == 0
    assert stopped is False    

    print("일부 게시글 수집 실패 테스트 통과")


# 다중 페이지 수집 예외 테스트
def test_crawl_pages():
    html = """
    <p class="paging dp_pc">
        <a href="?pgno=10" class="btn_last">마지막 페이지</a>
    </p>
    """

    results = [
        ([{"post_id": "1"}], 0, False),
        ValueError("목록 영역 누락"),
        ([{"post_id": "3"}], 1, True)
    ]

    with patch("crawler.fetch_html", return_value=html), \
         patch("crawler.crawl_page", side_effect=results) as mock:

        posts, failed_count, failed_page_count = crawl_pages(4)

    assert len(posts) == 2
    assert failed_count == 1
    assert failed_page_count == 1
    assert mock.call_count == 3

    print("다중 페이지 수집 테스트 통과")

# 상세 페이지 접근 제한 테스트
def test_access_limit():
    for status_code in (401, 403, 429):
        posts = [
            {"post_id": str(i), "url": f"https://example.com/{i}"}
            for i in range(1, 4)
        ]

        # 가상의 HTTP 오류 응답 생성
        response = requests.Response()
        response.status_code = status_code

        error = requests.HTTPError(
            f"HTTP {status_code}", response=response
        )

        with patch("crawler.fetch_html", side_effect=error) as mock:
            completed_posts, failed_count, stopped = fetch_details(posts)

        assert len(completed_posts) == 0
        assert failed_count == 1
        assert stopped is True
        assert mock.call_count == 1

        print(f"HTTP {status_code} 접근 제한 테스트 통과")


# 목록 페이지 접근 제한 테스트
def test_list_access_limit():
    html = """
    <p class="paging dp_pc">
        <a href="?pgno=10" class="btn_last">마지막 페이지</a>
    </p>
    """

    # 가상의 HTTP 오류 응답 생성
    response = requests.Response()
    response.status_code = 429
    error = requests.HTTPError("HTTP 429", response=response)

    # 최대 페이지 확인 성공, 첫 번째 목록 페이지 요청 실패
    with patch("crawler.fetch_html", side_effect=[html, error]) as mock:
        posts, failed_count, failed_page_count = crawl_pages(10)

    assert len(posts) == 0
    assert failed_count == 0
    assert failed_page_count == 1
    assert mock.call_count == 2

    print("목록 페이지 접근 제한 테스트 통과")


# 수집 페이지 수 유효성 검사 테스트
def test_invalid_pages():
    for n_pages in [0, -1, 1.5, "10", None]:
        try:
            crawl_pages(n_pages)

        except ValueError as error:
            print(f"잘못된 페이지 수({n_pages}) 테스트 통과: {error}")

        else:
            raise AssertionError("예상한 예외가 발생하지 않았습니다.")


# 목록 페이지 수집 실패 후 수집 지속 테스트
def test_page_failure():
    max_page_html = """
    <p class="paging dp_pc">
        <a href="?pgno=3" class="btn_last">마지막 페이지</a>
    </p>
    """

    list_html = """
    <div class="board_list">
        <ul class="generalList">
            <li><p class="title"><a href="/main/bbs/bbsMsgDetail.do?msg_seq=1">정상 공고</a></p></li>
        </ul>
    </div>
    """

    detail_html = """
    <div class="board_view">
        <div class="con">
            <div class="detail">정상 본문</div>
        </div>
    </div>
    """

    results = [
        max_page_html,
        requests.Timeout("응답 시간 초과"),
        "<html></html>",
        list_html,
        detail_html
    ]

    with patch("crawler.fetch_html", side_effect=results) as mock:
        posts, failed_count, failed_page_count = crawl_pages(3)

    assert len(posts) == 1
    assert failed_count == 0
    assert failed_page_count == 2
    assert mock.call_count == 5
    assert posts[0]["content"] == "정상 본문"
    assert posts[0]["attachment_count"] == 0

    print("목록 페이지 수집 지속 테스트 통과")


# 첨부파일 개수 추출 테스트
def test_attachment_count():
    html = """
    <div class="board_view">
        <div class="add_file">
            <ul>
                <li>첨부파일 1</li>
                <li>첨부파일 2</li>
            </ul>
        </div>
        <div class="con">
            <div class="detail">정상 본문</div>
        </div>
    </div>
    """

    content, attachment_count = parse_detail(html)

    assert content == "정상 본문"
    assert attachment_count == 2

    print("첨부파일 개수 추출 테스트 통과")


# 본문 공백 및 줄바꿈 처리 테스트
def test_detail_text():
    html = """
    <div class="board_view">
        <div class="con">
            <div class="detail">
                <p><span>2026</span><span>년   모집 </span><span> 공고</span></p>
                <p>○ 계약 일정<br>※ 참고&nbsp;&nbsp;사항</p>
            </div>
        </div>
    </div>
    """

    content, attachment_count = parse_detail(html)

    assert content == "2026년 모집 공고\n○ 계약 일정\n※ 참고\xa0\xa0사항"
    assert attachment_count == 0

    print("본문 공백 및 줄바꿈 처리 테스트 통과")


if __name__ == "__main__":
    print("\n========== 상세 페이지 파싱 테스트 ==========")
    test_parse_detail()

    print("\n========== 목록 페이지 파싱 테스트 ==========")
    test_parse_list()

    print("\n========== 최대 페이지 수 파싱 테스트 ==========")
    test_parse_max_pages()

    print("\n========== 최대 페이지 제한 테스트 ==========")
    test_page_limit()

    print("\n========== 개별 게시글 수집 테스트 ==========")
    test_fetch_details()

    print("\n========== 다중 페이지 수집 테스트 ==========")
    test_crawl_pages()

    print("\n========== 상세 페이지 접근 제한 테스트 ==========")
    test_access_limit()

    print("\n========== 목록 페이지 접근 제한 테스트 ==========")
    test_list_access_limit()

    print("\n========== 페이지 수 유효성 검사 테스트 ==========")
    test_invalid_pages()

    print("\n========== 목록 페이지 수집 지속 테스트 ==========")
    test_page_failure()

    print("\n========== 첨부파일 개수 추출 테스트 ==========")
    test_attachment_count()

    print("\n========== 본문 공백 및 줄바꿈 처리 테스트 ==========")
    test_detail_text()

    print("\n" + "=" * 60)
    print("전체 테스트 통과")
    print("=" * 60)