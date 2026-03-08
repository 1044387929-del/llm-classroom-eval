"""
测试 API 的脚本
用法：
  python test_api.py [音频路径]           # 测试 /embedding
  python test_api.py --transcribe ...     # 测试 /transcribe
"""
import argparse
import json
import sys
from pathlib import Path

try:
    import requests
except ImportError:
    print("请安装 requests: pip install requests", file=sys.stderr)
    sys.exit(1)

BASE = Path(__file__).resolve().parent
DEFAULT_AUDIO = BASE / "data" / "embedding_audios" / "peppa.wav"
DEFAULT_URL = "http://127.0.0.1:8000"


def test_health(base_url: str) -> bool:
    r = requests.get(f"{base_url}/health", timeout=5)
    r.raise_for_status()
    print("GET /health:", r.json())
    return True


def test_embedding(
    audio_path: Path,
    student_id: str = "2021001234",
    name: str = "佩奇",
    base_url: str = DEFAULT_URL,
) -> None:
    if not audio_path.exists():
        print(f"错误：音频文件不存在 {audio_path}", file=sys.stderr)
        sys.exit(1)

    with open(audio_path, "rb") as f:
        files = {"audio": (audio_path.name, f, "audio/wav")}
        data = {"student_id": student_id, "name": name}
        r = requests.post(
            f"{base_url}/embedding",
            data=data,
            files=files,
            timeout=60,
        )

    if r.status_code != 200:
        print(f"POST /embedding 失败: {r.status_code}", file=sys.stderr)
        print(r.text, file=sys.stderr)
        sys.exit(1)

    out = r.json()
    print("POST /embedding 返回完整 JSON：")
    print(json.dumps(out, ensure_ascii=False, indent=2))


def test_transcribe(
    audio_path: Path,
    speakers_path: Path | None = None,
    base_url: str = DEFAULT_URL,
) -> None:
    """测试 POST /transcribe：需先调用 /embedding 拿到向量，或使用 speakers.json 格式。"""
    if not audio_path.exists():
        print(f"错误：音频文件不存在 {audio_path}", file=sys.stderr)
        sys.exit(1)

    # 从 embedding 接口获取 peppa、aside 的向量，或使用预定义
    speakers_list: list[dict] = []
    if speakers_path and speakers_path.exists():
        with open(speakers_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        # cfg 格式 {"name": "path"}，需要先提取 embedding
        base = speakers_path.parent
        for name, path in cfg.items():
            p = base / path if not Path(path).is_absolute() else Path(path)
            if p.exists():
                with open(p, "rb") as fp:
                    r = requests.post(
                        f"{base_url}/embedding",
                        data={"student_id": name, "name": name},
                        files={"audio": (p.name, fp, "audio/wav")},
                        timeout=60,
                    )
                if r.status_code == 200:
                    speakers_list.append(r.json())
    else:
        # 用 peppa 和 aside 的路径直接获取
        peppa = BASE / "data" / "embedding_audios" / "peppa.wav"
        aside = BASE / "data" / "embedding_audios" / "aside.wav"
        for name, p in [("peppa", peppa), ("aside", aside)]:
            if p.exists():
                with open(p, "rb") as fp:
                    r = requests.post(
                        f"{base_url}/embedding",
                        data={"student_id": name, "name": name},
                        files={"audio": (p.name, fp, "audio/wav")},
                        timeout=60,
                    )
                if r.status_code == 200:
                    speakers_list.append(r.json())

    if not speakers_list:
        print("无法获取声纹，请先确保 /embedding 可用且有 data/embedding_audios 下样本", file=sys.stderr)
        sys.exit(1)

    data = {"speakers": json.dumps(speakers_list, ensure_ascii=False), "language": "zh"}
    with open(audio_path, "rb") as f:
        files = {"audio": (audio_path.name, f, "audio/wav")}
        r = requests.post(f"{base_url}/transcribe", data=data, files=files, timeout=300)

    if r.status_code != 200:
        print(f"POST /transcribe 失败: {r.status_code}", file=sys.stderr)
        print(r.text, file=sys.stderr)
        sys.exit(1)

    out = r.json()
    print("POST /transcribe 返回：")
    print(json.dumps(out, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="测试 Embedding API")
    parser.add_argument("audio", type=Path, nargs="?", default=DEFAULT_AUDIO)
    parser.add_argument("--url", default=DEFAULT_URL, help="API 基地址")
    parser.add_argument("--student-id", default="2021001234")
    parser.add_argument("--name", default="测试用户")
    parser.add_argument("--health-only", action="store_true", help="仅测试 health")
    parser.add_argument("--transcribe", action="store_true", help="测试 /transcribe 而非 /embedding")
    parser.add_argument("--speakers-json", type=Path, default=None, help="声纹 JSON（name->path），用于先取 embedding")
    args = parser.parse_args()

    print(f"API: {args.url}\n")
    try:
        test_health(args.url)
    except requests.RequestException as e:
        print(f"连接失败，请确保服务已启动: {e}", file=sys.stderr)
        sys.exit(1)

    if args.health_only:
        return

    if args.transcribe:
        print()
        test_transcribe(args.audio, speakers_path=args.speakers_json, base_url=args.url)
    else:
        print()
        test_embedding(
            args.audio,
            student_id=args.student_id,
            name=args.name,
            base_url=args.url,
        )


if __name__ == "__main__":
    main()
