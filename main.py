from crawler import LIST_URL, fetch_html, parse_list

def main():
    # 목록 페이지 HTML 수집
    html = fetch_html(LIST_URL)

    # 목록 페이지 데이터 수집
    posts = parse_list(html)

    # 수집 건수 출력
    print(f"전체 수집 건수: {len(posts)}건")

    # 수집 데이터 출력
    for post in posts:
        print("-" * 60)

        for key, value in post.items():
            print(f"{key}: {value}")


# main 함수 호출
if __name__ == "__main__":
    main()
