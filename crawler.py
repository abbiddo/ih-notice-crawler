import re
import time
import logging
from urllib.parse import urljoin, urlparse, parse_qs

import requests
from bs4 import BeautifulSoup

# 모듈별 로거 생성
logger = logging.getLogger(__name__)

# 수집 대상 게시판 URL
LIST_URL = "https://www.ih.co.kr/main/sale_lease/notice.jsp"
# 페이지 번호에 따른 목록 URL
PAGE_URL = (
    "https://www.ih.co.kr/main/bbs/bbsMsgList.do"
    "?cate1=general&bcd=notice&pgdiv=general&pgno={page}"
)

# 서버 부하 방지를 위한 요청 간격(초)
REQUEST_DELAY = 1
# 전체 수집을 중단할 HTTP 상태 코드
STOP_STATUS_CODES = (401, 403, 429)


# 웹 페이지 HTML 수집
def fetch_html(url):
    # 서버 부하 방지를 위한 요청 간격 설정
    time.sleep(REQUEST_DELAY)

    # 웹 페이지 요청
    try:
        response = requests.get(url, timeout=10)
    except requests.RequestException:
        logger.debug(f"요청 실패 URL: {url}")
        raise

    # 요청 URL 및 응답 상태 기록
    logger.debug(f"HTTP {response.status_code} | {url}")


    # 최종 응답 URL이 변경된 경우 출력
    if response.url != url:
        logger.debug(f"응답 URL: {response.url}")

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
            logger.error("상세 링크 누락")
            continue

        # (예외) 제목이 누락된 게시글 제외
        if not link.get_text(strip=True):
            logger.error("게시글 제목 누락")
            continue

        # 상세 URL 변환 및 구성 요소 분리
        try:
            # 상대 URL을 절대 URL로 변환
            detail_url = urljoin(LIST_URL, link["href"].strip())

            # 상세 URL 구성 요소 분리
            parsed_url = urlparse(detail_url)

        except ValueError as error:
            logger.error(f"상세 URL 파싱 실패: {error}")
            continue

        # (예외) 수집 대상이 아닌 상세 URL 제외
        if (
            parsed_url.scheme != "https"
            or parsed_url.netloc != "www.ih.co.kr"
            or parsed_url.path != "/main/bbs/bbsMsgDetail.do"
        ):
            logger.error(f"잘못된 상세 URL: {detail_url}")
            continue

        # 상세 URL에서 게시글 고유 ID 추출
        post_id = parse_qs(parsed_url.query).get("msg_seq", [None])[0]

        # (예외) 고유 ID가 누락된 게시글 제외
        if not post_id:
            logger.error(f"게시글 ID 누락: {detail_url}")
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

    # 목록 파싱 실패 건수
    failed_count = len(rows) - len(posts)

    return posts, failed_count


# 상세 페이지에서 게시글 본문 추출
def parse_detail(html):
    # HTML 파싱
    soup = BeautifulSoup(html, "html.parser")

    # 게시글 본문 영역 선택
    content = soup.select_one("div.board_view > div.con > div.detail")

    # (예외) 본문 영역이 존재하지 않는 경우
    if content is None:
        raise ValueError("게시글 본문 영역을 찾을 수 없습니다.")

    # HTML 소스 내 공백 및 줄바꿈 정리
    for node in list(content.strings):
        node.replace_with(re.sub(r"[ \t\r\n\f]+", " ", str(node)))

    # 줄바꿈 태그 처리
    for br in content.find_all("br"):
        br.insert_before("\n")
        br.unwrap()

    # 문단 및 항목 구분
    for tag in content.find_all(["p", "div", "li"]):
        tag.insert_before("\n")
        tag.append("\n")

    # 본문 텍스트 추출
    text = content.get_text()
    text = re.sub(r" {2,}", " ", text)

    # 빈 줄 및 각 줄의 앞뒤 공백 제거
    text = "\n".join(
        line.strip() for line in text.splitlines() if line.strip()
    )

    # 첨부파일 개수 추출
    attachment_count = len(
        soup.select("div.board_view > div.add_file ul > li")
    )

    # 본문 텍스트가 비어 있는 경우 누락값 처리
    if not text:
        logger.warning("게시글 본문 텍스트 누락")
        return None, attachment_count

    return text, attachment_count


