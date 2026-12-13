import logging

from crawler import crawl_pages
from cleaner import clean_posts
from inspect_data import inspect_posts
from logger import setup_logging, log_summary
from database import save_posts

# 모듈별 로거 생성
logger = logging.getLogger(__name__)

# 수집 페이지 수
N_PAGES = 10

def main():
    # 공통 로그 설정
    setup_logging()

    logger.info("게시글 수집 시작")

    # N페이지 데이터 수집
    posts, failed_count, failed_pages_count = crawl_pages(N_PAGES)

    # 수집 데이터 품질 검사
    inspect_posts(posts)

    # 수집 데이터 정제
    cleaned_posts = clean_posts(posts)

    # 데이터베이스 저장
    save_posts(cleaned_posts)

    # 최종 수집 결과 기록
    log_summary(posts, failed_count, failed_pages_count)

# 직접 실행 시 main 함수 호출
if __name__ == "__main__":
    main()
