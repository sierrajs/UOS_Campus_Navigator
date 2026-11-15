"""Shared HTTP validation, safe output, and CLI options (stdlib only)."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from time import perf_counter
from typing import Any, Callable

from uos_api import UosApiError, _post_json, load_api_key


DEFAULT_ENV = Path(__file__).resolve().parents[1] / ".env"


def positive_timeout(value: str) -> float:
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("timeout은 0보다 큰 유한수여야 합니다.")
    return number


def nonnegative_int(value: str) -> int:
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("0 이상의 정수를 입력하세요.")
    return number


def parser_for(description: str, *, semester: bool = False, subject: bool = False):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV)
    parser.add_argument("--timeout", type=positive_timeout, default=60)
    parser.add_argument("--sample", type=nonnegative_int, default=3,
                        help="출력할 응답 샘플 수 (기본 3)")
    parser.add_argument("--output", type=Path, help="키를 제외한 결과 JSON 저장 경로")
    if semester:
        parser.add_argument("--year", default="2026")
        parser.add_argument("--term", default="20", help="1학기 10 / 2학기 20")
    if subject:
        parser.add_argument("--subject", default="창의공학기초설계")
    return parser


def redact(value: Any, secret: str) -> Any:
    """Defense in depth: redact the key even if a server echoes it."""
    if isinstance(value, str):
        return value.replace(secret, "[REDACTED]") if secret else value
    if isinstance(value, dict):
        return {
            str(redact(str(key), secret)): (
                "[REDACTED]" if str(key).casefold() == "apikey" else redact(item, secret)
            )
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact(item, secret) for item in value]
    return value


class ApiSession:
    def __init__(self, api_key: str, timeout: float = 60):
        self.api_key = api_key
        self.timeout = timeout
        self.calls: list[dict[str, Any]] = []

    def call(self, url: str, params: dict[str, str], array_key: str,
             fields: tuple[str, ...], sample: int = 3) -> list[dict[str, Any]]:
        started = perf_counter()
        data = _post_json(url, {**params, "apiKey": self.api_key}, self.timeout)
        # A JSON error response must not be mistaken for an empty successful list.
        if not isinstance(data, dict) or not isinstance(data.get(array_key), list):
            raise UosApiError(f"응답 형식 오류: {array_key} 배열을 확인할 수 없습니다.")
        rows = data[array_key]
        if any(not isinstance(row, dict) for row in rows):
            raise UosApiError(f"응답 형식 오류: {array_key} 항목이 객체가 아닙니다.")
        if rows and any(any(field not in row for field in fields) for row in rows):
            raise UosApiError("응답 형식 오류: 예상한 대문자 필드를 확인할 수 없습니다.")
        self.calls.append({
            "url": url,
            "method": "POST",
            "content_type": "application/x-www-form-urlencoded; charset=utf-8",
            "request": {**params, "apiKey": "[REDACTED]"},
            "response_array": array_key,
            "response_fields": sorted({key for row in rows for key in row}),
            "row_count": len(rows),
            "elapsed_ms": round((perf_counter() - started) * 1000, 1),
            "sample": [{field: row.get(field) for field in fields} for row in rows[:sample]],
        })
        return rows


def run_cli(parser: argparse.ArgumentParser,
            action: Callable[[ApiSession, argparse.Namespace], dict[str, Any]],
            argv: list[str] | None = None) -> int:
    args = parser.parse_args(argv)
    if hasattr(args, "subject") and not args.subject.strip():
        parser.error("교과목명을 입력하세요.")
    secret = ""
    try:
        secret = load_api_key(args.env_file)
        if args.output and args.output.resolve() == args.env_file.resolve():
            raise UosApiError("키 파일을 결과 파일로 덮어쓸 수 없습니다.")
        session = ApiSession(secret, args.timeout)
        result = action(session, args)
        result["calls"] = session.calls
        serialized = json.dumps(redact(result, secret), ensure_ascii=False, indent=2)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(serialized + "\n", encoding="utf-8")
        print(serialized)
        return 0 if result.get("ok") else 1
    except UosApiError as exc:
        message = str(redact(str(exc), secret))
    except (TimeoutError, OSError):
        message = "네트워크 시간 초과 또는 로컬 파일 읽기/쓰기 오류입니다."
    except Exception:
        # Never dump request objects, raw server errors, or tracebacks containing keys.
        message = "예상하지 못한 오류입니다. 설정과 API 응답 형식을 확인하세요."
    print(json.dumps({"ok": False, "error": message}, ensure_ascii=False), file=sys.stderr)
    return 1
