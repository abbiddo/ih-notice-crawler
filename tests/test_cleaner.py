from cleaner import clean_date, clean_url, clean_text, clean_posts


# 작성일 정제 테스트
def test_clean_date():
    # 정상 날짜
    assert clean_date("2026.12.03") == "2026-12-03"
    assert clean_date("2026.1.3") == "2026-01-03"

    # 앞뒤 공백
    assert clean_date(" 2026.12.03 ") == "2026-12-03"

    # 잘못된 날짜
    assert clean_date("2026.02.30") is None
    assert clean_date("2026.13.01") is None
    assert clean_date("abc") is None

    # 결측값
    assert clean_date("") is None
    assert clean_date("   ") is None
    assert clean_date(None) is None

    print("작성일 정제 테스트 통과")


# URL 정규화 테스트
def test_clean_url():
    base_url = (
        "https://www.ih.co.kr/main/bbs/bbsMsgDetail.do"
        "?msg_seq=4518&cate1=general&bcd=notice&pgdiv=general"
    )

    # 페이지 번호 제거
    assert clean_url(base_url + "&pgno=1") == base_url
    assert clean_url(base_url + "&pgno=10") == base_url

    # 페이지 번호가 없는 경우
    assert clean_url(base_url) == base_url

    # 페이지 번호가 중간에 위치하는 경우
    assert clean_url(
        base_url.replace("&cate1", "&pgno=3&cate1")
    ) == base_url

    print("URL 정규화 테스트 통과")


# 문자열 공백 정제 및 결측값 처리 테스트
def test_clean_text():
    # 정상 문자열
    assert clean_text("입주자 모집 공고") == "입주자 모집 공고"

    # 앞뒤 공백
    assert clean_text("  입주자 모집 공고  ") == "입주자 모집 공고"

    # 연속 공백
    assert clean_text("입주자   모집 공고") == "입주자 모집 공고"

    # 특수 공백
    assert clean_text("입주자\xa0모집 공고") == "입주자 모집 공고"

    # 탭 및 줄바꿈
    assert clean_text("입주자\t모집\n공고") == "입주자 모집 공고"


    # 결측값
    assert clean_text("") is None
    assert clean_text("   ") is None
    assert clean_text("\xa0") is None
    assert clean_text(None) is None

    print("문자열 정제 테스트 통과")


# 전체 게시글 정제 테스트
def test_clean_posts():
    posts = [
        {
            "post_id": "4518",
            "title": "입주자  모집 공고",
            "published_date": "2026.12.03",
            "author": "주거복지처",
            "category": "",
            "url": "https://www.ih.co.kr/main/bbs/bbsMsgDetail.do?msg_seq=4518&pgno=1",
            "content": "○ 계약 일정  ※ 참고사항",
            "attachment_count": 0
        }
    ]

    cleaned_posts = clean_posts(posts)
    post = cleaned_posts[0]

    assert len(cleaned_posts) == 1
    assert post["post_id"] == "4518"
    assert post["title"] == "입주자 모집 공고"
    assert post["published_date"] == "2026-12-03"
    assert post["author"] == "주거복지처"
    assert post["category"] is None
    assert post["url"] == "https://www.ih.co.kr/main/bbs/bbsMsgDetail.do?msg_seq=4518"
    assert post["content"] == "○ 계약 일정  ※ 참고사항"
    assert post["attachment_count"] == 0

    # 정제 전 데이터가 변경되지 않았는지 확인
    assert post["content"] == posts[0]["content"]

    # 수집 데이터가 없는 경우
    assert clean_posts([]) == []

    print("전체 게시글 정제 테스트 통과")


if __name__ == "__main__":
    print("\n========== 작성일 정제 테스트 ==========")
    test_clean_date()
    print("\n========== URL 정규화 테스트 ==========")
    test_clean_url()
    print("\n========== 문자열 정제 테스트 ==========")
    test_clean_text()
    print("\n========== 전체 게시글 정제 테스트 ==========")
    test_clean_posts()