# 게시글별 상세 페이지 반복 수집
def fetch_details(posts):
    # 상세 페이지 수집 및 파싱을 완료한 게시글 리스트
    completed_posts = []
    failed_count = 0
    stopped = False
    
    for post in posts:
        try:
            # 상세 페이지 HTML 수집
            detail_html = fetch_html(post["url"])

            # 상세 페이지 본문 추출
            post["content"], post["attachment_count"] = parse_detail(detail_html)

            # 수집이 완료된 게시글 저장
            completed_posts.append(post)

        except requests.HTTPError as error:
            failed_count += 1
            logger.error(f"HTTP 오류: {post['post_id']} - {error}")

            # 접근 제한 또는 과도한 요청 발생 시 수집 중단
            if error.response is not None:
                if error.response.status_code in STOP_STATUS_CODES:
                    logger.error("서버 접근 제한으로 수집을 중단합니다.")
                    stopped = True
                    break

        except (requests.RequestException, ValueError) as error:
            failed_count += 1
            logger.error(f"수집 실패: {post['post_id']} - {error}")
            continue

    return completed_posts, failed_count, stopped


# 목록 페이지에서 최대 페이지 수 추출
def parse_max_pages(html):
    soup = BeautifulSoup(html, "html.parser")

    # 마지막 페이지 이동 링크 선택
    last_link = soup.select_one("p.paging.dp_pc a.btn_last[href]")

    # 마지막 페이지 링크가 없는 경우
    if last_link is None:
        return None

    try:
        # 마지막 페이지 번호 추출
        parsed_url = urlparse(last_link["href"])
        max_pages = int(parse_qs(parsed_url.query).get("pgno", ["0"])[0])

        return max_pages if max_pages >= 1 else None

    except ValueError:
        return None


# 한 페이지의 목록 및 상세 본문 수집
def crawl_page(page):
    # 페이지 번호에 따른 URL 생성
    url = PAGE_URL.format(page=page)

    # 목록 페이지 HTML 수집
    html = fetch_html(url)

    # 목록 페이지 데이터 수집
    posts, list_failed_count = parse_list(html)

    # 상세 페이지 데이터 수집
    completed_posts, detail_failed_count, stopped = fetch_details(posts)

    # 전체 게시글 수집 실패 건수
    failed_count = list_failed_count + detail_failed_count

    # 전체 게시글 건수 및 미시도 건수
    total_count = len(posts) + list_failed_count
    unattempted_count = len(posts) - len(completed_posts) - detail_failed_count

    # 페이지별 수집 결과 기록
    logger.info(
        f"{page}페이지 수집 결과 | "
        f"전체: {total_count}건 | "
        f"성공: {len(completed_posts)}건 | "
        f"실패: {failed_count}건 | "
        f"미시도: {unattempted_count}건"
    )

    logger.info(
        f"{page}페이지 실패 내역 | "
        f"목록 파싱: {list_failed_count}건 | "
        f"상세 수집: {detail_failed_count}건"
    )

    return completed_posts, failed_count, stopped


# N페이지의 게시글 반복 수집
def crawl_pages(n_pages):
    # 수집 페이지 수 유효성 검사
    if not isinstance(n_pages, int) or n_pages < 1:
        raise ValueError("수집 페이지 수는 1 이상의 정수여야 합니다.")

    all_posts = []
    total_failed_count = 0
    failed_page_count = 0

    # 최대 페이지 수 확인
    try:
        html = fetch_html(PAGE_URL.format(page=1))
        max_pages = parse_max_pages(html)

        if max_pages is not None:
            n_pages = min(n_pages, max_pages)
            logger.info(
                f"최대 페이지 수: {max_pages} | "
                f"수집 예정 페이지 수: {n_pages}"
            )
        else:
            logger.warning("최대 페이지 수 확인 불가: 설정된 범위로 수집합니다.")

    except requests.RequestException as error:
        if error.response is not None:
            if error.response.status_code in STOP_STATUS_CODES:
                logger.error("서버 접근 제한으로 수집을 중단합니다.")
                return [], 0, 1

        logger.warning(f"최대 페이지 수 확인 실패: {error}")

    for page in range(1, n_pages + 1):
        logger.info(f"[{page}/{n_pages}] 페이지 수집 중")

        try:
            # 한 페이지 전체 수집
            posts, failed_count, stopped = crawl_page(page)

            # 전체 수집 데이터 통합
            all_posts.extend(posts)
            total_failed_count += failed_count

            # 서버 접근 제한 발생 시 전체 수집 중단
            if stopped:
                break

        except requests.HTTPError as error:
            failed_page_count += 1
            logger.error(f"페이지 {page} HTTP 오류: {error}")

            if error.response is not None:
                if error.response.status_code in STOP_STATUS_CODES:
                    logger.error("서버 접근 제한으로 전체 수집을 중단합니다.")
                    break

        except (requests.RequestException, ValueError) as error:
            failed_page_count += 1
            logger.error(f"페이지 {page} 수집 실패: {error}")
            continue

    return all_posts, total_failed_count, failed_page_count