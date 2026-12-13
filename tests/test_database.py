import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from database import save_post, save_posts
from database import generate_hash


# 테스트용 게시글 데이터 생성
def make_post():
    return {
        "post_id": "1",
        "title": "입주자 모집공고",
        "published_date": "2026-12-13",
        "author": "주거복지처",
        "category": "일반임대",
        "url": "https://example.com/1",
        "content": "모집인원 100명",
        "attachment_count": 2
    }


# 해시값 생성 테스트
def test_generate_hash():
    post = make_post()
    original_hash = generate_hash(post)

    # 동일한 데이터는 동일한 해시값 생성
    assert original_hash == generate_hash(post)

    # 비교 대상 필드 변경 시 해시값 변경
    changes = {
        "title": "수정 모집공고",
        "published_date": "2026-12-14",
        "author": "주거사업처",
        "category": "행복주택",
        "url": "https://example.com/2",
        "content": "모집인원 150명",
        "attachment_count": 3
    }

    for field, value in changes.items():
        changed_post = post.copy()
        changed_post[field] = value

        assert original_hash != generate_hash(changed_post)

    # 게시글 ID는 해시값에 영향을 주지 않음
    changed_post = post.copy()
    changed_post["post_id"] = "2"

    assert original_hash == generate_hash(changed_post)

    print("해시값 생성 테스트 통과")


# 신규 게시글 저장 및 중복 방지 테스트
def test_save_posts():
    post = make_post()

    # 테스트용 임시 폴더 및 DB 경로 생성
    with TemporaryDirectory() as temp_dir:
        db_path = Path(temp_dir) / "test_notices.db"

        # 실제 DB 대신 임시 DB 사용
        with patch("database.DB_PATH", db_path):

            # 최초 저장
            counts = save_posts([post])

            assert counts["new"] == 1
            assert counts["updated"] == 0
            assert counts["unchanged"] == 0
            assert counts["skipped"] == 0

            # 동일 게시글 재저장
            counts = save_posts([post])

            assert counts["new"] == 0
            assert counts["updated"] == 0
            assert counts["unchanged"] == 1
            assert counts["skipped"] == 0

            # 실제 DB 저장 상태 확인
            conn = sqlite3.connect(db_path)

            try:
                rows = conn.execute("""
                    SELECT post_id, title, attachment_count
                    FROM notices
                """).fetchall()

                assert len(rows) == 1
                assert rows[0][0] == 1
                assert rows[0][1] == post["title"]
                assert rows[0][2] == 2

            finally:
                conn.close()

    print("신규 저장 및 중복 방지 테스트 통과")


# 변경 게시글 갱신 테스트
def test_update_post():
    post = make_post()

    with TemporaryDirectory() as temp_dir:
        db_path = Path(temp_dir) / "test_notices.db"

        with patch("database.DB_PATH", db_path):
            # 최초 게시글 저장
            save_posts([post])

            # 카테고리만 변경
            changed_post = post.copy()
            changed_post["category"] = "행복주택"

            counts = save_posts([changed_post])

            assert counts["new"] == 0
            assert counts["updated"] == 1
            assert counts["unchanged"] == 0
            assert counts["skipped"] == 0

            # 본문만 추가 변경
            changed_post["content"] = "모집인원 150명"

            counts = save_posts([changed_post])

            assert counts["updated"] == 1

            # 동일 데이터 재저장
            counts = save_posts([changed_post])

            assert counts["unchanged"] == 1

            # 실제 DB 갱신 결과 확인
            conn = sqlite3.connect(db_path)

            try:
                rows = conn.execute("""
                    SELECT post_id, category, content, content_hash
                    FROM notices
                """).fetchall()

                assert len(rows) == 1
                assert rows[0][0] == 1
                assert rows[0][1] == "행복주택"
                assert rows[0][2] == "모집인원 150명"
                assert rows[0][3] == generate_hash(changed_post)

            finally:
                conn.close()

    print("변경 게시글 갱신 테스트 통과")


