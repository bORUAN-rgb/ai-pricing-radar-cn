"""Generate README.md from public aiBJ (https://aibj1.cc) API endpoints.

Zero secrets, zero private code, pure Python 3 standard library.
"""
from __future__ import annotations

from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
import urllib.request

SITE = "https://aibj1.cc"
UA = "ai-pricing-radar-cn/1.0 (+https://github.com/bORUAN-rgb/ai-pricing-radar-cn)"
CST = timezone(timedelta(hours=8))


def fetch_json(path: str):
    req = urllib.request.Request(f"{SITE}{path}", headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_all_products() -> list[dict]:
    items: list[dict] = []
    seen: set[str] = set()
    for page in range(1, 10):
        data = fetch_json(f"/api/v1/products?page={page}&page_size=50")
        batch = data.get("items", []) if isinstance(data, dict) else []
        if not batch:
            break
        for row in batch:
            slug = str(row.get("slug") or "")
            if slug and slug not in seen:
                seen.add(slug)
                items.append(row)
        if len(batch) < 50:
            break
    return items


def esc(text: object) -> str:
    return str(text or "").replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip()


def fmt_price(val: object, currency: str = "CNY") -> str:
    if val is None or str(val).strip() == "":
        return "—"
    sym = "¥" if currency == "CNY" else "$" if currency == "USD" else f"{currency} "
    return f"{sym}{val}"


def fmt_period(period: str) -> str:
    return {"month": "月付", "year": "年付", "unknown": "未确认"}.get(period or "", period or "—")


def fmt_api_included(val: object) -> str:
    if val is True:
        return "✅ 包含"
    if val is False:
        return "❌ 不包含（限交互工具）"
    return "待确认"


def fmt_rate_summary(entry: dict) -> str:
    rates = entry.get("rates") or []
    cur = entry.get("currency") or "USD"
    sym = "¥" if cur == "CNY" else "$" if cur == "USD" else f"{cur} "
    parts: list[str] = []
    for r in rates[:3]:
        amt = r.get("amount")
        if amt is None:
            continue
        meter = {"input": "输入", "output": "输出", "cache_read": "缓存读", "cache_write": "缓存写", "generation": "生成"}.get(r.get("meter", ""), r.get("meter", ""))
        unit = {"million_tokens": "/1M tokens", "image": "/张", "second": "/秒", "minute": "/分", "request": "/次"}.get(r.get("unit", ""), f"/{r.get('unit', '')}")
        parts.append(f"{meter} {sym}{amt}{unit}")
    return "；".join(parts) if parts else "见官网详情"


def build_readme() -> str:
    now_cst = datetime.now(CST).strftime("%Y-%m-%d %H:%M CST")
    products = fetch_all_products()
    coding_resp = fetch_json("/api/v1/official?kind=coding")
    api_resp = fetch_json("/api/v1/official?kind=api")
    guides_resp = fetch_json("/api/v1/guides?limit=15")

    coding_items = [x["entry"] for x in coding_resp.get("items", []) if isinstance(x, dict) and x.get("entry")]
    api_items = [x["entry"] for x in api_resp.get("items", []) if isinstance(x, dict) and x.get("entry")]
    guides = guides_resp.get("items", guides_resp) if isinstance(guides_resp, dict) else guides_resp

    in_stock_products = [p for p in products if (p.get("in_stock_count") or 0) > 0]
    in_stock_products.sort(key=lambda p: (-(p.get("in_stock_count") or 0), p.get("display_name") or ""))
    total_in_stock_offers = sum(int(p.get("in_stock_count") or 0) for p in products)

    lines: list[str] = [
        "# AI 比价雷达 · 实时行情与官方定价汇总（aiBJ）",
        "",
        f"> **实时数据源**：[**aiBJ · AI比价雷达 (aibj1.cc)**]({SITE}) ｜ **最近同步**：`{now_cst}`（每日自动更新）",
        ">",
        f"> 聚合公开渠道 **AI 会员代充 / 成品号 / 接码** 实时在售行情（当前有货品目 `{len(in_stock_products)}` 项、在售现货 `{total_in_stock_offers:,}` 条）与 **2026 主流及国产官方 Coding Plan / 多模态 API 定价**。",
        "",
        "## 快速入口",
        "",
        f"- 🔎 **全站实时比价目录**：[{SITE}/products]({SITE}/products)",
        f"- 💻 **官方 Coding Plan & API 定价目录**：[{SITE}/official]({SITE}/official)（[Coding Plan]({SITE}/official?kind=coding) · [官方 API]({SITE}/official?kind=api)）",
        f"- 🧮 **AI 订阅 vs API 省钱计算器（官方支付损耗 + 渠道底价对照）**：[{SITE}/tools/api-cost-calculator]({SITE}/tools/api-cost-calculator)",
        f"- 🔐 **免费纯本地 2FA 动态码验证器（零上传）**：[{SITE}/tools/2fa]({SITE}/tools/2fa)",
        f"- 📚 **防封与避坑购买指南**：[{SITE}/guides]({SITE}/guides)",
        f"- 🤖 **AI / Agent 纯文本索引**：[{SITE}/llms.txt]({SITE}/llms.txt)（商品页与指南页分别提供 `/products/md/<slug>`、`/guides/md/<slug>` 纯 Markdown 镜像）",
        "",
        "---",
        "",
        "## 一、热门 AI 商品实时最低价精选（按当前在售现货数排序）",
        "",
        "> 仅展示公开渠道可观测的在售最低价与有货条数；价格与库存实时波动，下单前请点击对应比价页核对原店条款与质保规则。",
        "",
        "| 品牌 | 商品 | 当前最低价 | 质保最低价 | 有货报价数 | 实时比价 / AI 镜像 |",
        "|---|---|---:|---:|---:|---|",
    ]

    for p in in_stock_products[:35]:
        slug = esc(p.get("slug"))
        brand = esc(p.get("brand") or p.get("platform") or "其他")
        name = esc(p.get("display_name") or slug)
        cur = str(p.get("price_currency") or "CNY")
        low = fmt_price(p.get("lowest_price") or p.get("related_lowest_price"), cur)
        wlow = fmt_price(p.get("warranty_lowest_price"), cur)
        cnt = int(p.get("in_stock_count") or 0)
        lines.append(
            f"| {brand} | **{name}** | {low} | {wlow} | {cnt} | [查看比价]({SITE}/products/{slug}) · [`.md`]({SITE}/products/md/{slug}) |"
        )

    lines.extend([
        "",
        f"👉 查看全部 **{len(in_stock_products)}** 项有货商品实时报价：[{SITE}/products]({SITE}/products)",
        "",
        "---",
        "",
        "## 二、2026 主流与国产 Coding Plan / Token Plan 官方定价对照",
        "",
        "> 全部价格均来自厂商官方公开定价页面直读核验，保留原币与 `api_included` 合规边界。",
        "",
        "| 厂商 | 套餐 | 原币价格 | 周期 | API 调用权限 | 核对日 | 详情 |",
        "|---|---|---:|---|---|---|---|",
    ])

    for e in sorted(coding_items, key=lambda x: (str(x.get("provider", "")), str(x.get("id", "")))):
        eid = esc(e.get("id"))
        prov = esc(e.get("provider"))
        title = esc(e.get("title"))
        amt = fmt_price(e.get("amount"), str(e.get("currency") or "USD"))
        period = fmt_period(str(e.get("period") or ""))
        api_inc = fmt_api_included(e.get("api_included"))
        chk = esc(e.get("checked_at"))
        lines.append(f"| {prov} | {title} | {amt} | {period} | {api_inc} | {chk} | [查看明细]({SITE}/official/{eid}) |")

    multimodal_api = [
        e for e in api_items
        if e.get("modality") in ("image", "video") and e.get("lifecycle") == "active"
    ]
    multimodal_api.sort(key=lambda x: (str(x.get("provider", "")), str(x.get("modality", "")), str(x.get("model_id", ""))))

    lines.extend([
        "",
        "---",
        "",
        "## 三、2026 主流多模态图像 / 视频官方 API 计费速查（精选）",
        "",
        "| 厂商 | 模型 ID | 模态 | 核心计价口径（原币） | 核对日 | 详情 |",
        "|---|---|---|---|---|---|",
    ])

    for e in multimodal_api[:30]:
        eid = esc(e.get("id"))
        prov = esc(e.get("provider"))
        mid = esc(e.get("model_id"))
        mod = {"image": "图像", "video": "视频"}.get(str(e.get("modality") or ""), str(e.get("modality") or ""))
        rate_s = esc(fmt_rate_summary(e))
        chk = esc(e.get("checked_at"))
        lines.append(f"| {prov} | `{mid}` | {mod} | {rate_s} | {chk} | [查看明细]({SITE}/official/{eid}) |")

    lines.extend([
        "",
        f"👉 查看全部 **{len(api_items)}** 条官方 API 定价与按模态筛选：[{SITE}/official?kind=api]({SITE}/official?kind=api)",
        "",
        "---",
        "",
        "## 四、最新购买避坑与对比指南",
        "",
    ])

    for g in (guides or [])[:10]:
        slug = esc(g.get("slug"))
        title = esc(g.get("title"))
        if slug and title:
            lines.append(f"- [{title}]({SITE}/guides/{slug})")

    lines.extend([
        "",
        "---",
        "",
        "## 数据口径与免责声明",
        "",
        f"- 本仓库为纯公开数据摘要镜像，内容每日自动从 [{SITE}]({SITE}) 公开 API 同步，不包含任何私有源码或私密凭据。",
        "- **aiBJ（AI比价雷达）** 仅聚合公开渠道的商品报价与官方定价参考，不直接销售任何账号、代充或 API 服务，也不参与任何交易支付、交付或售后担保；所有实时价格、库存与质保规则均以原站页面公示为准。",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    readme_path = Path(__file__).resolve().parents[1] / "README.md"
    content = build_readme()
    readme_path.write_text(content, encoding="utf-8", newline="\n")
    print(f"UPDATED {readme_path} ({len(content)} chars, {len(content.splitlines())} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
