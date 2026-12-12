import time
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse, parse_qs

# 수집 대상 게시판 URL
LIST_URL = "https://www.ih.co.kr/main/sale_lease/notice.jsp"

def fetch_html(url):
    # 웹 페이지 요청
    response = requests.get(url, timeout=10)

    # 서버 응답 상태, 최종 URL 확인
    print("HTTP 상태 코드: ", response.status_code)
    print("응답 URL: ", response.url)

    # HTTP 오류 발생 여부 확인
    response.raise_for_status()

    return response.content

# 목록 페이지에서 게시글 정보 추출
def parse_list(html):
    # HTML 파싱
    soup = BeautifulSoup(html, "html.parser")

    # 게시글 목록 선택
    rows = soup.select("div.board_list > ul.generalList > li")

    # (예외) 게시글 목록이 존재하지 않는 경우
    if not rows:
        raise ValueError("게시글 목록을 찾을 수 없습니다.")

    # 수집한 게시글을 저장할 리스트
    posts = []

    for row in rows:
        # 게시글 제목 및 상세 링크 추출
        link = row.select_one("p.title > a[href]")

        # (예외) 상세 링크가 누락된 게시글 제외
        if link is None or not link["href"].strip():
            print("상세 링크 누락")
            continue

        # (예외) 제목이 누락된 게시글 제외
        if not link.get_text(strip=True):
            print("게시글 제목 누락")
            continue

        # 상대 URL을 절대 URL로 변환
        detail_url = urljoin(LIST_URL, link["href"])

        # 상세 URL에서 게시글 고유 ID 추출
        post_id = parse_qs(urlparse(detail_url).query).get("msg_seq", [None])[0]

        # (예외) 고유 ID가 누락된 게시글 제외
        if not post_id:
            print("게시글 ID 누락:", detail_url)
            continue

        # 작성일, 작성자, 구분값 추출
        date = row.select_one('li[title="작성일"]')
        author = row.select_one('li[title="작성자"]')
        category = row.select_one('li[title="공지사항"]')

        # 게시글 정보를 딕셔너리로 구성
        post = {
            "post_id": post_id,
            "title": link.get_text(strip=True),
            "published_date": date.get_text(strip=True) if date else None,
            "author": author.get_text(strip=True) if author else None,
            "category": category.get_text(strip=True) if category else None,
            "url": detail_url
        }

        posts.append(post)

    return posts

def parse_detail(html):
    # HTML 파싱
    soup = BeautifulSoup(html, "html.parser")

    # 게시글 본문 영역 선택
    content = soup.select_one("div.board_view > div.con > div.detail")

    # (예외) 본문 영역이 존재하지 않는 경우
    if content is None:
        raise ValueError("게시글 본문 영역을 찾을 수 없습니다.")

    # HTML 태그를 제외한 본문 텍스트 추출
    text = content.get_text(separator="\n", strip=True)

    # (예외) 본문 텍스트가 비어 있는 경우
    if not text:
        raise ValueError("게시글 본문이 비어 있습니다.")

    return text

def fetch_details(posts):
    # 상세 본문까지 수집된 게시글을 저장할 리스트
    completed_posts = []
    failed_count = 0

    for index, post in enumerate(posts, start=1):
        # 서버 부하 방지를 위한 요청 간격 설정
        time.sleep(2)

        try:
            # 상세 페이지 HTML 수집
            detail_html = fetch_html(post["url"])

            # 상세 페이지 본문 추출
            post["content"] = parse_detail(detail_html)

            # 수집이 완료된 게시글 저장
            completed_posts.append(post)

        except requests.HTTPError as error:
            failed_count += 1
            print(f"HTTP 오류: {post['post_id']} - {error}")

            # 접근 제한 또는 과도한 요청 발생 시 수집 중단
            if error.response is not None:
                if error.response.status_code in (401, 403, 429):
                    print("서버 접근 제한으로 수집을 중단합니다.")
                    break

        except (requests.RequestException, ValueError) as error:
            failed_count += 1
            print(f"수집 실패: {post['post_id']} - {error}")
            continue

    return completed_posts, failed_count

