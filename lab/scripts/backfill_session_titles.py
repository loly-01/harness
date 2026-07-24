#!/usr/bin/env python3
"""
scripts/backfill_session_titles.py - 为所有没有标题的旧会话批量生成标题

用法：
  python3 scripts/backfill_session_titles.py          # 预览模式（dry-run）
  python3 scripts/backfill_session_titles.py --apply  # 实际执行
"""

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

import httpx

# 加 lab 到 sys.path
LAB_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB_ROOT))
sys.path.insert(0, str(LAB_ROOT / "web_backend"))

from dotenv import load_dotenv
load_dotenv(LAB_ROOT / ".env")

from mini_harness.utils.config import get_config


CONV_DIR = Path.home() / ".miniharness" / "conversations"


async def generate_title(llm_base_url: str, llm_api_key: str, model: str, first_user_msg: str) -> str:
    """用 LLM 从首条用户消息生成简短中文标题（≤20字）"""
    first_user_msg = first_user_msg[:150]
    try:
        async with httpx.AsyncClient(timeout=15) as client:  # 缩短超时到 15s
            response = await client.post(
                f"{llm_base_url.rstrip('/')}/chat/completions",
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {llm_api_key}",
                },
                json={
                    "model": model,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "你是一个标题生成器。根据用户消息生成一个简短的中文标题（不超过 20 字），"
                                "概括用户意图。只返回标题文本，不要加引号、不要加前缀。"
                            ),
                        },
                        {"role": "user", "content": first_user_msg},
                    ],
                    "max_tokens": 50,
                },
            )
            response.raise_for_status()
            data = response.json()
            title = data["choices"][0]["message"]["content"].strip().strip('"\'')
            # 截断到 20 字
            if len(title) > 20:
                title = title[:20]
            return title or first_user_msg[:15]
    except Exception as e:
        return first_user_msg[:15] + ("..." if len(first_user_msg) > 15 else "")


async def backfill(apply: bool, max_count: int = 30, concurrency: int = 5):
    if not CONV_DIR.exists():
        print(f"❌ conversations 目录不存在: {CONV_DIR}")
        return

    files = sorted(CONV_DIR.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)
    print(f"📁 找到 {len(files)} 个会话文件（按时间倒序）")

    # 筛选没标题的（限制数量，避免一次跑太多拖太久）
    no_title_files = []
    for f in files:
        if len(no_title_files) >= max_count:
            break
        try:
            with open(f, encoding="utf-8") as fp:
                data = json.load(fp)
            if not data.get("title"):
                no_title_files.append((f, data))
        except Exception as e:
            print(f"  ⚠ 跳过 {f.name}: {e}")

    print(f"📋 其中 {len(no_title_files)} 个需要生成标题（限制最多 {max_count} 个）\n")

    if not no_title_files:
        print("✅ 全部会话都已有标题，无需处理")
        return

    # 读 LLM 配置
    cfg = get_config()
    if not cfg.LLM_API_KEY:
        print("❌ .env 中没找到 LLM_API_KEY")
        return

    print(f"🤖 使用模型: {cfg.LLM_MODEL} @ {cfg.LLM_BASE_URL}")
    print(f"⚡ 并行: {concurrency} 个并发 LLM 调用\n")

    # 并行处理
    sem = asyncio.Semaphore(concurrency)

    async def process_one(f, data):
        async with sem:
            session_id = data.get("session_id", f.stem)
            messages = data.get("messages", [])

            # 找首条 user message
            first_user_msg = ""
            for m in messages:
                if m.get("role") == "user":
                    first_user_msg = m.get("content", "")
                    break

            if not first_user_msg:
                return (f, data, None, None, "no user message")

            title = await generate_title(
                cfg.LLM_BASE_URL, cfg.LLM_API_KEY, cfg.LLM_MODEL, first_user_msg
            )
            preview = first_user_msg[:40].replace("\n", " ")
            return (f, data, title, preview, None)

    tasks = [process_one(f, data) for f, data in no_title_files]
    results = await asyncio.gather(*tasks)

    # 处理结果
    success = 0
    skipped = 0
    for f, data, title, preview, error in results:
        session_id = data.get("session_id", f.stem)
        if error:
            print(f"⚠ {session_id}: {error}")
            skipped += 1
            continue

        print(f"🔄 {session_id}")
        print(f"   首条消息: {preview}{'...' if len(data['messages'][0].get('content','')) > 40 else ''}")
        print(f"   → 生成标题: 「{title}」")

        if apply:
            data["title"] = title
            tmp = f.with_suffix(".tmp")
            try:
                with open(tmp, "w", encoding="utf-8") as fp:
                    json.dump(data, fp, ensure_ascii=False, indent=2)
                os.replace(tmp, f)
                print(f"   ✅ 已保存")
                success += 1
            except Exception as e:
                print(f"   ❌ 保存失败: {e}")
                if tmp.exists():
                    tmp.unlink()
        else:
            print(f"   (dry-run, 未实际保存)")
        print()

    print(f"🎉 完成: {success} 个已保存, {skipped} 个跳过 (apply={apply})")
    if len(files) > max_count:
        remaining = sum(1 for f in files[max_count:] if not json.loads(f.read_text()).get("title"))
        print(f"💡 还有 {len(files) - max_count} 个更早的会话未处理（用 --max 调整）")


def main():
    parser = argparse.ArgumentParser(description="Backfill session titles")
    parser.add_argument("--apply", action="store_true", help="实际执行（默认 dry-run）")
    args = parser.parse_args()
    asyncio.run(backfill(args.apply))


if __name__ == "__main__":
    main()
