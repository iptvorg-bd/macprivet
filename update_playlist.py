import os
import re
from urllib.parse import unquote

# নিরাপত্তার জন্য GitHub Secrets থেকে MAC_ADDRESS নেওয়া ভালো; না পেলে ডিফল্ট ব্যবহার করবে
MAC_ADDRESS = os.environ.get("MAC_ADDRESS", "00:1A:79:1D:12:35")
BASE_URL = f"http://main.light-ott.net/play/live.php?mac={MAC_ADDRESS}&stream={{}}&extension=m3u8"

# ==================== সহজে ফোল্ডার বদলানোর জায়গা ====================
BASE_DIR = "ME"
SUBFOLDER = "macfilter"  # অন্য ফোল্ডারে রাখতে চাইলে শুধু এই নামটি বদলান
GITHUB_USER = "iptvorg-bd"
GITHUB_REPO = "macprivet"
GITHUB_BRANCH = "main"
# =====================================================================

TARGET_DIR = os.path.join(BASE_DIR, SUBFOLDER) if SUBFOLDER else BASE_DIR
URL_PATH = TARGET_DIR.replace("\\", "/").strip("/")
GITHUB_RAW_BASE = (
    f"https://raw.githubusercontent.com/{GITHUB_USER}/{GITHUB_REPO}/refs/heads/{GITHUB_BRANCH}/{URL_PATH}/"
)


def fully_unquote(text: str, max_depth: int = 3) -> str:
    """একাধিকবার এনকোড করা URL পুরোপুরি ডিকোড করে।"""
    prev = text
    for _ in range(max_depth):
        curr = unquote(prev)
        if curr == prev:
            break
        prev = curr
    return prev


def extract_stream_id(url: str) -> str | None:
    """টোকেনযুক্ত, এনকোডেড বা পাথ-ভিত্তিক লিংক থেকে আসল stream ID বের করে।"""
    decoded = fully_unquote(url)

    # ১. ডিকোড করা লিংকের প্যারামিটার থেকে stream=<digits> বা id=<digits> খোঁজা
    all_ids = re.findall(r"[?&](?:stream|id)=(\d+)", decoded, flags=re.IGNORECASE)
    if all_ids:
        return all_ids[-1]

    # ২. ডিকোড না করেই সরাসরি খোঁজা
    raw_ids = re.findall(r"[?&](?:stream|id)=(\d+)", url, flags=re.IGNORECASE)
    if raw_ids:
        return raw_ids[-1]

    # ৩. যদি লিংকের পাথে সরাসরি চ্যানেল ID থাকে (যেমন: .../1025537.ts বা .../1025537)
    path_match = re.search(r"/(\d{4,})(?:\.(?:ts|m3u8))?(?:[?#]|$)", decoded, flags=re.IGNORECASE)
    if path_match:
        return path_match.group(1)

    return None


def process_playlist(input_m3u_path: str, target_dir: str = TARGET_DIR, raw_base: str = GITHUB_RAW_BASE):
    os.makedirs(target_dir, exist_ok=True)

    if not os.path.exists(input_m3u_path):
        print(f"Error: {input_m3u_path} file not found!")
        return

    with open(input_m3u_path, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()

    updated_lines = []
    created_files = 0
    skipped_links = 0

    for line in lines:
        stripped = line.strip()

        # কেবল http বা https দিয়ে শুরু হওয়া URL লাইনগুলো প্রসেস করবে
        if stripped.startswith(("http://", "https://")):
            stream_id = extract_stream_id(stripped)
            if not stream_id:
                skipped_links += 1
                print(f"[SKIP] Stream ID পাওয়া যায়নি: {stripped}")
                updated_lines.append(line)
                continue

            safe_filename = f"{stream_id}.m3u8"
            file_path = os.path.join(target_dir, safe_filename)

            new_stream_url = BASE_URL.format(stream_id)
            file_content = (
                "#EXTM3U\n"
                "#EXT-X-VERSION:3\n"
                "#EXT-X-STREAM-INF:PROGRAM-ID=1,BANDWIDTH=5550000\n"
                f"{new_stream_url}\n"
            )

            with open(file_path, "w", encoding="utf-8") as out_f:
                out_f.write(file_content)

            created_files += 1
            raw_link = f"{raw_base}{safe_filename}"
            updated_lines.append(f"{raw_link}\n")
        else:
            updated_lines.append(line)

    with open(input_m3u_path, "w", encoding="utf-8") as f:
        f.writelines(updated_lines)

    print(
        f"সম্পন্ন: {created_files} টি চ্যানেল '{target_dir}/' ফোল্ডারে সেভ হয়েছে"
        + (f" ({skipped_links} টি লিংক স্কিপ করা হয়েছে)" if skipped_links else "")
        + "।"
    )


if __name__ == "__main__":
    process_playlist("playlist.m3u")
