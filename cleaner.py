import logging
from datetime import datetime
from urllib.parse import urlparse, parse_qsl, urlencode

# 모듈별 로거 생성
logger = logging.getLogger(__name__)


# 작성일 형식 표준화
def clean_date(value):
    # 날짜 누락 처리
    if not value or not value.strip():
        return None

    # 날짜 형식 변환
    try:
        return datetime.strptime(
            value.strip(), "%Y.%m.%d"
        ).strftime("%Y-%m-%d")

    except ValueError:
        logger.warning(f"잘못된 날짜 형식: {value}")
        return None


# URL 정규화
def clean_url(url):
    # URL 구조 분리
    parsed_url = urlparse(url)

    # 쿼리 파라미터 추출
    params = parse_qsl(parsed_url.query, keep_blank_values=True)

    # 목록 페이지 번호 파라미터 제거
    params = [(key, value) for key, value in params if key != "pgno"]

    # 쿼리 문자열 재구성
    query = urlencode(params)

    # 정규화된 URL 반환
    return parsed_url._replace(query=query).geturl()


# 문자열 공백 정제 및 결측값 처리
def clean_text(value):
    if value is None:
        return None

    text = " ".join(value.split())

    return text if text else None


# 전체 게시글 데이터 정제
def clean_posts(posts):
    cleaned_posts = []

    for post in posts:
        cleaned_post = {
            "post_id": post["post_id"],
            "title": clean_text(post["title"]),
            "published_date": clean_date(post["published_date"]),
            "author": clean_text(post["author"]),
            "category": clean_text(post["category"]),
            "url": clean_url(post["url"]),
            "content": post["content"],
            "attachment_count": post["attachment_count"]
        }

        cleaned_posts.append(cleaned_post)

    return cleaned_posts