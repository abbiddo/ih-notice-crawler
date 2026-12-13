import re
import unicodedata
from collections import Counter


# 수집 데이터 품질 검사
def inspect_posts(posts):
    fields = [
        "post_id", "title", "published_date",
        "author", "category", "url",
        "content", "attachment_count"
    ]

    text_fields = ["title", "author", "category", "content"]

    print("\n========== 수집 데이터 품질 검사 ==========")
    print(f"전체 게시글: {len(posts)}건")

    # 필드별 결측값 확인
    print("\n[결측값 확인]")

    for field in fields:
        missing_count = sum(
            post.get(field) is None
            or not str(post.get(field)).strip()
            for post in posts
        )
        print(f"{field}: {missing_count}건")

    # 중복 게시글 ID 확인
    print("\n[중복 게시글 확인]")

    ids = Counter(post["post_id"] for post in posts)
    duplicate_count = sum(count - 1 for count in ids.values())

    print(f"중복 게시글: {duplicate_count}건")

    # 필드별 고유값 및 빈도 확인
    print("\n[고유값 및 빈도 확인]")

    for field in ["author", "category", "attachment_count"]:
        counts = Counter(post.get(field) for post in posts)
        print(f"{field}: {dict(counts)}")

    # 연속 일반 공백 확인
    print("\n[연속 공백 확인]")

    for field in text_fields:
        count = sum(
            bool(re.search(r" {2,}", post.get(field) or ""))
            for post in posts
        )
        print(f"{field}: {count}건")

    # 문자 종류 및 등장 빈도 확인
    print("\n[문자 구성 확인]")

    char_counts = Counter()

    for post in posts:
        for field in text_fields:
            for char in post.get(field) or "":
                if not char.isalnum():
                    char_counts[char] += 1

    for char, count in char_counts.most_common():
        print(
            repr(char),
            unicodedata.name(char, "이름 없음"),
            count
        )

    print("=" * 60)