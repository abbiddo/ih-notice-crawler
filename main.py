from crawler import crawl_pages
from cleaner import clean_posts
from inspect_data import inspect_posts

# 수집 페이지 수
N_PAGES = 1

def main():
    # N페이지 데이터 수집
    posts, failed_count, failed_pages_count = crawl_pages(N_PAGES)

    # 수집 데이터 품질 검사
    inspect_posts(posts)

    # 수집 데이터 정제
    cleaned_posts = clean_posts(posts)

    # 최종 수집 결과 출력
    print("=" * 60)
    print(f"게시글 수집 성공: {len(posts)}건") 
    print(f"게시글 수집 실패: {failed_count}건")
    print(f"목록 페이지 수집 실패: {failed_pages_count}개")

    unique_count = len(set(post["post_id"] for post in posts))
    print(f"중복 게시글: {len(posts) - unique_count}건")

# 직접 실행 시 main 함수 호출
if __name__ == "__main__":
    main()