# 결측값 덮어쓰기 방지 테스트
def test_missing_value():
    post = make_post()

    with TemporaryDirectory() as temp_dir:
        db_path = Path(temp_dir) / "test_notices.db"

        with patch("database.DB_PATH", db_path):
            # 최초 게시글 저장
            save_posts([post])

            # 결측값 허용 필드별 갱신 보류 확인
            for field in ["published_date", "author", "category", "content"]:
                changed_post = post.copy()
                changed_post[field] = None

                counts = save_posts([changed_post])

                assert counts["new"] == 0
                assert counts["updated"] == 0
                assert counts["unchanged"] == 0
                assert counts["skipped"] == 1

            # 실제 DB 데이터가 유지되었는지 확인
            conn = sqlite3.connect(db_path)

            try:
                conn.row_factory = sqlite3.Row

                row = conn.execute("""
                    SELECT * FROM notices
                    WHERE post_id = 1
                """).fetchone()

                for field in ["published_date", "author", "category", "content"]:
                    assert row[field] == post[field]

                assert row["content_hash"] == generate_hash(post)

            finally:
                conn.close()

    print("결측값 덮어쓰기 방지 테스트 통과")


# 데이터베이스 저장 실패 및 롤백 테스트
def test_rollback():
    post = make_post()

    with TemporaryDirectory() as temp_dir:
        db_path = Path(temp_dir) / "test_notices.db"

        with patch("database.DB_PATH", db_path):
            # 기존 게시글 저장
            save_posts([post])

            # 기존 게시글 변경
            changed_post = post.copy()
            changed_post["content"] = "모집인원 150명"

            # 신규 게시글 생성
            new_post = post.copy()
            new_post["post_id"] = "2"

            # DB 오류 발생 대상 게시글 생성
            error_post = post.copy()
            error_post["post_id"] = "3"

            # 특정 게시글 저장 시 DB 오류 발생
            def mock_save_post(conn, post):
                if post["post_id"] == "3":
                    raise sqlite3.OperationalError("테스트용 DB 저장 오류")

                return save_post(conn, post)

            # 저장 오류 발생 및 롤백 확인
            with patch("database.save_post", side_effect=mock_save_post):
                try:
                    save_posts([changed_post, new_post, error_post])
                except sqlite3.OperationalError:
                    pass
                else:
                    raise AssertionError("DB 저장 오류가 발생하지 않음")

            # 기존 DB 상태 유지 여부 확인
            conn = sqlite3.connect(db_path)

            try:
                rows = conn.execute("""
                    SELECT post_id, content, content_hash
                    FROM notices
                """).fetchall()

                assert len(rows) == 1
                assert rows[0][0] == 1
                assert rows[0][1] == post["content"]
                assert rows[0][2] == generate_hash(post)

            finally:
                conn.close()

    print("DB 저장 실패 및 롤백 테스트 통과")


# 비정상 데이터 저장 제외 테스트
def test_invalid_post():
    post = make_post()

    # 비정상 게시글 생성
    invalid_posts = [
        {**post, "post_id": "abc"},
        {**post, "post_id": "0"},
        {**post, "post_id": str(2**63)},
        {**post, "title": None},
        {**post, "url": ""},
        {**post, "attachment_count": -1},
        {**post, "attachment_count": "2"},
        {**post, "author": 123}
    ]

    # 필수 키 누락 게시글 추가
    missing_post = post.copy()
    del missing_post["content"]
    invalid_posts.append(missing_post)

    with TemporaryDirectory() as temp_dir:
        db_path = Path(temp_dir) / "test_notices.db"

        with patch("database.DB_PATH", db_path):
            # 비정상 게시글과 정상 게시글 함께 저장
            counts = save_posts(invalid_posts + [post])

            assert counts["new"] == 1
            assert counts["updated"] == 0
            assert counts["unchanged"] == 0
            assert counts["skipped"] == 0
            assert counts["invalid"] == len(invalid_posts)

            # 정상 게시글만 저장되었는지 확인
            conn = sqlite3.connect(db_path)

            try:
                rows = conn.execute("""
                    SELECT post_id, content_hash
                    FROM notices
                """).fetchall()

                assert len(rows) == 1
                assert rows[0][0] == 1
                assert rows[0][1] == generate_hash(post)

            finally:
                conn.close()

    print("비정상 데이터 저장 제외 테스트 통과")


if __name__ == "__main__":
    test_generate_hash()
    test_save_posts()
    test_update_post()
    test_missing_value()
    test_rollback()
    test_invalid_post()