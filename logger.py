import logging
from datetime import datetime
from pathlib import Path


# 공통 로그 설정
def setup_logging():
    # 로그 저장 폴더 생성
    log_dir = Path(__file__).resolve().parent / "logs"
    log_dir.mkdir(exist_ok=True)

    # 실행 시각을 기준으로 로그 파일명 생성
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = log_dir / f"crawl_{timestamp}.log"

    # 터미널 출력 설정
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)

    # 로그 파일 저장 설정
    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)

    # 공통 로그 설정
    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[console_handler, file_handler]
    )

    # 외부 HTTP 라이브러리의 불필요한 상세 로그 제한
    logging.getLogger("urllib3").setLevel(logging.WARNING)


# 최종 수집 결과 기록
def log_summary(posts, failed_count, failed_pages_count):
    logger = logging.getLogger(__name__)

    logger.info(
        f"최종 수집 결과 | "
        f"성공: {len(posts)}건 | "
        f"실패: {failed_count}건 | "
        f"목록 페이지 실패: {failed_pages_count}개"
    )