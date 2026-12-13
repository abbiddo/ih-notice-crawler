import hashlib
import json
import logging
import sqlite3
from pathlib import Path

# 모듈별 로거 생성
logger = logging.getLogger(__name__)

# 데이터베이스 저장 경로
DB_PATH = Path(__file__).resolve().parent / "data" / "notices.db"


# 데이터베이스 및 테이블 초기화
def init_db():
    # 데이터 저장 폴더 생성
    DB_PATH.parent.mkdir(exist_ok=True)

    # 데이터베이스 연결
    conn = sqlite3.connect(DB_PATH)

    try:
        # 게시글 테이블 생성
        conn.execute("""
            CREATE TABLE IF NOT EXISTS notices (
                post_id INTEGER PRIMARY KEY NOT NULL,
                title TEXT NOT NULL,
                published_date TEXT,
                author TEXT,
                category TEXT,
                url TEXT NOT NULL,
                content TEXT,
                attachment_count INTEGER NOT NULL,
                content_hash TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now', '+9 hours')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now', '+9 hours'))
            )
        """)

        # 변경 사항 저장
        conn.commit()

    finally:
        # 데이터베이스 연결 종료
        conn.close()

    logger.info(f"데이터베이스 초기화 완료 | {DB_PATH.name}")


# 게시글 변경 여부 판별을 위한 해시값 생성
def generate_hash(post):
    # 변경 여부를 비교할 필드
    hash_data = {
        "title": post["title"],
        "published_date": post["published_date"],
        "author": post["author"],
        "category": post["category"],
        "url": post["url"],
        "content": post["content"],
        "attachment_count": post["attachment_count"]
    }

    # 딕셔너리를 JSON 문자열로 변환
    text = json.dumps(
        hash_data,
        ensure_ascii=False,
        sort_keys=True
    )

    # SHA-256 해시값 생성
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# DB 저장 전 데이터 유효성 검사
def validate_post(post):
    # 게시글 ID 정수 변환 및 범위 검사
    post_id = int(post["post_id"])

    if str(post_id) != post["post_id"] or not 1 <= post_id <= 2**63 - 1:
        raise ValueError("잘못된 게시글 ID")

    # 필수 문자열 필드 검사
    for field in ["title", "url"]:
        if not isinstance(post[field], str) or not post[field].strip():
            raise ValueError(f"필수 데이터 오류: {field}")

    # 결측값 허용 필드의 자료형 검사
    for field in ["published_date", "author", "category", "content"]:
        if post[field] is not None and not isinstance(post[field], str):
            raise ValueError(f"자료형 오류: {field}")

    # 첨부파일 개수 검사
    count = post["attachment_count"]

    if type(count) is not int or not 0 <= count <= 2**63 - 1:
        raise ValueError("잘못된 첨부파일 개수")

    return post_id
    

# 개별 게시글 저장 및 갱신
def save_post(conn, post):
    # 데이터 유효성 검사
    try:
        post_id = validate_post(post)

    except (ValueError, TypeError, KeyError, OverflowError) as error:
        logger.error(
            f"저장 제외 | ID: {post.get('post_id')} | {error}"
        )
        return "invalid"

    # 해시값 생성
    content_hash = generate_hash(post)

    # SQL 실행에 사용할 데이터 구성
    params = {
        **post,
        "post_id": int(post["post_id"]),
        "content_hash": content_hash
    }

    # 기존 게시글 조회
    existing = conn.execute("""
        SELECT
            content_hash,
            published_date IS NOT NULL AS has_published_date,
            author IS NOT NULL AS has_author,
            category IS NOT NULL AS has_category,
            content IS NOT NULL AS has_content
        FROM notices
        WHERE post_id = ?
    """, (params["post_id"],)).fetchone()

    # 신규 게시글 저장
    if existing is None:
        conn.execute("""
            INSERT INTO notices (
                post_id, title, published_date,
                author, category, url, content,
                attachment_count, content_hash
            )
            VALUES (
                :post_id, :title, :published_date,
                :author, :category, :url, :content,
                :attachment_count, :content_hash
            )
        """, params)

        return "new"

    # 변경 사항이 없는 게시글
    if existing["content_hash"] == content_hash:
        return "unchanged"

    # 기존 정상 데이터의 결측값 덮어쓰기 방지
    for field in ["published_date", "author", "category", "content"]:
        if post[field] is None and existing[f"has_{field}"]:
            logger.warning(
                f"갱신 보류 | ID: {post['post_id']} | "
                f"결측 필드: {field}"
            )
            return "skipped"

    # 변경된 게시글 갱신
    conn.execute("""
        UPDATE notices
        SET title = :title,
            published_date = :published_date,
            author = :author,
            category = :category,
            url = :url,
            content = :content,
            attachment_count = :attachment_count,
            content_hash = :content_hash,
            updated_at = datetime('now', '+9 hours')
        WHERE post_id = :post_id
    """, params)

    return "updated"


# 전체 게시글 저장 및 결과 집계
def save_posts(posts):
    # 저장 결과 집계
    counts = {
        "new": 0,
        "updated": 0,
        "unchanged": 0,
        "skipped": 0,
        "invalid": 0
    }

    conn = None

    try:
        # 데이터베이스 초기화
        init_db()

        # 데이터베이스 연결
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row

        # 게시글별 저장 및 갱신
        for post in posts:
            result = save_post(conn, post)
            counts[result] += 1

        # 변경 사항 확정
        conn.commit()

    except Exception as error:
        logger.exception(f"데이터베이스 처리 실패: {error}")

        # 확정되지 않은 변경 사항 취소
        if conn is not None:
            try:
                conn.rollback()
            except sqlite3.Error as rollback_error:
                logger.error(f"롤백 실패: {rollback_error}")

        raise

    finally:
        # 데이터베이스 연결 종료
        if conn is not None:
            conn.close()

    # 데이터베이스 저장 결과 기록
    logger.info(
        f"DB 저장 결과 | "
        f"신규: {counts['new']}건 | "
        f"변경: {counts['updated']}건 | "
        f"변경 없음: {counts['unchanged']}건 | "
        f"갱신 보류: {counts['skipped']}건 | "
        f"데이터 오류: {counts['invalid']}건"
    )

    return counts