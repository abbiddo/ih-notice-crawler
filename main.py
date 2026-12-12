from crawler import LIST_URL, fetch_html, parse_list, fetch_details

def main():
    # 목록 페이지 HTML 수집
    html = fetch_html(LIST_URL)

    # 목록 페이지 데이터 수집
    posts = parse_list(html)

    # 상세 페이지 데이터 수집
    completed_posts, failed_count = fetch_details(posts)

    # 수집 건수 출력
    print(f"전체 수집 건수: {len(posts)}건")

    print(completed_posts)
    print(failed_count)


# main 함수 호출
if __name__ == "__main__":
    main()
