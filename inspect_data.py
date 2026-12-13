import re
import logging
import unicodedata
from collections import Counter

# 모듈별 로거 생성
logger = logging.getLogger(__name__)


# 수집 데이터 품질 검사
def inspect_posts(posts):
    if not posts:
        logger.warning("수집된 데이터가 없어 품질 검사를 생략합니다.")
        return

    fields = [
        "post_id", "title", "published_date",
        "author", "category", "url",
        "content", "attachment_count"
    ]

    text_fields = ["title", "author", "category", "content"]

    logger.info(f"데이터 품질 검사 시작 | 전체: {len(posts)}건")

    # 필드별 결측값 확인
    missing_counts = {}

    for field in fields:
        missing_counts[field] = sum(
            post.get(field) is None
            or not str(post.get(field)).strip()
            for post in posts
        )
    
    logger.debug(f"결측값: {missing_counts}")

    # 중복 게시글 ID 확인
    ids = Counter(post["post_id"] for post in posts)
    duplicate_count = sum(count - 1 for count in ids.values())

    logger.debug(f"중복 게시글: {duplicate_count}건")

    # 필드별 고유값 및 빈도 확인
    for field in ["author", "category", "attachment_count"]:
        counts = Counter(post.get(field) for post in posts)
        logger.debug(f"고유값 분포 | {field}: {dict(counts)}")

    # 연속 일반 공백 확인
    space_counts = {}

    for field in text_fields:
        space_counts[field] = sum(
            bool(re.search(r" {2,}", post.get(field) or ""))
            for post in posts
        )

    logger.debug(f"연속 공백: {space_counts}")

    # 문자 종류 및 등장 빈도 확인

    char_counts = Counter()

    for post in posts:
        for field in text_fields:
            for char in post.get(field) or "":
                if not char.isalnum():
                    char_counts[char] += 1

    logger.debug(f"문자 구성 확인 | 총 {len(char_counts)}종")

    for char, count in char_counts.most_common():
        logger.debug(
            f"{repr(char)} "
            f"{unicodedata.name(char, '이름 없음')} "
            f"{count}회"
        )